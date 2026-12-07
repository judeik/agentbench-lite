import pytest

from agentbench.models import TaskSpec, TaskValidationError


def valid_task() -> dict[str, object]:
    return {
        "task_id": "task-1",
        "allowed_paths": ["src/module.py"],
        "required_changed_paths": ["src/module.py"],
        "required_strings": ["def f"],
        "forbidden_strings": ["eval("],
        "test_commands": [["python", "-m", "pytest"]],
    }


def test_valid_task_loads() -> None:
    spec = TaskSpec.from_dict(valid_task())
    assert spec.task_id == "task-1"


@pytest.mark.parametrize("path", ["../escape.py", "/absolute.py", "src/../../escape.py"])
def test_rejects_unsafe_paths(path: str) -> None:
    raw = valid_task()
    raw["allowed_paths"] = [path]
    raw["required_changed_paths"] = [path]
    with pytest.raises(TaskValidationError):
        TaskSpec.from_dict(raw)


def test_required_paths_must_be_allowed() -> None:
    raw = valid_task()
    raw["required_changed_paths"] = ["other.py"]
    with pytest.raises(TaskValidationError):
        TaskSpec.from_dict(raw)


def test_rejects_shell_string_command() -> None:
    raw = valid_task()
    raw["test_commands"] = ["pytest"]  # type: ignore[assignment]
    with pytest.raises(TaskValidationError):
        TaskSpec.from_dict(raw)
