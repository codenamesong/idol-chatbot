from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient


class FakeAgent:
    calls: list[dict] = []

    def invoke(self, _input: dict, *, context: object) -> dict:
        self.calls.append(_input)
        return {"messages": [SimpleNamespace(content="@별빛, 응원 고마워!")]}


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("UPSTAGE_API_KEY", "test-upstage-key")
    monkeypatch.setenv("SERVICE_API_KEY", "test-service-key")
    monkeypatch.setenv("MANAGER_PASSWORD", "test-manager-password")

    from app import main
    from app.agents.idol_agent import get_idol_agent
    from app.core.config import get_settings
    from app.db import connection as db_connection

    database_path = tmp_path / "idol.db"
    photos_path = tmp_path / "photos"
    monkeypatch.setattr(db_connection, "DATABASE_PATH", database_path)
    monkeypatch.setattr(main, "PHOTO_DIRECTORY", photos_path)
    monkeypatch.setattr(main, "PROJECT_ROOT", tmp_path)
    get_settings.cache_clear()
    FakeAgent.calls.clear()
    main.app.dependency_overrides[get_idol_agent] = FakeAgent

    with TestClient(main.app) as test_client:
        yield test_client

    main.app.dependency_overrides.clear()
    get_settings.cache_clear()
