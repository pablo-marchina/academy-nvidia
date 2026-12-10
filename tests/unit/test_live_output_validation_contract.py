from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

from scripts.validate_live_outputs import _validation_exit_code, validation_client_headers, wait_for_workflow


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def test_rapidfuzz_is_a_mandatory_runtime_dependency() -> None:
    payload = tomllib.loads((PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    dependencies = payload["project"]["dependencies"]

    assert any(str(item).startswith("rapidfuzz") for item in dependencies)


def test_live_validation_fails_when_any_sample_does_not_pass() -> None:
    assert _validation_exit_code([{"passed": True}, {"passed": False}]) == 1
    assert _validation_exit_code([{"passed": True}, {"passed": True}]) == 0
    assert _validation_exit_code([]) == 1


def test_live_product_validation_uses_configured_proxy_key(monkeypatch) -> None:
    monkeypatch.setenv("APP_MODE", "product")
    monkeypatch.setenv("INTERNAL_PROXY_KEY", "x" * 32)
    assert validation_client_headers() == {"x-internal-proxy-key": "x" * 32}


def test_live_product_validation_requires_proxy_key(monkeypatch) -> None:
    monkeypatch.setenv("APP_MODE", "product")
    monkeypatch.delenv("INTERNAL_PROXY_KEY", raising=False)
    with pytest.raises(RuntimeError, match="configured internal proxy key"):
        validation_client_headers()


def test_live_validation_polls_until_terminal() -> None:
    class Response:
        status_code = 200
        def __init__(self, status):
            self.status = status
        def json(self):
            return {"status": self.status}

    class Client:
        def __init__(self):
            self.statuses = iter(["queued", "running", "completed"])
        def get(self, path):
            assert path == "/workflows/product-runs/test-id"
            return Response(next(self.statuses))

    assert wait_for_workflow(Client(), "test-id", interval=0).json()["status"] == "completed"


def test_live_validation_timeout_does_not_pass() -> None:
    class Response:
        status_code = 200
        def json(self):
            return {"status": "queued"}

    class Client:
        def get(self, path):
            return Response()

    with pytest.raises(TimeoutError):
        wait_for_workflow(Client(), "test-id", timeout=0)
