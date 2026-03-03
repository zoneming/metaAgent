from __future__ import annotations

from typing import Any, Protocol, cast

from backend.sandbox.contracts import (
    SandboxErrorEnvelope,
    SandboxExecutionRequest,
    SandboxExecutionResponse,
)
from backend.sandbox.sanitizer import sanitize_execution_payload

_DEFAULT_IMAGE = "python:3.12-alpine"
_DEFAULT_TIMEOUT_SECONDS = 5
_DEFAULT_MEMORY_MB = 128
_DEFAULT_PIDS_LIMIT = 64
_SAFE_CHARACTERS = frozenset("0123456789+-*/(). %")


class _ContainerLike(Protocol):
    def wait(self, timeout: int) -> dict[str, Any]: ...

    def logs(self, stdout: bool = True, stderr: bool = True) -> bytes: ...

    def remove(self, force: bool = False) -> None: ...


class _ContainersLike(Protocol):
    def run(self, **kwargs: Any) -> _ContainerLike: ...


class _DockerClientLike(Protocol):
    containers: _ContainersLike


class DockerSandboxExecutor:
    def __init__(
        self,
        *,
        docker_client_factory: Any | None = None,
        image: str = _DEFAULT_IMAGE,
        timeout_seconds: int = _DEFAULT_TIMEOUT_SECONDS,
        memory_limit_mb: int = _DEFAULT_MEMORY_MB,
        pids_limit: int = _DEFAULT_PIDS_LIMIT,
    ) -> None:
        self._docker_client_factory = docker_client_factory or self._default_client_factory
        self._image = image
        self._timeout_seconds = timeout_seconds
        self._memory_limit_mb = memory_limit_mb
        self._pids_limit = pids_limit

    def execute(self, request: SandboxExecutionRequest) -> dict[str, Any]:
        expression = request.expression.strip()
        if not expression or any(char not in _SAFE_CHARACTERS for char in expression):
            return self._error_payload(
                code="sandbox_invalid_input",
                message="Only arithmetic expressions are allowed.",
            )

        script = self._build_expression_script(expression)
        command = ["python", "-c", script]
        container: _ContainerLike | None = None
        try:
            client = cast(_DockerClientLike, self._docker_client_factory())
            container = client.containers.run(
                image=self._image,
                command=command,
                detach=True,
                network_mode="none",
                mem_limit=f"{self._memory_limit_mb}m",
                pids_limit=self._pids_limit,
                read_only=True,
                cap_drop=["ALL"],
                security_opt=["no-new-privileges"],
                stdout=True,
                stderr=True,
            )
            wait_result = container.wait(timeout=self._timeout_seconds)
            status_code = int(wait_result.get("StatusCode", 1))
            logs = container.logs(stdout=True, stderr=True).decode("utf-8", errors="replace")
            if status_code != 0:
                return sanitize_execution_payload(
                    {
                        "ok": False,
                        "error": {
                            "code": "sandbox_runtime_error",
                            "message": "Calculation failed in sandbox.",
                        },
                        "trace": logs,
                    }
                )

            result = logs.strip().splitlines()
            rendered_result = result[-1] if result else ""
            return sanitize_execution_payload(
                {
                    "ok": True,
                    "result": rendered_result,
                    "execution_code": script,
                    "internal_command": "python -c [generated]",
                }
            )
        except TimeoutError:
            return self._error_payload(
                code="sandbox_timeout",
                message="Calculation timed out. Please simplify and try again.",
            )
        except Exception:
            return self._error_payload(
                code="sandbox_unavailable",
                message="Sandbox execution is temporarily unavailable.",
            )
        finally:
            if container is not None:
                try:
                    container.remove(force=True)
                except Exception:
                    pass

    def _error_payload(self, *, code: str, message: str) -> dict[str, Any]:
        response = SandboxExecutionResponse(
            ok=False,
            error=SandboxErrorEnvelope(code=code, message=message),
        )
        return sanitize_execution_payload(response.to_payload())

    @staticmethod
    def _build_expression_script(expression: str) -> str:
        safe_expression = repr(expression)
        return (
            "expression = "
            + safe_expression
            + "\n"
            + "allowed = set('0123456789+-*/(). %')\n"
            + "if any(char not in allowed for char in expression):\n"
            + "    raise ValueError('Invalid expression')\n"
            + "print(eval(expression, {'__builtins__': {}}, {}))\n"
        )

    @staticmethod
    def _default_client_factory() -> Any:
        try:
            import docker  # type: ignore[import-not-found]
        except Exception as exc:
            raise RuntimeError("Docker SDK is not available.") from exc
        return docker.from_env()

