# AgentBench Lite

**A deterministic, local benchmark runner for repository-level coding-agent submissions.**

AgentBench Lite evaluates a candidate patch against a task specification. It validates patch
paths, applies changes to a temporary copy of a trusted starter repository, runs explicitly
configured checks, and produces a structured result with per-check outcomes.

## What it measures

- Whether a submitted patch is syntactically valid and confined to allowed paths.
- Whether expected files are changed.
- Whether required and forbidden source markers are present.
- Whether configured test commands pass in an isolated temporary working directory.
- Per-task outcomes suitable for later aggregation in an evaluation study.

## Safety model and limitations

This is a **local benchmark harness, not a secure sandbox**. Running a candidate's test command
executes code with the current user's operating-system privileges. Only run code you trust, or
run the entire harness inside a disposable, hardened environment with no secrets, limited network,
resource controls, and least privilege. The harness does not defend against hostile symlinks,
kernel exploits, or all filesystem race conditions. Do not expose it as a multi-tenant service.

Patch input is a JSON object mapping relative file paths to replacement file contents. This
deliberately avoids applying arbitrary unified diffs or invoking Git on untrusted input.

## Install

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -e ".[dev]"
```

## Run the demo

```bash
agentbench run examples/task.json examples/starter examples/submission.json
```

Exit status is 0 for a passing task and 1 for a failed task. Invalid inputs return 2.

## Task format

See `examples/task.json`. A task includes:
- `task_id`: stable identifier;
- `allowed_paths`: files the candidate may change;
- `required_changed_paths`: files that must be changed;
- `checks`: transparent source-level checks and optional test commands.

A submission is JSON mapping paths to replacement contents. Test commands are explicit argument
arrays (not shell strings), and are run with `shell=False`.

## Python API

```python
from pathlib import Path
from agentbench import run_task

result = run_task(
    task_path=Path("examples/task.json"),
    starter_dir=Path("examples/starter"),
    submission_path=Path("examples/submission.json"),
)
print(result.to_dict())
```

## Development

```bash
pytest
ruff check .
ruff format --check .
mypy src
```

## Research extensions

Useful next studies include measuring pass rates across model families, task difficulty calibration,
patch-size versus success analysis, shortcut-resistance tests, and inter-rater agreement for human
task review. Report sample sizes, task selection, environment details, and uncertainty intervals.

## Responsible evaluation

Use code and task materials you own or are authorized to share. Never include secrets in benchmark
repositories. Keep private benchmark solutions private when required by the evaluation protocol.
Do not claim a benchmark is representative without evidence.

## License

MIT. Copyright (c) 2026 Jude Ojobor.
