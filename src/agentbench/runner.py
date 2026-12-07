"""Run a candidate patch against a trusted starter repository copy."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
from typing import Any

from agentbench.models import TaskSpec, load_submission, load_task, TaskValidationError


@dataclass(frozen=True, slots=True)
class CheckResult:
    name: str
    passed: bool
    detail: str


@dataclass(frozen=True, slots=True)
class BenchmarkResult:
    task_id: str
    passed: bool
    checks: tuple[CheckResult, ...]
    changed_paths: tuple[str, ...]
    patch_sha256: str
    elapsed_seconds: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "passed": self.passed,
            "checks": [asdict(item) for item in self.checks],
            "changed_paths": list(self.changed_paths),
            "patch_sha256": self.patch_sha256,
            "elapsed_seconds": round(self.elapsed_seconds, 6),
        }


def _hash_submission(submission: dict[str, str]) -> str:
    canonical = json.dumps(submission, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(canonical).hexdigest()


def _inside(root: Path, relative: str) -> Path:
    candidate = (root / relative).resolve()
    resolved_root = root.resolve()
    if candidate != resolved_root and resolved_root not in candidate.parents:
        raise TaskValidationError(f"path escapes workspace: {relative!r}")
    return candidate


def run_task(
    task_path: Path,
    starter_dir: Path,
    submission_path: Path,
) -> BenchmarkResult:
    """Evaluate a patch in a temporary workspace.

    WARNING: configured test commands execute with the current user's privileges.
    This function is intended for trusted submissions or a separately hardened sandbox.
    """
    started = time.monotonic()
    spec = load_task(str(task_path))
    submission = load_submission(str(submission_path))
    starter = starter_dir.resolve()
    if not starter.is_dir():
        raise TaskValidationError(f"starter directory does not exist: {starter}")
    allowed = set(spec.allowed_paths)
    changed = set(submission)
    unexpected = changed - allowed
    checks: list[CheckResult] = []
    checks.append(CheckResult(
        "allowed_paths",
        not unexpected,
        "all submitted paths are allowed" if not unexpected
        else f"unexpected paths: {sorted(unexpected)}",
    ))
    missing_required = set(spec.required_changed_paths) - changed
    checks.append(CheckResult(
        "required_changed_paths",
        not missing_required,
        "all required paths changed" if not missing_required
        else f"missing required paths: {sorted(missing_required)}",
    ))

    patch_hash = _hash_submission(submission)
    with tempfile.TemporaryDirectory(prefix="agentbench-") as temp_name:
        workspace = Path(temp_name) / "workspace"
        shutil.copytree(starter, workspace)
        write_ok = not unexpected
        if write_ok:
            for relative, contents in submission.items():
                target = _inside(workspace, relative)
                target.parent.mkdir(parents=True, exist_ok=True)
                # Refuse to replace symlinks in the copied starter.
                if target.is_symlink():
                    write_ok = False
                    break
                target.write_text(contents, encoding="utf-8")
        checks.append(CheckResult(
            "patch_application", write_ok,
            "patch applied" if write_ok else "patch rejected during path/symlink validation",
        ))

        source_text = ""
        if write_ok:
            chunks: list[str] = []
            for relative in submission:
                target = _inside(workspace, relative)
                if target.is_file():
                    try:
                        chunks.append(target.read_text(encoding="utf-8"))
                    except UnicodeDecodeError:
                        chunks.append("")
            source_text = "\n".join(chunks)
        required_ok = all(marker in source_text for marker in spec.required_strings)
        forbidden_hits = [marker for marker in spec.forbidden_strings if marker in source_text]
        checks.append(CheckResult(
            "required_markers", required_ok,
            "all required markers found" if required_ok else "one or more required markers missing",
        ))
        checks.append(CheckResult(
            "forbidden_markers", not forbidden_hits,
            "no forbidden markers found" if not forbidden_hits
            else f"forbidden markers found: {forbidden_hits}",
        ))

        if write_ok:
            for index, command in enumerate(spec.test_commands, start=1):
                try:
                    completed = subprocess.run(
                        list(command),
                        cwd=workspace,
                        capture_output=True,
                        text=True,
                        timeout=spec.timeout_seconds,
                        check=False,
                        shell=False,
                    )
                    passed = completed.returncode == 0
                    output = (completed.stdout + "\n" + completed.stderr).strip()
                    detail = f"exit={completed.returncode}; output={output[-1200:]}"
                except subprocess.TimeoutExpired:
                    passed = False
                    detail = f"timed out after {spec.timeout_seconds}s"
                except OSError as exc:
                    passed = False
                    detail = f"could not start command: {exc}"
                checks.append(CheckResult(f"test_command_{index}", passed, detail))
        else:
            for index, _ in enumerate(spec.test_commands, start=1):
                checks.append(CheckResult(f"test_command_{index}", False, "patch was not applied"))

    passed = all(item.passed for item in checks)
    return BenchmarkResult(
        spec.task_id, passed, tuple(checks), tuple(sorted(changed)),
        patch_hash, time.monotonic() - started,
    )
