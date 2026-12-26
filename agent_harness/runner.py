"""Machine-executed verification runner (anti-spoofing evidence for scenario/* checks).

Registered scenarios (`scenario/<name>`) can ONLY be marked passed by this runner,
never by self-reported agent evidence. Each execution writes a SHA-256-bound proof
record containing `case_sha256`; changing the case definition invalidates old evidence.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from agent_harness import paths, tasks

SCENARIO_PREFIX = "scenario/"


def scenario_label(name: str) -> str:
    if not isinstance(name, str) or not re.fullmatch(r"[\w.-]{1,80}", name):
        raise ValueError("Scenario name must be 1-80 alphanumeric, underscore, dot, or hyphen characters")
    return SCENARIO_PREFIX + name


def load_cases(project_root: Path, cases_file: Path | None = None) -> dict[str, dict]:
    """Load verification case definitions from <project_root>/.agent-harness/cases.json."""
    path = Path(cases_file).expanduser().resolve() if cases_file else (project_root / ".agent-harness" / "cases.json")
    if not path.is_file():
        raise ValueError(f"Verification cases file not found: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("cases.json must be a JSON object mapping case names to definitions")
    return data


def case_digest(case_def: dict) -> str:
    return hashlib.sha256(paths.dump(case_def).encode("utf-8")).hexdigest()


def _dot_get(payload, dotted: str):
    cur = payload
    for part in dotted.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return None
    return cur


def _run_command(case_def: dict, project_root: Path) -> tuple[bool, str, dict]:
    argv = case_def.get("command")
    if not isinstance(argv, list) or not argv or not all(isinstance(x, str) for x in argv):
        raise ValueError("Command case requires a non-empty string list in 'command'")
    resolved_argv = [sys.executable if arg == "${PYTHON}" else arg for arg in argv]
    timeout = int(case_def.get("timeout", 60))
    proc = subprocess.run(
        resolved_argv,
        cwd=str(project_root),
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    expect_exit = int(case_def.get("expect_exit", 0))
    combined = (proc.stdout + "\n" + proc.stderr).strip()
    ok = proc.returncode == expect_exit
    expected_substr = case_def.get("expect_stdout_contains")
    if ok and expected_substr and expected_substr not in combined:
        ok = False
    summary = f"exit={proc.returncode} (expected {expect_exit})"
    return ok, summary, {
        "exit_code": proc.returncode,
        "expect_exit": expect_exit,
        "output": combined[-4000:],
    }


def _run_http_get(case_def: dict) -> tuple[bool, str, dict]:
    url = case_def.get("url")
    if not isinstance(url, str) or not url.startswith(("http://", "https://")):
        raise ValueError("http_get case requires a valid http(s) 'url'")
    timeout = int(case_def.get("timeout", 15))
    expect_status = int(case_def.get("expect_status", 200))
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = resp.status
            body = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as err:
        status = err.code
        body = err.read().decode("utf-8", errors="replace")
    ok = status == expect_status
    mismatches: list[str] = []
    if ok and case_def.get("equals"):
        payload = json.loads(body)
        for key, expected in case_def["equals"].items():
            actual = _dot_get(payload, key)
            if actual != expected:
                ok = False
                mismatches.append(f"{key}: expected {expected!r}, got {actual!r}")
    summary = f"HTTP {status}" + (f"; mismatches: {', '.join(mismatches)}" if mismatches else "")
    return ok, summary, {
        "status": status,
        "expect_status": expect_status,
        "mismatches": mismatches,
        "body_preview": body[:2000],
    }


def run_case(
    task_id: str,
    case_name: str,
    *,
    cases_file: Path | None = None,
    verified_env: str = "local",
) -> dict:
    """Execute one registered verification case and record tamper-evident proof on the task."""
    task = tasks.read(task_id)
    project_root = Path(task["project_root"])
    cases = load_cases(project_root, cases_file=cases_file)
    if case_name not in cases:
        raise ValueError(f"Case '{case_name}' not found in cases.json")
    case_def = cases[case_name]
    mode = case_def.get("mode", "command")
    if mode == "command":
        passed, summary, details = _run_command(case_def, project_root)
        default_level = 3
    elif mode == "http_get":
        passed, summary, details = _run_http_get(case_def)
        default_level = 4
    else:
        raise ValueError(f"Unsupported verification case mode: {mode}")

    proof_dir = paths.data_dir() / "proofs"
    proof_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    proof_path = proof_dir / f"{task_id}-{case_name}-{ts}.json"
    record = {
        "task": task_id,
        "case": case_name,
        "case_sha256": case_digest(case_def),
        "mode": mode,
        "passed": passed,
        "summary": summary,
        "details": details,
        "executed_at": datetime.now(timezone.utc).isoformat(),
    }
    proof_path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    label = scenario_label(case_name)
    state = "passed" if passed else "failed"
    watch = case_def.get("watch") or []
    level = int(case_def.get("level", default_level))
    updated = tasks.update(
        task_id,
        "progress",
        task["revision"],
        check=[label, state, summary, f"machine-runner:{mode}"],
        level=level,
        proof=str(proof_path),
        watch=watch,
        verified_env=verified_env,
        runner_case=case_name,
        note=f"Executed verification case '{case_name}' ({state})",
        next="Continue verification" if passed else f"Fix failing scenario '{case_name}'",
    )
    return {
        "task": task_id,
        "revision": updated["revision"],
        "case": case_name,
        "state": state,
        "summary": summary,
        "proof": str(proof_path),
    }


def run_suite(
    task_id: str,
    *,
    cases_file: Path | None = None,
    verified_env: str = "local",
) -> dict:
    """Execute all registered scenarios on a task sequentially, stopping on first failure."""
    task = tasks.read(task_id)
    scenarios = (task.get("acceptance") or {}).get("scenarios") or []
    if not scenarios:
        raise ValueError("Task has no registered scenarios; pass --scenario when starting or revising")
    results: list[dict] = []
    all_passed = True
    for name in scenarios:
        res = run_case(task_id, name, cases_file=cases_file, verified_env=verified_env)
        results.append(res)
        if res["state"] != "passed":
            all_passed = False
            break
    return {
        "task": task_id,
        "all_passed": all_passed,
        "executed": len(results),
        "total": len(scenarios),
        "results": results,
    }
