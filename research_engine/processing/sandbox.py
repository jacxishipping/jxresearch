"""Isolated disposable Docker container sandbox for authorized code verification."""

from __future__ import annotations

import asyncio
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

from research_engine.core.config import Settings, get_settings
from research_engine.core.exceptions import ApprovalRequiredError


@dataclass
class SandboxExecutionResult:
    status: str  # passed, failed, skipped, timed_out
    exit_code: int | None
    stdout: str
    stderr: str
    reason: str = ""


class CodeSandboxRunner:
    """Executes verified code snippets inside hardened ephemeral Docker containers.

    Never falls back to host execution when Docker is unavailable or disabled.
    Requires an explicit human approval flag before running untrusted code.
    """

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    async def execute_python(
        self,
        code: str,
        *,
        approval_granted: bool,
    ) -> SandboxExecutionResult:
        if not approval_granted:
            raise ApprovalRequiredError(
                "Human approval is required before executing external code in sandbox"
            )

        if not self.settings.sandbox_docker_enabled:
            return SandboxExecutionResult(
                status="skipped",
                exit_code=None,
                stdout="",
                stderr="",
                reason="SANDBOX_DOCKER_ENABLED is false; code remains untested.",
            )

        docker_bin = shutil.which("docker")
        if not docker_bin:
            return SandboxExecutionResult(
                status="skipped",
                exit_code=None,
                stdout="",
                stderr="",
                reason="Docker binary not available on host; refusing host subprocess execution.",
            )

        with tempfile.TemporaryDirectory(prefix="jx_sandbox_") as tmpdir:
            script_path = Path(tmpdir) / "snippet.py"
            script_path.write_text(code, encoding="utf-8")

            cmd = [
                docker_bin,
                "run",
                "--rm",
                "--network=none",
                "--read-only",
                "--cap-drop=ALL",
                "--security-opt=no-new-privileges:true",
                "--user=65534:65534",
                f"--memory={self.settings.sandbox_memory_limit}",
                "--cpus=0.5",
                "--pids-limit=32",
                "-v",
                f"{tmpdir}:/workspace:ro",
                self.settings.sandbox_docker_image,
                "python",
                "/workspace/snippet.py",
            ]
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            try:
                stdout_b, stderr_b = await asyncio.wait_for(
                    proc.communicate(),
                    timeout=self.settings.sandbox_timeout_seconds,
                )
            except TimeoutError:
                proc.kill()
                await proc.communicate()
                return SandboxExecutionResult(
                    status="timed_out",
                    exit_code=None,
                    stdout="",
                    stderr="Execution timed out inside isolated container.",
                )

            exit_code = proc.returncode or 0
            return SandboxExecutionResult(
                status="passed" if exit_code == 0 else "failed",
                exit_code=exit_code,
                stdout=stdout_b.decode("utf-8", errors="replace")[:4000],
                stderr=stderr_b.decode("utf-8", errors="replace")[:4000],
            )
