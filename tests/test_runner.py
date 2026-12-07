import json
from pathlib import Path

from agentbench.runner import run_task


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value), encoding="utf-8")


def setup_case(tmp_path: Path, submission: dict[str, str]):
    starter = tmp_path / "starter"
    starter.mkdir()
    (starter / "module.py").write_text("def greet(name):\n    return name\n", encoding="utf-8")
    task = {
        "task_id": "greeting",
        "allowed_paths": ["module.py"],
        "required_changed_paths": ["module.py"],
        "required_strings": ["def greet", "strip"],
        "forbidden_strings": ["eval("],
        "test_commands": [],
        "timeout_seconds": 5,
    }
    task_path = tmp_path / "task.json"
    submission_path = tmp_path / "submission.json"
    write_json(task_path, task)
    write_json(submission_path, submission)
    return task_path, starter, submission_path


def test_passing_patch(tmp_path: Path) -> None:
    task, starter, submission = setup_case(
        tmp_path, {"module.py": "def greet(name):\n    return name.strip()\n"}
    )
    result = run_task(task, starter, submission)
    assert result.passed
    assert result.patch_sha256


def test_forbidden_marker_fails(tmp_path: Path) -> None:
    task, starter, submission = setup_case(
        tmp_path, {"module.py": "def greet(name):\n    return eval(name).strip()\n"}
    )
    result = run_task(task, starter, submission)
    assert not result.passed


def test_unapproved_path_fails(tmp_path: Path) -> None:
    task, starter, submission = setup_case(
        tmp_path, {"module.py": "def greet(name):\n    return name.strip()\n", "extra.py": "x=1"}
    )
    result = run_task(task, starter, submission)
    assert not result.passed
    assert any(item.name == "allowed_paths" and not item.passed for item in result.checks)


def test_test_command_executes_in_temp_workspace(tmp_path: Path) -> None:
    starter = tmp_path / "starter"
    starter.mkdir()
    (starter / "module.py").write_text("VALUE = 0\n", encoding="utf-8")
    task_path = tmp_path / "task.json"
    submission_path = tmp_path / "submission.json"
    write_json(task_path, {
        "task_id": "test-command",
        "allowed_paths": ["module.py"],
        "required_changed_paths": ["module.py"],
        "required_strings": ["VALUE = 1"],
        "forbidden_strings": [],
        "test_commands": [[__import__("sys").executable, "-c", "from pathlib import Path; assert Path('module.py').read_text().strip() == 'VALUE = 1'"]],
        "timeout_seconds": 10,
    })
    write_json(submission_path, {"module.py": "VALUE = 1\n"})
    result = run_task(task_path, starter, submission_path)
    assert result.passed
