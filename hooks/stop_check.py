#!/usr/bin/env python3
"""Stop hook: warn (or block with --strict) when active tasks still have open gates."""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agent_harness.hooks import stop_check


def main() -> int:
    parser = argparse.ArgumentParser(description="Check active tasks before ending a session.")
    parser.add_argument("--strict", action="store_true", help="Exit 2 when active tasks remain incomplete.")
    args = parser.parse_args()

    message, pending = stop_check()
    if message:
        stream = sys.stderr if (args.strict and pending) else sys.stdout
        print(message, file=stream)
    return 2 if (args.strict and pending) else 0


if __name__ == "__main__":
    raise SystemExit(main())
