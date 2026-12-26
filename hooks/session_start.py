#!/usr/bin/env python3
"""SessionStart hook: remind the agent about open tasks to avoid duplicates."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agent_harness.hooks import session_start


def main() -> int:
    message = session_start()
    if message:
        print(message)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
