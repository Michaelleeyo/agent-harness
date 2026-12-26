"""Independent blind review packet and structural verification gate.

A fresh reviewer inspects only original requests, actual file diffs, and recorded
evidence—never the primary agent's self-narrative—and can block completion via
critical/required findings without granting execution permissions.
"""
from __future__ import annotations

import hashlib
import json
import re

BLOCKING_SEVERITIES = {"critical", "required"}
ALL_SEVERITIES = BLOCKING_SEVERITIES | {"optional", "nit"}


def split_clauses(requests: list[str]) -> list[str]:
    """Split multi-turn raw requests into reviewable requirement clauses."""
    clauses: list[str] = []
    for turn in requests:
        for part in re.split(r"[。！？；，、.!?;,\n]+", turn):
            cleaned = part.strip()
            if cleaned:
                clauses.append(cleaned)
    return clauses


def build_packet(task: dict, snapshot_version: str, changes: list[dict]) -> dict:
    """Create a digest-bound review packet for an independent reviewer."""
    raw = task.get("requests") or [*task.get("superseded", []), task["requirement"]]
    clauses = split_clauses(raw)
    body = {
        "task": task["id"],
        "requests": raw,
        "clauses": clauses,
        "version": snapshot_version,
        "changes": changes,
        "evidence": task["evidence"],
    }
    encoded = json.dumps(
        [
            body,
            task["acceptance"],
            task["requirement"],
            task["scope"],
            task["preserve"],
            task["env"],
        ],
        sort_keys=True,
        ensure_ascii=False,
    ).encode("utf-8")
    return dict(body, digest=hashlib.sha256(encoded).hexdigest())


def _finding_problems(findings) -> list[str]:
    if not isinstance(findings, list):
        return ["Review findings must be a list"]
    blocking = False
    for item in findings:
        if isinstance(item, str):
            if not item.strip():
                return ["Finding text cannot be empty"]
            blocking = True
        elif isinstance(item, dict):
            severity = item.get("severity")
            summary = item.get("summary")
            if severity not in ALL_SEVERITIES or not isinstance(summary, str) or not summary.strip():
                return ["Each structured finding requires valid severity and non-empty summary"]
            if severity in BLOCKING_SEVERITIES:
                blocking = True
        else:
            return ["Unsupported finding entry format"]
    return ["Independent review has unresolved blocking findings"] if blocking else []


def problems(packet: dict, review: dict | None) -> list[str]:
    """Validate that a blind review matches the current packet digest and covers all clauses."""
    if not review or review.get("digest") != packet["digest"]:
        return ["Independent blind review required for current requests, file diff, and evidence"]
    coverage = review.get("coverage")
    if not coverage or not isinstance(coverage, list) or len(coverage) != len(packet["clauses"]):
        return ["Clause-by-clause requirement coverage is incomplete"]
    for entry in coverage:
        if (
            not isinstance(entry, dict)
            or not isinstance(entry.get("label"), str)
            or not isinstance(entry.get("reason"), str)
            or not entry["reason"].strip()
        ):
            return ["Each coverage entry must include label and non-empty reason"]
        evidence = packet["evidence"].get(entry["label"], {})
        if evidence.get("state") != "passed":
            return [f"Coverage entry '{entry['label']}' does not reference passed evidence"]
    if any(
        not isinstance(review.get(field), str) or not review[field].strip()
        for field in ("counterexample", "scope_check")
    ):
        return ["Review must record both counterexample and scope_check"]
    return _finding_problems(review.get("findings"))
