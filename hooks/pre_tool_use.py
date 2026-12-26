#!/usr/bin/env python3
"""PreToolUse hook: block read-only violations, secret leaks, and dangerous commands."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agent_harness.hooks import pre_tool_use


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate a PreToolUse JSON event from stdin.")
    parser.add_argument("--strict", action="store_true", help="Block edits made without an active task.")
    args = parser.parse_args()

    raw = sys.stdin.read().strip()
    if not raw:
        return 0
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return 0

    decision, message = pre_tool_use(payload, strict=args.strict)
    if decision == "block":
        print(message, file=sys.stderr)
        return 2
    if decision == "warn" and message:
        print(message)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
