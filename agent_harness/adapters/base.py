"""Pluggable project adapter protocol."""
from pathlib import Path
from typing import Protocol


class ProjectAdapter(Protocol):
    """Minimal contract for connecting any repository or platform to agent-harness."""

    name: str

    def project_root(self, task: dict) -> Path:
        """Return the resolved root directory for the task's target project."""
        ...

    def snapshot(self, task: dict) -> dict[str, str]:
        """Return a deterministic mapping of relative file paths to SHA-256 hashes."""
        ...

    def fingerprint(self, task: dict, rel_path: str) -> str:
        """Return the SHA-256 hex digest of a tracked file, or 'missing'."""
        ...

    def static_probes(self, task: dict, requested: list[str]) -> list[dict]:
        """Optional read-only static checks executed during acceptance evaluation."""
        ...
