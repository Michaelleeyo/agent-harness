"""Verified & candidate knowledge card loader, freshness/expiry checks, supersede, and search."""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timezone
from pathlib import Path
from agent_harness import paths
from agent_harness.adapters.local import sha256_file

DEFAULT_MAX_AGE_DAYS = 180


def load_cards(include_candidates: bool = False) -> list[dict]:
    """Load knowledge cards from knowledge/common/cards.json (and optionally candidates)."""
    kb_root = paths.knowledge_dir()
    sources = [kb_root / "common" / "cards.json"]
    if include_candidates:
        sources.append(kb_root / "candidates" / "cards.json")
    cards: list[dict] = []
    for src in sources:
        if not src.is_file():
            continue
        try:
            data = json.loads(src.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(data, list):
            for entry in data:
                if isinstance(entry, dict) and entry.get("id"):
                    cards.append(dict(entry, _source=str(src)))
    return cards


def evaluate_card(
    card: dict,
    *,
    today: date | None = None,
    project_root: Path | None = None,
    max_age_days: int = DEFAULT_MAX_AGE_DAYS,
) -> tuple[str, list[str]]:
    """Evaluate card freshness and return (state, reasons) in {'active','expired','stale','superseded'}."""
    reasons: list[str] = []
    if card.get("status") == "superseded" or card.get("superseded_by"):
        target = card.get("superseded_by") or "newer card"
        return "superseded", [f"Superseded by {target}"]

    now_day = today or datetime.now(timezone.utc).date()
    expires_raw = card.get("expires")
    if isinstance(expires_raw, str) and expires_raw.strip():
        try:
            exp_day = date.fromisoformat(expires_raw.strip())
            if now_day > exp_day:
                reasons.append(f"Expired on {exp_day.isoformat()}")
        except ValueError:
            reasons.append(f"Invalid expires date: {expires_raw}")
    elif isinstance(card.get("checked"), str) and card["checked"].strip():
        try:
            checked_day = date.fromisoformat(card["checked"].strip())
            if (now_day - checked_day).days > max_age_days:
                reasons.append(f"Last checked {(now_day - checked_day).days}d ago (>{max_age_days}d)")
        except ValueError:
            pass

    if reasons:
        return "expired", reasons

    files_map = card.get("files") or {}
    if project_root and isinstance(files_map, dict) and files_map:
        root = Path(project_root).expanduser().resolve()
        for rel, expected_hash in files_map.items():
            candidate = (root / rel).resolve()
            if not candidate.is_relative_to(root) or not candidate.is_file():
                reasons.append(f"Referenced file missing: {rel}")
            elif sha256_file(candidate) != expected_hash:
                reasons.append(f"Referenced file changed: {rel}")
        if reasons:
            return "stale", reasons

    return "active", []


def supersede(old_id: str, new_id: str, *, include_candidates: bool = True) -> dict:
    """Mark an existing card as superseded by `new_id` across common/candidates files."""
    kb_root = paths.knowledge_dir()
    targets = [kb_root / "common" / "cards.json"]
    if include_candidates:
        targets.append(kb_root / "candidates" / "cards.json")

    updated_files: list[str] = []
    for path in targets:
        if not path.is_file():
            continue
        cards = json.loads(path.read_text(encoding="utf-8"))
        changed = False
        for card in cards:
            if isinstance(card, dict) and card.get("id") == old_id:
                card["status"] = "superseded"
                card["superseded_by"] = new_id
                card["superseded_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
                changed = True
        if changed:
            path.write_text(paths.dump(cards) + "\n", encoding="utf-8")
            updated_files.append(str(path))

    if not updated_files:
        raise ValueError(f"Card not found to supersede: {old_id}")
    return {"old_id": old_id, "new_id": new_id, "updated_files": updated_files}


def search(
    query: str = "",
    *,
    workspace: str | None = None,
    project: str | None = None,
    profiles: list[str] | None = None,
    include_candidates: bool = False,
    include_inactive: bool = False,
    project_root: Path | None = None,
    today: date | None = None,
    limit: int = 5,
) -> list[dict]:
    """Search knowledge cards, filtering out expired/stale/superseded cards by default."""
    tokens = [
        tok.lower()
        for tok in re.findall(r"[A-Za-z0-9_]{2,}|[\u4e00-\u9fff]{2,}", query or "")
    ]
    prof_set = set(profiles or [])
    ranked: list[tuple[int, str, dict]] = []

    for card in load_cards(include_candidates=include_candidates):
        freshness, reasons = evaluate_card(card, today=today, project_root=project_root)
        if freshness != "active" and not include_inactive:
            continue

        card_ws = card.get("workspace", "*")
        card_proj = card.get("project", "*")
        if workspace and card_ws not in ("*", "", workspace):
            continue
        if project and card_proj not in ("*", "", project):
            continue

        score = 0
        if card.get("status") == "verified":
            score += 2
        if workspace and card_ws == workspace:
            score += 3
        if project and card_proj == project:
            score += 3
        card_profiles = set(card.get("profiles") or [])
        if prof_set and card_profiles:
            score += len(prof_set & card_profiles) * 4
        haystack = " ".join(
            str(card.get(k, "")) for k in ("id", "claim", "limits")
        ).lower()
        for tok in tokens:
            if tok in haystack:
                score += 2

        if (tokens or prof_set) and not include_inactive:
            if score <= (2 if card.get("status") == "verified" else 0):
                continue

        clean = {k: v for k, v in card.items() if not k.startswith("_")}
        clean["freshness"] = freshness
        if reasons:
            clean["freshness_reasons"] = reasons
        ranked.append((score, str(card.get("checked", "")), clean))

    ranked.sort(key=lambda r: (r[0], r[1]), reverse=True)
    return [item for _, _, item in ranked[:limit]]
