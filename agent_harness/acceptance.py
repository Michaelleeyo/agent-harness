"""Deterministic acceptance evaluation: L1-L5 evidence, file snapshots, and staleness."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from agent_harness import clarify, impact, paths, recheck
from agent_harness.adapters import DEFAULT_ADAPTER, ProjectAdapter, sha256_file

ENVIRONMENTS = ("local", "dev", "staging", "prod")

CRITERIA = {
    "analysis": "Answer the original question with source-level evidence, counterexamples, and scope boundaries",
    "source": "Verify code changes against latest requirements and protected boundaries",
    "regression": "Verify original issue and related counterexamples without breaking existing behavior",
    "scenario": "Re-test the original user-reported path end to end",
    "api": "Call target API with realistic inputs and verify response payload and status",
    "ui": "Verify UI flow, layout, overflow, and visual regressions against baseline",
    "sql": "Verify dialect, schema constraints, idempotency, transaction boundaries, and rollback",
    "build": "Verify build artifacts and target version",
    "deploy": "Verify target environment runs the expected version",
}

PROFILES = {
    "diagnosis": ["analysis"],
    "fix": ["source", "regression", "scenario"],
    "release": ["build", "deploy", "scenario"],
    "sql": ["sql", "regression"],
    "visual": ["ui", "regression"],
    "api": ["api", "regression"],
    "custom": [],
}

MIN_LEVELS = {
    "fix": {"regression": 3, "scenario": 3},
    "release": {"deploy": 4, "scenario": 4},
    "visual": {"ui": 5},
}

VERDICTS = {
    "passed": "PASSED",
    "failed": "FAILED",
    "incomplete": "INCOMPLETE",
    "review": "REVIEW_REQUIRED",
}

READONLY_SIGNAL = re.compile(
    r"(?i)只(?:查|看|分析|排查|解释)|只读|仅排查|不修改|不改代码|禁止修改"
    r"|\b(?:read[- ]?only|only inspect|do not modify|don't edit|no code changes?|investigate only)\b"
)
NEGATED_CHANGE = re.compile(
    r"(?i)(?:不需要|不用|不要|暂不|先不|无需|不)(?:再)?(?:部署|发布|修改|修复|新增|上线)"
    r"|\b(?:do not|don't|no need to|never)\s+(?:deploy|release|modify|edit|fix|publish)\b"
)


def infer_profiles(text: str) -> list[str]:
    """Infer acceptance profiles from verbatim requirements; read-only signals lock diagnosis."""
    if READONLY_SIGNAL.search(text):
        return ["diagnosis"]
    cleaned = NEGATED_CHANGE.sub("", text)
    result: list[str] = []
    for pattern, key in (
        (r"(?i)修改|修复|新增|开发|重构|支持|兼容|\b(?:fix|implement|add|refactor|update|support|compat\w*)\b", "fix"),
        (r"(?i)部署|发布|上线|\b(?:deploy|release|publish|rollout)\b", "release"),
        (r"(?i)配色|样式|布局|截图|视觉|页面改版|\b(?:visual|layout|styling|css|screenshot)\b", "visual"),
        (r"(?i)\bsql\b|迁移脚本|建表|索引|数据库脚本", "sql"),
    ):
        if re.search(pattern, cleaned):
            result.append(key)
    if re.match(r"(?i)^\s*(?:查|定位|排查|解释|分析|inspect|investigate|explain|trace|audit)", cleaned) and not (
        set(result) & {"fix", "release"}
    ):
        return ["diagnosis"]
    return result or ["diagnosis"]


def infer_intent(text: str) -> str:
    """Infer top-level intent ('diagnosis', 'fix', or 'release') from verbatim text."""
    profiles = infer_profiles(text)
    if "release" in profiles:
        return "release"
    if set(profiles) & {"fix", "visual", "sql"}:
        return "fix"
    return "diagnosis"


def plan(task: dict, options: dict, adapter: ProjectAdapter = DEFAULT_ADAPTER) -> dict:
    """Build a deterministic acceptance plan from intent/profiles, impact dimensions, and custom rules."""
    explicit_profiles = options.get("profiles")
    if explicit_profiles:
        profiles = [explicit_profiles] if isinstance(explicit_profiles, str) else list(explicit_profiles)
    elif options.get("intent") in PROFILES:
        inferred = infer_profiles(task["requirement"])
        profiles = [options["intent"]]
        if options["intent"] != "diagnosis":
            for extra in inferred:
                if extra in ("visual", "sql") and extra not in profiles:
                    profiles.append(extra)
    else:
        profiles = infer_profiles(task["requirement"])

    criteria: dict[str, str] = {}
    levels: dict[str, int] = {}
    for prof in profiles:
        if prof not in PROFILES:
            raise ValueError(f"Unknown acceptance profile: {prof}")
        for label in PROFILES[prof]:
            criteria[label] = CRITERIA[label]
        for label, lvl in MIN_LEVELS.get(prof, {}).items():
            levels[label] = max(levels.get(label, 0), lvl)

    decisions, biz_checks, biz_levels = impact.build(
        task["requirement"],
        profiles,
        channel=options.get("channel"),
        explicit=options.get("impact"),
        local=task.get("env", "local") == "local",
    )
    for label, expected in biz_checks.items():
        criteria.setdefault(label, expected)
        levels[label] = max(levels.get(label, 0), biz_levels[label])

    scenarios = list(dict.fromkeys(options.get("scenario") or []))
    for name in scenarios:
        if not isinstance(name, str) or not re.fullmatch(r"[\w.-]{1,80}", name):
            raise ValueError(f"Invalid scenario name: {name}")
        label = f"scenario/{name}"
        criteria.setdefault(label, "Run registered machine verification case and retain tamper-evident proof")
        levels[label] = max(levels.get(label, 0), 3)

    for item in options.get("require") or []:
        label, sep, expected = item.partition("=")
        if not sep or not label.strip() or not expected.strip():
            raise ValueError("Custom requirement must use 'label=expected' format")
        criteria[label.strip()] = expected.strip()

    if not criteria:
        criteria["scenario"] = task["requirement"]

    allowed = options.get("allow_file")
    if allowed is None:
        allowed = (task.get("acceptance") or {}).get("allowed")
    if allowed is not None:
        normalized: list[str] = []
        for rel in allowed:
            clean = Path(rel).as_posix()
            if clean.startswith("/") or ".." in Path(clean).parts:
                raise ValueError(f"Allowed file path must be relative to project root: {rel}")
            adapter.fingerprint(task, clean)
            normalized.append(clean)
        allowed = normalized

    for label, lvl in levels.items():
        if label in criteria:
            criteria[label] = f"{criteria[label]} (min L{lvl})"

    return {
        "profiles": list(dict.fromkeys(profiles)),
        "decisions": decisions,
        "business_checks": list(biz_checks),
        "scenarios": scenarios,
        "criteria": criteria,
        "levels": levels,
        "allowed": allowed,
        "probes": list(dict.fromkeys(options.get("probes") or [])),
    }


def snapshot(task: dict, adapter: ProjectAdapter = DEFAULT_ADAPTER) -> dict[str, str]:
    return adapter.snapshot(task)


def snapshot_digest(files_map: dict[str, str]) -> str:
    return hashlib.sha256(paths.dump(files_map).encode("utf-8")).hexdigest()


def attach(ev: dict, task: dict, opts: dict, adapter: ProjectAdapter = DEFAULT_ADAPTER) -> None:
    """Attach evidence level, environment, proof file checksum, and source snapshot."""
    if opts.get("level") is not None:
        if opts["level"] not in range(1, 6):
            raise ValueError("Evidence level must be an integer between 1 and 5")
        ev["level"] = opts["level"]
    ev["env"] = opts.get("verified_env") or "local"
    if ev["env"] not in ENVIRONMENTS:
        raise ValueError(f"Unknown environment: {ev['env']}")
    if not ev.get("files"):
        ev["source_snapshot"] = snapshot_digest(snapshot(task, adapter))
    ev["revision"] = task["revision"] + 1
    ev["recorded_at"] = datetime.now(timezone.utc).isoformat()
    if opts.get("proof"):
        proof_path = Path(opts["proof"]).expanduser().resolve(strict=True)
        if not proof_path.is_file():
            raise ValueError("Proof path must point to a regular file")
        ev["proof"] = {"path": str(proof_path), "sha256": sha256_file(proof_path)}


def is_readonly_scope(task: dict, config: dict) -> bool:
    if config.get("profiles") == ["diagnosis"]:
        return True
    return bool(re.search(r"(?i)read[- ]?only|只读|不改代码|禁止修改", task.get("scope", "")))


def evaluate(
    task: dict,
    baseline: dict[str, str] | None,
    changed: dict[str, list[str]],
    adapter: ProjectAdapter = DEFAULT_ADAPTER,
) -> dict:
    """Evaluate all acceptance criteria, file diffs, staleness, and blind review gate."""
    config = task.get("acceptance") or plan(task, {}, adapter)
    now = snapshot(task, adapter)
    version = snapshot_digest(now)

    changes: list[dict] = []
    reasons: list[str] = []
    if baseline is None:
        reasons.append("Missing initial baseline snapshot; change scope cannot be verified")
    else:
        for rel in sorted(now.keys() | baseline.keys()):
            if now.get(rel) == baseline.get(rel):
                continue
            kind = "added" if rel not in baseline else "deleted" if rel not in now else "modified"
            changes.append({"path": rel, "kind": kind})
            if config.get("allowed") is not None and rel not in config["allowed"]:
                reasons.append(f"Modified file outside allowed scope: {rel}")
        if changes and is_readonly_scope(task, config):
            reasons.append("File changes detected under read-only task scope")

    rows: list[dict] = []
    ordered = [label for label in CRITERIA if label in config["criteria"]]
    for label in dict.fromkeys([*ordered, *config["criteria"], *task["evidence"]]):
        ev = task["evidence"].get(label, {})
        state = ev.get("state", "unverified")
        required = label in config["criteria"]
        notes: list[str] = []

        if "proof" in ev:
            proof_file = Path(ev["proof"]["path"])
            if not proof_file.is_file() or sha256_file(proof_file) != ev["proof"]["sha256"]:
                notes.append("Proof artifact missing or modified after recording")

        if label.startswith("scenario/") and state == "passed" and not notes:
            from agent_harness import runner

            case_name = label[len("scenario/") :]
            cases_file = Path(task["project_root"]) / ".agent-harness" / "cases.json"
            if cases_file.is_file():
                try:
                    cases = runner.load_cases(Path(task["project_root"]))
                    record = json.loads(Path(ev["proof"]["path"]).read_text(encoding="utf-8"))
                    if record.get("case") != case_name or record.get("case_sha256") != runner.case_digest(cases[case_name]):
                        notes.append("Verification case definition changed; re-run verify")
                except (KeyError, OSError, ValueError, TypeError):
                    notes.append("Runner proof record missing or invalid; re-run verify")

        if changed.get(label):
            notes.append("Tracked source files changed after verification")

        if ev.get("source_snapshot") and ev["source_snapshot"] != version:
            notes.append("Project snapshot changed after untracked verification")

        if notes:
            state = "stale"
        elif state == "na" and required:
            state = "unverified"
            notes.append("Required criterion cannot be skipped with 'na'")
        elif ev and ev.get("env", "local") != task["env"] and not (
            label in ("source", "build") and ev.get("env") == "local"
        ) and state == "passed":
            state = "unverified"
            notes.append(f"Evidence environment ({ev.get('env')}) does not match task env ({task['env']})")

        min_level = (config.get("levels") or {}).get(label, 0)
        if min_level and state == "passed":
            if ev.get("level", 0) < min_level or not ev.get("proof"):
                state = "unverified"
                notes.append(f"Requires L{min_level}+ evidence with a verified proof artifact")

        rows.append(
            {
                "label": label,
                "required": required,
                "expected": config["criteria"].get(label, "Supplementary check"),
                "source": ev.get("source", "missing"),
                "observed": ev.get("observed", "not recorded"),
                "level": ev.get("level"),
                "state": state,
                "notes": notes,
                "env": ev.get("env", task["env"]) if ev else task["env"],
                "recorded_at": ev.get("recorded_at"),
                "tracked": list(ev.get("files", {}).keys()),
                "proof": ev.get("proof"),
            }
        )

    rows.extend(adapter.static_probes(task, config.get("probes") or []))

    reasons.extend(clarify.pending_reasons(task))

    review_packet = None
    if set(config["profiles"]) & {"fix", "release"}:
        review_packet = recheck.build_packet(task, version, changes)
        reasons.extend(recheck.problems(review_packet, task.get("recheck")))

    states = {r["state"] for r in rows}
    if "failed" in states:
        verdict = "failed"
    elif (states & {"stale", "unverified"}) or "passed" not in states:
        verdict = "incomplete"
    elif reasons:
        verdict = "review"
    else:
        verdict = "passed"

    todo = [f"{r['label']}: {r['expected']}" for r in rows if r["state"] not in ("passed", "na")]
    return {
        "task": {
            k: task[k]
            for k in (
                "id",
                "revision",
                "status",
                "workspace",
                "project",
                "env",
                "intent",
                "requirement",
                "superseded",
                "preserve",
                "scope",
                "next",
                "note",
            )
        },
        "criteria": config,
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "verdict": verdict,
        "ready_to_finish": verdict == "passed" and task["status"] == "active",
        "items": rows,
        "changes": changes,
        "baseline_available": baseline is not None,
        "review_packet": review_packet,
        "recovery": impact.recovery(rows),
        "reasons": reasons,
        "todo": todo + reasons,
    }


def _cell(value) -> str:
    return (
        str(value)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("|", "&#124;")
        .replace("\n", " ")
        .replace("\r", " ")
    )


def render(report: dict) -> str:
    """Render an acceptance report to Markdown."""
    t = report["task"]
    lines = [
        f"# Acceptance Report · {_cell(t['id'])} (r{t['revision']})",
        "",
        f"**{VERDICTS[report['verdict']]}** · status={t['status']} · {report['evaluated_at']}",
        "",
        f"Target: `{t['workspace']}/{t['project']}` ({t['env']}) · intent=`{t['intent']}`",
        "",
        "## Requirement & Scope",
        "",
        f"- Requirement: {_cell(t['requirement'])}",
        f"- Preserve: {_cell(t['preserve'])}",
        f"- Scope: {_cell(t['scope'])}",
    ]
    if report["criteria"].get("allowed"):
        lines.append("- Allowed files: " + ", ".join(f"`{_cell(p)}`" for p in report["criteria"]["allowed"]))
    if report["criteria"].get("decisions"):
        lines += ["", "## Pre-Implementation Decisions (Impact Dimensions)", ""]
        for dim, decision in report["criteria"]["decisions"].items():
            lines.append(f"- `{_cell(dim)}`: {_cell(decision)}")
    if report.get("recovery"):
        lines.append(f"- Recovery guidance: {_cell(report['recovery'])}")
    if report.get("frozen"):
        lines.append("- Snapshot: Frozen delivery report at completion")

    lines += [
        "",
        "## Criteria",
        "",
        "| Item | Env | Expected | State | Level | Observation & Notes | Source |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in report["items"]:
        obs = "; ".join([row["observed"], *row["notes"]])
        lvl = f"L{row['level']}" if row.get("level") else "-"
        fields = [row["label"], row["env"], row["expected"], row["state"], lvl, obs, row["source"]]
        lines.append("| " + " | ".join(_cell(f) for f in fields) + " |")

    lines += ["", "## File Changes Since Baseline", ""]
    if report["changes"]:
        lines.extend(f"- `{c['kind']}` `{_cell(c['path'])}`" for c in report["changes"])
    else:
        lines.append("No tracked file changes detected." if report["baseline_available"] else "Baseline unavailable.")

    if report["todo"]:
        lines += ["", "## Remaining Gates", ""]
        lines.extend(f"- {_cell(item)}" for item in report["todo"])

    return "\n".join(lines)
