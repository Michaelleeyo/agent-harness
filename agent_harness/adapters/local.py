"""Generic local-repository adapter (zero platform-specific assumptions)."""
import hashlib
from pathlib import Path

IGNORED_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    "dist",
    "build",
    ".idea",
    ".vscode",
}
IGNORED_SUFFIXES = {".pyc", ".pyo", ".pyd", ".so", ".dylib", ".DS_Store"}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def is_tracked_file(rel: Path) -> bool:
    if any(part in IGNORED_DIRS for part in rel.parts):
        return False
    if rel.name == ".DS_Store" or rel.suffix in IGNORED_SUFFIXES:
        return False
    return True


class LocalAdapter:
    """Default adapter for any local source directory or Git workspace."""

    name = "local"

    def project_root(self, task: dict) -> Path:
        raw = task.get("project_root")
        if not raw:
            raise ValueError("Task is missing project_root")
        root = Path(raw).expanduser().resolve()
        if not root.is_dir():
            raise ValueError(f"Project root does not exist: {root}")
        return root

    def snapshot(self, task: dict) -> dict[str, str]:
        root = self.project_root(task)
        result: dict[str, str] = {}
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.is_symlink():
                continue
            resolved = path.resolve()
            if not resolved.is_relative_to(root):
                continue
            rel = path.relative_to(root)
            if not is_tracked_file(rel):
                continue
            result[rel.as_posix()] = sha256_file(resolved)
        return result

    def fingerprint(self, task: dict, rel_path: str) -> str:
        root = self.project_root(task)
        candidate = (root / rel_path).resolve()
        if not candidate.is_relative_to(root):
            raise ValueError(f"Tracked path escapes project root: {rel_path}")
        if not candidate.is_file() or candidate.is_symlink():
            return "missing"
        return sha256_file(candidate)

    def static_probes(self, task: dict, requested: list[str]) -> list[dict]:
        return []
