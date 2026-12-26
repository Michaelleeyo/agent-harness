"""Automated experience capture, tiered recall, and candidate knowledge promotion."""
from __future__ import annotations

import json
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from agent_harness import acceptance, knowledge, paths, tasks

REDACT_PATTERNS = (
    (re.compile(r"https?://\S+"), "<URL>"),
    (re.compile(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b"), "<EMAIL>"),
    (re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"), "<IP>"),
    (re.compile(r"(?:(?:/Users|/home|/var|/tmp|/etc)/[^\s,;\"')]+|[A-Za-z]:\\[^\s,;\"')]+)"), "<PATH>"),
    (re.compile(r"\b\d{7,}\b"), "<ID>"),
)


def redact(text: str) -> str:
    """Strip URLs, emails, IP addresses, absolute filesystem paths, and long numeric IDs."""
    cleaned = text
    for pattern, token in REDACT_PATTERNS:
        cleaned = pattern.sub(token, cleaned)
    return tasks.required(cleaned)


def _recheck_summary(task: dict) -> dict:
    data = task.get("recheck")
    if not isinstance(data, dict):
        return {}
    summary: dict = {}
    for key in ("counterexample", "scope_check"):
        val = data.get(key)
        if isinstance(val, str) and val.strip():
            summary[key] = val.strip()[:240]
    notes = [
        item["summary"].strip()[:160]
        for item in (data.get("findings") or [])
        if isinstance(item, dict) and isinstance(item.get("summary"), str) and item["summary"].strip()
    ]
    if notes:
        summary["notes"] = notes[:4]
    return summary


def _changed_files(task: dict) -> list[str]:
    files: list[str] = []
    for entry in (task.get("delivery") or {}).get("changes") or []:
        if isinstance(entry, dict) and isinstance(entry.get("path"), str):
            files.append(entry["path"])
    for ev in (task.get("evidence") or {}).values():
        for rel in ev.get("files") or {}:
            files.append(rel)
    return list(dict.fromkeys(files))[:8]


def capture(db: sqlite3.Connection, task: dict, refresh: bool = False) -> bool:
    """Capture structured lessons exclusively from frozen, passed completion events."""
    delivery = task.get("delivery") or {}
    if task.get("status") != "done" or delivery.get("verdict") != "passed" or not delivery.get("frozen"):
        return False
    checks = task.get("evidence") or {}
    if any(ev.get("state") in ("failed", "unverified") for ev in checks.values()):
        return False
    passed = [label for label, ev in checks.items() if ev.get("state") == "passed"]
    if not passed:
        return False

    profiles = [p for p in (task.get("acceptance") or {}).get("profiles", []) if p in acceptance.PROFILES]
    item: dict = {
        "title": task.get("title") or task["requirement"][:80],
        "checks": passed,
        "profiles": profiles,
    }
    recheck_info = _recheck_summary(task)
    if recheck_info:
        item["recheck"] = recheck_info
    changed = _changed_files(task)
    if changed:
        item["files"] = changed

    db.execute(
        """CREATE TABLE IF NOT EXISTS lessons(
            task TEXT PRIMARY KEY,
            revision INTEGER NOT NULL,
            workspace TEXT NOT NULL,
            project TEXT NOT NULL,
            env TEXT NOT NULL,
            updated TEXT NOT NULL,
            body TEXT NOT NULL
        )"""
    )
    verb = "INSERT OR REPLACE" if refresh else "INSERT OR IGNORE"
    cursor = db.execute(
        f"{verb} INTO lessons VALUES(?, ?, ?, ?, ?, ?, ?)",
        (
            task["id"],
            task["revision"],
            task["workspace"],
            task["project"],
            task["env"],
            task["updated"],
            paths.dump(item),
        ),
    )
    return cursor.rowcount == 1


def backfill(refresh: bool = False) -> int:
    db_path = paths.db_path()
    if not db_path.is_file():
        return 0
    with closing(sqlite3.connect(db_path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        rows = db.execute(
            "SELECT snapshot FROM events WHERE (id, revision) IN (SELECT id, MAX(revision) FROM events GROUP BY id)"
        )
        return sum(1 for (snap,) in rows if capture(db, json.loads(snap), refresh=refresh))


def recall(
    workspace: str,
    project: str,
    env: str = "local",
    profiles: list[str] | None = None,
    include_related: bool = False,
    limit: int = 5,
) -> list[dict]:
    """Tiered recall: exact -> same project other env -> cross-project redacted counterexamples."""
    db_path = paths.db_path()
    if not db_path.is_file():
        return []
    ranked: list[tuple] = []
    with closing(sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='lessons'").fetchone():
            return []
        if include_related:
            query = "SELECT task, revision, workspace, project, env, updated, body FROM lessons ORDER BY updated DESC"
            params: tuple = ()
        else:
            query = (
                "SELECT task, revision, workspace, project, env, updated, body "
                "FROM lessons WHERE workspace=? AND project=? AND env=? ORDER BY updated DESC"
            )
            params = (workspace, project, env)

        for tid, rev, row_ws, row_proj, row_env, updated, body in db.execute(query, params):
            item = json.loads(body)
            if row_ws == workspace and row_proj == project and row_env == env:
                tier, scope = 3, "exact"
            elif include_related and row_ws == workspace and row_proj == project:
                tier, scope = 2, "other_env"
            elif (
                include_related
                and (row_ws != workspace or row_proj != project)
                and profiles
                and set(profiles).intersection(item.get("profiles", []))
                and item.get("recheck")
            ):
                tier, scope = 1, "cross_project"
            else:
                continue

            if scope == "exact" and profiles and not set(profiles).intersection(item.get("profiles", [])):
                continue

            entry = dict(
                item,
                task=tid,
                revision=rev,
                updated=updated,
                scope=scope,
                source_workspace=row_ws,
                source_project=row_proj,
                source_env=row_env,
            )
            if scope == "cross_project":
                entry.pop("files", None)
            ranked.append((tier, updated, body, entry))

    ranked.sort(key=lambda r: (r[0], r[1]), reverse=True)
    unique: dict[tuple[str, str], dict] = {}
    for _, _, body, entry in ranked:
        unique.setdefault((entry["scope"], body), entry)
    return list(unique.values())[:limit]


def promote(
    task_id: str,
    card_id: str | None = None,
    dest: Path | None = None,
    dry_run: bool = False,
    portable: bool = False,
    ttl_days: int = 90,
    supersedes: str | None = None,
) -> dict:
    """Promote a finished, passed task into a redacted candidate knowledge card.

    Set portable=True before cross-project sharing to strip workspace, project,
    file hashes, and task IDs. Set supersedes=<old_card_id> to retire an outdated card.
    """
    task = tasks.read(task_id)
    if task.get("status") != "done" or (task.get("delivery") or {}).get("verdict") != "passed":
        raise ValueError("Only finished, passed tasks can be promoted to candidate cards")
    cid = card_id or f"task-{task_id}"
    if not re.fullmatch(r"[A-Za-z0-9_-]{2,80}", cid):
        raise ValueError("Card ID must be 2-80 alphanumeric, underscore, or hyphen characters")
    if ttl_days < 1:
        raise ValueError("ttl_days must be >= 1")

    parts: list[str] = []
    recheck_info = _recheck_summary(task)
    if recheck_info.get("counterexample"):
        parts.append(f"Counterexample: {recheck_info['counterexample']}")
    if recheck_info.get("scope_check"):
        parts.append(f"Scope: {recheck_info['scope_check']}")
    if not parts:
        parts.append(task.get("title") or task["requirement"][:120])

    claim = redact("; ".join(parts)[:360])
    now_dt = datetime.now(timezone.utc)
    checked_str = now_dt.strftime("%Y-%m-%d")
    expires_str = (now_dt + timedelta(days=ttl_days)).strftime("%Y-%m-%d")

    if portable:
        files: dict[str, str] = {}
        workspace_val = "*"
        project_val = "*"
        sources = ["redacted-task-summary"]
    else:
        files = {
            rel: digest
            for ev in (task.get("evidence") or {}).values()
            for rel, digest in (ev.get("files") or {}).items()
        }
        workspace_val = task["workspace"]
        project_val = task["project"]
        sources = [f"task:{task['id']}#r{task['revision']}"]

    card: dict = {
        "id": cid,
        "workspace": workspace_val,
        "project": project_val,
        "claim": claim,
        "limits": redact(
            "Derived from a single completed task; re-verify when requirements or dependencies change."
        ),
        "sources": sources,
        "files": files,
        "status": "candidate",
        "portable": portable,
        "checked": checked_str,
        "expires": expires_str,
        "environment": "any" if portable else task.get("env", "local"),
        "profiles": (task.get("acceptance") or {}).get("profiles", []),
    }
    if supersedes:
        card["supersedes"] = supersedes

    target = Path(dest) if dest else (paths.knowledge_dir() / "candidates" / "cards.json")
    superseded_info = None
    if not dry_run:
        existing = json.loads(target.read_text(encoding="utf-8")) if target.is_file() else []
        updated = [c for c in existing if c.get("id") != cid]
        updated.append(card)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(paths.dump(updated) + "\n", encoding="utf-8")
        if supersedes:
            superseded_info = knowledge.supersede(supersedes, cid, include_candidates=True)
    return {
        "card": card,
        "path": str(target),
        "written": not dry_run,
        "superseded": superseded_info,
    }
