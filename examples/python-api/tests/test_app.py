import io
import json
from typing import Any

import pytest

from python_api import app, db


def test_health_names_the_service() -> None:
    assert app.route("/health") == (200, {"status": "ok", "service": "python-api"})


def test_unknown_path_is_404() -> None:
    status, _ = app.route("/nope")
    assert status == 404


@pytest.mark.parametrize("alias", ["a/b", "a:80", "UPPER", "a b", "-a", "127.0.0.1/x"])
def test_peer_alias_is_validated(alias: str) -> None:
    status, _ = app.peer_health(alias)
    assert status == 400


def test_peer_is_called_by_alias_on_port_3000(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeResponse(io.BytesIO):
        status = 200

        def __enter__(self) -> "FakeResponse":
            return self

    called: list[str] = []

    def fake_urlopen(url: str, timeout: int) -> FakeResponse:
        called.append(url)
        return FakeResponse(
            json.dumps({"status": "ok", "service": "nest-api"}).encode()
        )

    monkeypatch.setattr(app, "urlopen", fake_urlopen)

    status, body = app.peer_health("nest-api")

    assert called == ["http://nest-api:3000/health"]
    assert status == 200
    assert body["body"] == {"status": "ok", "service": "nest-api"}


def test_unreachable_peer_is_502(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(url: str, timeout: int) -> Any:
        raise OSError("name resolution failed")

    monkeypatch.setattr(app, "urlopen", refuse)

    status, _ = app.peer_health("gone")
    assert status == 502


def test_database_failure_is_503(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail() -> dict[str, str]:
        raise db.DatabaseError("database not reachable")

    monkeypatch.setattr(db, "info", fail)

    assert app.route("/db") == (503, {"error": "database not reachable"})
