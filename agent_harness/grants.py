"""Strict local execution grants. Never writable by the model or client."""
import os
import stat
from pathlib import Path


def allowed(grant: str) -> bool:
    """Return True only when an exact grant string is authorized by the host."""
    path = os.environ.get("AGENT_HARNESS_GRANTS_FILE")
    if not path:
        return os.environ.get("AGENT_HARNESS_EXECUTE") == grant
    if not Path(path).is_absolute():
        return False
    try:
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        with os.fdopen(os.open(path, flags), "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or (info.st_mode & 0o077):
                return False
            data = stream.read(8193)
            return len(data) <= 8192 and grant in data.decode("utf-8").splitlines()
    except (OSError, UnicodeError):
        return False
