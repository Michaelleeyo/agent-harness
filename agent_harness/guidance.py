"""Progressive disclosure of scenario-specific engineering profiles."""
from typing import Iterator
from agent_harness.paths import profiles_dir

AVAILABLE_PROFILES = ("debugging", "frontend", "sql", "visual")


def instructions(plan: dict) -> Iterator[str]:
    """Yield scenario-specific guidance text only when matched by the active plan."""
    active = set(plan.get("profiles", []))
    if "fix" in active:
        active.add("debugging")
    if "release" in active:
        active.add("frontend")
    root = profiles_dir()
    for name in sorted(active & set(AVAILABLE_PROFILES)):
        path = root / f"{name}.md"
        if path.is_file():
            yield path.read_text(encoding="utf-8").strip()
