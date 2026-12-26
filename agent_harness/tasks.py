"""Append-only SQLite task ledger with optimistic locking and completion gates."""
from __future__ import annotations

import json
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from agent_harness import acceptance, paths, recheck
from agent_harness.adapters import DEFAULT_ADAPTER, ProjectAdapter

STATES = ("passed", "failed", "unverified", "na")
ACTIONS = {
    "active": {"progress": "active", "revise": "active", "pause": "paused", "block": "blocked", "finish": "done"},
    "paused": {"resume": "active"},
    "blocked": {"resume": "active"},
    "done": {},
}

SECRET_PATTERN = re.compile(
    r"""(?ix)(?:password|passwd|secret|access[_-]?token|api[_-]?key|密码|密钥|authorization|cookie)\s*["']?\s*[:：=]\s*\S
    |bearer\s+\S
    |-----BEGIN[^\n]*PRIVATE\s+KEY
    |\w+://[^\s/]+:[^\s/]+@"""
)


def init(db_file: Path | None = None) -> Path:
    db_path = db_file or paths.db_path()
    db_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(sqlite3.connect(db_path)) as db:
        db.execute(
            """CREATE TABLE IF NOT EXISTS events(
                id TEXT NOT NULL,
                revision INTEGER NOT NULL,
                snapshot TEXT NOT NULL,
                PRIMARY KEY(id, revision)
            )"""
        )
        db.execute(
            """CREATE TABLE IF NOT EXISTS baselines(
                id TEXT PRIMARY KEY,
                files TEXT NOT NULL
            )"""
        )
        db.commit()
    try:
        db_path.chmod(0o600)
    except OSError:
        pass
    return db_path


def required(value: str) -> str:
    """Validate non-empty text and block accidental credential leakage."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Required text cannot be empty")
    if SECRET_PATTERN.search(value):
        raise ValueError("Text contains suspected credentials or secrets; redact before recording")
    return value.strip()


def _latest(db: sqlite3.Connection, key: str) -> dict | None:
    row = db.execute(
        "SELECT snapshot FROM events WHERE id=? ORDER BY revision DESC LIMIT 1", (key,)
    ).fetchone()
    return json.loads(row[0]) if row else None


def inspect(task: dict, adapter: ProjectAdapter = DEFAULT_ADAPTER) -> dict:
    changed: dict[str, list[str]] = {}
    for label, ev in task["evidence"].items():
        diff = [rel for rel, digest in ev.get("files", {}).items() if adapter.fingerprint(task, rel) != digest]
        if diff:
            changed[label] = diff
    return dict(task, changed=changed)


def read(key: str | None = None, history: bool = False, adapter: ProjectAdapter = DEFAULT_ADAPTER):
    db_path = paths.db_path()
    if not db_path.exists():
        if key is None:
            return []
        raise ValueError(f"Task not found: {key}")
    with closing(sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True)) as db:
        if key is None:
            rows = []
            for (tid,) in db.execute("SELECT DISTINCT id FROM events ORDER BY id"):
                t = _latest(db, tid)
                if t:
                    summary = {
                        k: t[k]
                        for k in ("id", "revision", "workspace", "project", "env", "status", "requirement", "next", "updated")
                    }
                    summary["title"] = t.get("title") or " ".join(t["requirement"].split())[:80]
                    rows.append(summary)
            return rows
        if history:
            return [
                json.loads(r[0])
                for r in db.execute("SELECT snapshot FROM events WHERE id=? ORDER BY revision", (key,))
            ]
        task = _latest(db, key)
        if task is None:
            raise ValueError(f"Task not found: {key}")
        return inspect(task, adapter)


def _assess(db: sqlite3.Connection, task: dict, adapter: ProjectAdapter = DEFAULT_ADAPTER) -> dict:
    row = db.execute("SELECT files FROM baselines WHERE id=?", (task["id"],)).fetchone()
    baseline = json.loads(row[0]) if row else None
    return acceptance.evaluate(task, baseline, inspect(task, adapter)["changed"], adapter)


def report(key: str, at_finish: bool = False, adapter: ProjectAdapter = DEFAULT_ADAPTER) -> dict:
    db_path = paths.db_path()
    with closing(sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True)) as db:
        task = _latest(db, key)
        if not task:
            raise ValueError(f"Task not found: {key}")
        if at_finish:
            if not task.get("delivery"):
                raise ValueError("Task has no frozen completion snapshot")
            return task["delivery"]
        return _assess(db, task, adapter)


def update(key: str, action: str, revision: int = 0, adapter: ProjectAdapter = DEFAULT_ADAPTER, **opts) -> dict:
    """Append a new immutable task revision guarded by optimistic locking."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", key):
        raise ValueError("Task ID must be 1-80 alphanumeric, underscore, or hyphen characters")
    for field in ("note", "scope", "preserve", "next", "requirement", "raw_request"):
        if opts.get(field):
            required(opts[field])
    for item in opts.get("require") or []:
        required(item)

    db_path = init()
    with closing(sqlite3.connect(db_path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        t = _latest(db, key)
        current_rev = t["revision"] if t else 0
        if revision != current_rev:
            raise ValueError(f"Revision conflict: expected r{revision}, current is r{current_rev}")

        if action == "new":
            if t:
                raise ValueError(f"Task already exists: {key}")
            project_root = str(Path(required(opts.get("project_root", ""))).expanduser().resolve())
            if not Path(project_root).is_dir():
                raise ValueError(f"Project root does not exist: {project_root}")
            env = opts.get("env") or "local"
            if env not in acceptance.ENVIRONMENTS:
                raise ValueError(f"Unknown environment: {env}")
            req = required(opts.get("requirement", ""))
            intent = opts.get("intent") or acceptance.infer_intent(req)
            if acceptance.READONLY_SIGNAL.search(req):
                intent = "diagnosis"
            t = {
                "id": key,
                "status": "active",
                "workspace": required(opts.get("workspace") or "default"),
                "project": required(opts.get("project") or Path(project_root).name),
                "project_root": project_root,
                "env": env,
                "intent": intent,
                "requirement": req,
                "raw_request": required(opts.get("raw_request") or req),
                "requests": [required(opts.get("raw_request") or req)],
                "superseded": [],
                "preserve": required(opts.get("preserve") or "Preserve all existing behavior outside requested scope"),
                "scope": required(
                    opts.get("scope")
                    or ("Read-only analysis (auto-locked)" if intent == "diagnosis" else "Scoped modification")
                ),
                "title": " ".join(req.split())[:80],
                "evidence": {},
            }
            t["acceptance"] = acceptance.plan(t, opts, adapter)
            baseline = acceptance.snapshot(t, adapter)
            db.execute("INSERT INTO baselines VALUES(?, ?)", (key, paths.dump(baseline)))
        else:
            if not t or action not in ACTIONS[t["status"]]:
                raise ValueError(f"Action '{action}' is not allowed in status '{t['status'] if t else 'missing'}'")
            t["status"] = ACTIONS[t["status"]][action]
            if action == "revise":
                if opts.get("env"):
                    if opts["env"] not in acceptance.ENVIRONMENTS:
                        raise ValueError(f"Unknown environment: {opts['env']}")
                    t["env"] = opts["env"]
                new_req = required(opts.get("requirement", ""))
                new_raw = required(opts.get("raw_request") or new_req)
                if opts.get("append"):
                    t["requests"].append(new_raw)
                    t["requirement"] = f"{t['requirement']}\n{new_req}"
                else:
                    t["superseded"].append(t["requirement"])
                    t["requirement"] = new_req
                    t["requests"].append(new_raw)
                t["raw_request"] = new_raw
                t["title"] = " ".join(t["requirement"].split())[:80]
                if opts.get("intent"):
                    t["intent"] = opts["intent"]
                elif acceptance.READONLY_SIGNAL.search(t["requirement"]):
                    t["intent"] = "diagnosis"
                if opts.get("scope"):
                    t["scope"] = required(opts["scope"])
                elif t["intent"] == "diagnosis":
                    t["scope"] = "Read-only analysis (auto-locked)"
                if opts.get("preserve"):
                    t["preserve"] = required(opts["preserve"])
                t["evidence"] = {}
                t.pop("recheck", None)
                t["acceptance"] = acceptance.plan(t, opts, adapter)
            elif action == "resume":
                t["scope"] = required(opts.get("scope") or "Read-only until scope is reconfirmed")
                t["resume_changes"] = inspect(t, adapter)["changed"]

        if opts.get("recheck") is not None:
            packet = _assess(db, t, adapter).get("review_packet")
            review = opts["recheck"]
            if not packet or not isinstance(review, dict):
                raise ValueError("Blind review is not applicable or payload is invalid")
            required(json.dumps(review, ensure_ascii=False))
            errs = recheck.problems(packet, review)
            if errs:
                raise ValueError("; ".join(errs))
            t["recheck"] = review

        checks = opts.get("checks") or ([opts["check"]] if opts.get("check") else [])
        for item in checks:
            label, state, observed, source = (required(x) for x in item)
            if state not in STATES:
                raise ValueError(f"Unknown evidence state: {state}")
            files_map: dict[str, str] = {}
            for rel in opts.get("watch") or []:
                clean = Path(rel).as_posix()
                digest = adapter.fingerprint(t, clean)
                if digest == "missing":
                    raise ValueError(f"Watched file does not exist: {rel}")
                files_map[clean] = digest
            t["evidence"][label] = {
                "state": state,
                "observed": observed,
                "source": source,
                "files": files_map,
            }
            acceptance.attach(t["evidence"][label], t, opts, adapter)

        if not checks and any(opts.get(k) for k in ("watch", "proof", "verified_env", "level")):
            raise ValueError("Evidence metadata must accompany a check entry")

        result = None
        if action == "finish":
            result = _assess(db, t, adapter)
            if result["verdict"] != "passed":
                raise ValueError("Completion gate blocked: " + "; ".join(result["todo"]))

        t.update(
            action=action,
            revision=revision + 1,
            updated=datetime.now(timezone.utc).isoformat(),
            note=required(opts["note"]) if opts.get("note") else ("Created task" if action == "new" else action),
            next="" if action == "finish" else required(opts.get("next") or "Continue verification"),
        )

        if action == "finish" and result is not None:
            result["task"].update({k: t[k] for k in result["task"]})
            result["frozen"] = True
            t["delivery"] = result
            from agent_harness.experience import capture

            capture(db, t)

        db.execute("INSERT INTO events VALUES(?, ?, ?)", (key, t["revision"], paths.dump(t)))
        return inspect(t, adapter)


def recent(workspace: str | None = None, project: str | None = None, limit: int = 20) -> list[dict]:
    rows = read()
    if workspace:
        rows = [r for r in rows if r["workspace"] == workspace]
    if project:
        rows = [r for r in rows if r["project"] == project]
    return sorted(rows, key=lambda r: (r["updated"], r["id"]), reverse=True)[:limit]
