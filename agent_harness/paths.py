"""Path resolution and JSON serialization helpers."""
import json
import os
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent


def data_dir() -> Path:
    override = os.environ.get("AGENT_HARNESS_DATA")
    if override:
        return Path(override).expanduser().resolve()
    return BASE / "data"


def db_path() -> Path:
    override = os.environ.get("AGENT_HARNESS_DB")
    if override:
        return Path(override).expanduser().resolve()
    return data_dir() / "tasks" / "state.sqlite"


def knowledge_dir() -> Path:
    override = os.environ.get("AGENT_HARNESS_KNOWLEDGE")
    if override:
        return Path(override).expanduser().resolve()
    return BASE / "knowledge"


def profiles_dir() -> Path:
    return BASE / "profiles"


def dump(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)
