"""Verified & candidate knowledge card loader and scoped search."""
from __future__ import annotations

import json
import re
from pathlib import Path
from agent_harness import paths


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
                    cards.append(dict(entry, _source=src.name))
    return cards


def search(
    query: str = "",
    *,
    workspace: str | None = None,
    project: str | None = None,
    profiles: list[str] | None = None,
    include_candidates: bool = False,
    limit: int = 5,
) -> list[dict]:
    """Search knowledge cards by workspace/project scope, matched profiles, and query tokens."""
    tokens = [
        tok.lower()
        for tok in re.findall(r"[A-Za-z0-9_]{2,}|[\u4e00-\u9fff]{2,}", query or "")
    ]
    prof_set = set(profiles or [])
    ranked: list[tuple[int, str, dict]] = []

    for card in load_cards(include_candidates=include_candidates):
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
            overlap = len(prof_set & card_profiles)
            score += overlap * 4
        haystack = " ".join(
            str(card.get(k, "")) for k in ("id", "claim", "limits")
        ).lower()
        for tok in tokens:
            if tok in haystack:
                score += 2

        if tokens or prof_set:
            if score <= (2 if card.get("status") == "verified" else 0):
                continue

        clean = {k: v for k, v in card.items() if not k.startswith("_")}
        ranked.append((score, str(card.get("checked", "")), clean))

    ranked.sort(key=lambda r: (r[0], r[1]), reverse=True)
    return [item for _, _, item in ranked[:limit]]
