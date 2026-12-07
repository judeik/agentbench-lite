"""Validated benchmark task and patch data structures."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Any
import json


class TaskValidationError(ValueError):
    """Raised for malformed or unsafe benchmark inputs."""


@dataclass(frozen=True, slots=True)
class TaskSpec:
    task_id: str
    allowed_paths: tuple[str, ...]
    required_changed_paths: tuple[str, ...]
    required_strings: tuple[str, ...]
    forbidden_strings: tuple[str, ...]
    test_commands: tuple[tuple[str, ...], ...]
    timeout_seconds: int = 30

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "TaskSpec":
        task_id = raw.get("task_id")
        if not isinstance(task_id, str) or not task_id.strip():
            raise TaskValidationError("task_id must be a non-empty string")
        allowed = _string_tuple(raw.get("allowed_paths", []), "allowed_paths")
        required_paths = _string_tuple(
            raw.get("required_changed_paths", []), "required_changed_paths"
        )
        required = _string_tuple(raw.get("required_strings", []), "required_strings")
        forbidden = _string_tuple(raw.get("forbidden_strings", []), "forbidden_strings")
        if not allowed:
            raise TaskValidationError("allowed_paths cannot be empty")
        for path in allowed + required_paths:
            _validate_relative_path(path)
        if not set(required_paths).issubset(set(allowed)):
            raise TaskValidationError("required_changed_paths must be included in allowed_paths")
        commands_raw = raw.get("test_commands", [])
        if not isinstance(commands_raw, list):
            raise TaskValidationError("test_commands must be a list of argument arrays")
        commands: list[tuple[str, ...]] = []
        for command in commands_raw:
            if (not isinstance(command, list) or not command
                    or not all(isinstance(part, str) and part for part in command)):
                raise TaskValidationError("each test command must be a non-empty string array")
            commands.append(tuple(command))
        timeout = raw.get("timeout_seconds", 30)
        if type(timeout) is not int or not 1 <= timeout <= 300:
            raise TaskValidationError("timeout_seconds must be an integer from 1 to 300")
        return cls(task_id, allowed, required_paths, required, forbidden, tuple(commands), timeout)


def _string_tuple(value: object, field: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(item, str) and item for item in value):
        raise TaskValidationError(f"{field} must be a list of non-empty strings")
    return tuple(value)


def _validate_relative_path(value: str) -> None:
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise TaskValidationError(f"unsafe relative path: {value!r}")
    if "\\" in value or value.startswith("~"):
        raise TaskValidationError(f"unsafe path syntax: {value!r}")


def load_task(path: str) -> TaskSpec:
    with open(path, encoding="utf-8") as handle:
        raw = json.load(handle)
    if not isinstance(raw, dict):
        raise TaskValidationError("task file must contain a JSON object")
    return TaskSpec.from_dict(raw)


def load_submission(path: str) -> dict[str, str]:
    with open(path, encoding="utf-8") as handle:
        raw = json.load(handle)
    if not isinstance(raw, dict) or not all(
        isinstance(key, str) and isinstance(value, str) for key, value in raw.items()
    ):
        raise TaskValidationError("submission must map relative paths to text contents")
    for key in raw:
        _validate_relative_path(key)
    return raw
