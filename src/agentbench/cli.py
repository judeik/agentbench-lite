"""CLI for AgentBench Lite."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from agentbench.models import TaskValidationError
from agentbench.runner import run_task


def main() -> None:
    parser = argparse.ArgumentParser(prog="agentbench")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="Evaluate a candidate patch")
    run.add_argument("task")
    run.add_argument("starter")
    run.add_argument("submission")
    args = parser.parse_args()
    try:
        result = run_task(Path(args.task), Path(args.starter), Path(args.submission))
        print(json.dumps(result.to_dict(), indent=2))
        raise SystemExit(0 if result.passed else 1)
    except (OSError, ValueError, json.JSONDecodeError, TaskValidationError) as exc:
        print(f"agentbench: error: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc


if __name__ == "__main__":
    main()
