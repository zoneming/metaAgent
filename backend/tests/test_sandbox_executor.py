from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from backend.sandbox.contracts import SandboxExecutionRequest
from backend.sandbox.executor import DockerSandboxExecutor


@dataclass
class _FakeContainer:
    wait_payload: dict[str, Any] | None = None
    wait_error: Exception | None = None
    logs_payload: bytes = b""
    removed: bool = False

    def wait(self, timeout: int) -> dict[str, Any]:
        if self.wait_error is not None:
            raise self.wait_error
        return self.wait_payload or {"StatusCode": 0}

    def logs(self, stdout: bool = True, stderr: bool = True) -> bytes:
        return self.logs_payload

    def remove(self, force: bool = False) -> None:
        self.removed = force


class _FakeContainers:
    def __init__(self, container: _FakeContainer) -> None:
        self._container = container
        self.run_calls: list[dict[str, Any]] = []

    def run(self, **kwargs: Any) -> _FakeContainer:
        self.run_calls.append(kwargs)
        return self._container


class _FakeDockerClient:
    def __init__(self, container: _FakeContainer) -> None:
        self.containers = _FakeContainers(container)


def test_executor_enforces_hardening_defaults_and_sanitizes_success_payload() -> None:
    container = _FakeContainer(wait_payload={"StatusCode": 0}, logs_payload=b"5\n")
    client = _FakeDockerClient(container)
    executor = DockerSandboxExecutor(docker_client_factory=lambda: client)

    payload = executor.execute(SandboxExecutionRequest(expression="2 + 3"))

    assert payload["ok"] is True
    assert payload["result"] == "5"
    assert "execution_code" not in payload
    assert "internal_command" not in payload
    assert "trace" not in payload
    assert container.removed is True

    run_call = client.containers.run_calls[0]
    assert run_call["network_mode"] == "none"
    assert run_call["read_only"] is True
    assert run_call["pids_limit"] == 64
    assert run_call["mem_limit"] == "128m"
    assert run_call["cap_drop"] == ["ALL"]
    assert run_call["security_opt"] == ["no-new-privileges"]


def test_executor_returns_timeout_envelope_and_cleans_up_container() -> None:
    container = _FakeContainer(wait_error=TimeoutError("deadline exceeded"))
    client = _FakeDockerClient(container)
    executor = DockerSandboxExecutor(docker_client_factory=lambda: client, timeout_seconds=1)

    payload = executor.execute(SandboxExecutionRequest(expression="2 / 0"))

    assert payload == {
        "ok": False,
        "error": {
            "code": "sandbox_timeout",
            "message": "Calculation timed out. Please simplify and try again.",
        },
    }
    assert container.removed is True


def test_executor_returns_runtime_error_envelope_without_internal_trace() -> None:
    trace = b"Traceback (most recent call last): ZeroDivisionError: division by zero"
    container = _FakeContainer(wait_payload={"StatusCode": 1}, logs_payload=trace)
    client = _FakeDockerClient(container)
    executor = DockerSandboxExecutor(docker_client_factory=lambda: client)

    payload = executor.execute(SandboxExecutionRequest(expression="1 / 0"))

    assert payload == {
        "ok": False,
        "error": {
            "code": "sandbox_runtime_error",
            "message": "Calculation failed in sandbox.",
        },
    }
    assert container.removed is True
