import pytest
from fastapi.testclient import TestClient

from tests.conftest import FakeAgent

SERVICE_KEY = "test-service-key"


def signup_and_login(client: TestClient, username: str, password: str) -> str:
    response = client.post(
        "/auth/signup",
        json={"username": username, "password": password, "nickname": "별빛"},
    )
    assert response.status_code == 201
    login = client.post("/auth/login", json={"username": username, "password": password})
    assert login.status_code == 200
    return login.json()["access_token"]


def test_health_and_version_are_public(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok"}
    version = client.get("/version")
    assert version.status_code == 200
    assert set(version.json()) == {"git_sha", "deployed_at"}


def test_post_creation_requires_service_key(client: TestClient) -> None:
    from app import main
    from app.agents.idol_agent import get_idol_agent

    token = signup_and_login(client, "fan-post", "fan-password")

    def model_must_not_start() -> None:
        raise AssertionError("the model dependency must not run without the service key")

    main.app.dependency_overrides[get_idol_agent] = model_must_not_start
    response = client.post(
        "/fan/idols/1/posts",
        headers={"Authorization": f"Bearer {token}"},
        json={"content": "오늘도 응원해!"},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "서비스 API 키가 필요합니다"
    assert FakeAgent.calls == []


def test_post_requires_login_and_does_not_call_model(client: TestClient) -> None:
    response = client.post(
        "/fan/idols/1/posts",
        headers={"X-API-Key": SERVICE_KEY},
        json={"content": "로그인 전 요청"},
    )
    assert response.status_code == 401
    assert FakeAgent.calls == []


def test_missing_idol_does_not_call_model(client: TestClient) -> None:
    token = signup_and_login(client, "fan-missing-idol", "fan-password")
    response = client.post(
        "/fan/idols/9999/posts",
        headers={"Authorization": f"Bearer {token}", "X-API-Key": SERVICE_KEY},
        json={"content": "없는 아이돌에게 보낸 글"},
    )
    assert response.status_code == 404
    assert FakeAgent.calls == []


@pytest.mark.parametrize("content", ["", "   ", "\n\t"])
def test_empty_post_does_not_call_model(client: TestClient, content: str) -> None:
    token = signup_and_login(client, "fan-empty", "fan-password")
    response = client.post(
        "/fan/idols/1/posts",
        headers={"Authorization": f"Bearer {token}", "X-API-Key": SERVICE_KEY},
        json={"content": content},
    )
    assert response.status_code == 422
    assert FakeAgent.calls == []


def test_comment_creation_requires_service_key(client: TestClient) -> None:
    token = signup_and_login(client, "fan-comment", "fan-password")
    post = client.post(
        "/fan/idols/1/posts",
        headers={"Authorization": f"Bearer {token}", "X-API-Key": SERVICE_KEY},
        json={"content": "댓글 보안 확인용 게시글"},
    )
    assert post.status_code == 201
    response = client.post(
        f"/posts/{post.json()['post_id']}/comments",
        headers={"Authorization": f"Bearer {token}"},
        json={"content": "이 댓글은 키 없이 거부되어야 해"},
    )
    assert response.status_code == 401


def test_empty_comment_does_not_call_model(client: TestClient) -> None:
    token = signup_and_login(client, "fan-empty-comment", "fan-password")
    headers = {"Authorization": f"Bearer {token}", "X-API-Key": SERVICE_KEY}
    post = client.post("/fan/idols/1/posts", headers=headers, json={"content": "댓글 검사용 글"})
    assert post.status_code == 201
    FakeAgent.calls.clear()
    response = client.post(
        f"/posts/{post.json()['post_id']}/comments",
        headers=headers,
        json={"content": "   "},
    )
    assert response.status_code == 422
    assert FakeAgent.calls == []


def test_post_and_comment_reply_keep_thread_order(client: TestClient) -> None:
    token = signup_and_login(client, "fan-thread", "fan-password")
    headers = {"Authorization": f"Bearer {token}", "X-API-Key": SERVICE_KEY}
    post = client.post("/fan/idols/1/posts", headers=headers, json={"content": "오늘도 응원해!"})
    assert post.status_code == 201
    first_idol_comment = post.json()["idol_comment"]["comment_id"]
    fan_comment = client.post(
        f"/posts/{post.json()['post_id']}/comments",
        headers=headers,
        json={"content": "무대 기다릴게!", "parent_comment_id": first_idol_comment},
    )
    assert fan_comment.status_code == 201
    assert fan_comment.json()["idol_reply"]["parent_comment_id"] == fan_comment.json()["comment"]["comment_id"]
    listed = client.get(
        f"/posts/{post.json()['post_id']}/comments",
        headers={"Authorization": f"Bearer {token}"},
    ).json()["comments"]
    assert [comment["author_type"] for comment in listed] == ["idol", "fan", "idol"]
    assert listed[-1]["parent_comment_id"] == listed[-2]["comment_id"]


def test_photo_request_without_generator_returns_fallback(client: TestClient) -> None:
    token = signup_and_login(client, "fan-photo", "fan-password")
    response = client.post(
        "/fan/idols/1/posts",
        headers={"Authorization": f"Bearer {token}", "X-API-Key": SERVICE_KEY},
        json={"content": "라디오 하는 사진 보내 줘"},
    )
    assert response.status_code == 201
    assert response.json()["idol_comment"]["photo_url"] is None
    assert "사진을 만들 수 없어서" in response.json()["idol_comment"]["content"]


def test_manager_routes_require_service_key(client: TestClient) -> None:
    manager = client.post(
        "/auth/login",
        json={"username": "manager", "password": "test-manager-password"},
    )
    assert manager.status_code == 200
    response = client.post(
        "/manager/schedules",
        headers={"Authorization": f"Bearer {manager.json()['access_token']}"},
        json={
            "idol_id": 1,
            "title": "테스트 일정",
            "kind": "라이브",
            "starts_at": "2027-01-30T20:00",
        },
    )
    assert response.status_code == 401


def test_manager_password_comes_from_environment(client: TestClient) -> None:
    old_password = client.post("/auth/login", json={"username": "manager", "password": "manager1234"})
    new_password = client.post("/auth/login", json={"username": "manager", "password": "test-manager-password"})
    assert old_password.status_code == 401
    assert new_password.status_code == 200


def test_fan_post_is_stored_in_sqlite(client: TestClient) -> None:
    from app.db import connection as db_connection

    token = signup_and_login(client, "fan-persist", "fan-password")
    response = client.post(
        "/fan/idols/1/posts",
        headers={"Authorization": f"Bearer {token}", "X-API-Key": SERVICE_KEY},
        json={"content": "다음 라이브도 기다릴게!"},
    )
    assert response.status_code == 201
    post_id = response.json()["post_id"]
    connection = db_connection.connect_db()
    try:
        stored = connection.execute("SELECT post_id FROM posts WHERE post_id = ?", (post_id,)).fetchone()
    finally:
        connection.close()
    assert stored is not None


def test_memories_are_private_to_each_fan(client: TestClient) -> None:
    from app.db import connection as db_connection
    from app.db import memories as memory_db

    first_token = signup_and_login(client, "fan-memory-a", "fan-password")
    second_token = signup_and_login(client, "fan-memory-b", "fan-password")
    connection = db_connection.connect_db()
    try:
        first_user = connection.execute("SELECT user_id FROM users WHERE username = ?", ("fan-memory-a",)).fetchone()
        memory_db.create_memory(connection, first_user["user_id"], 1, "비공개 면접 메모", "2027-01-01T10:00:00")
    finally:
        connection.close()

    first_memories = client.get("/fan/idols/1/memories", headers={"Authorization": f"Bearer {first_token}"}).json()[
        "memories"
    ]
    second_memories = client.get("/fan/idols/1/memories", headers={"Authorization": f"Bearer {second_token}"}).json()[
        "memories"
    ]
    assert [memory["content"] for memory in first_memories] == ["비공개 면접 메모"]
    assert second_memories == []
