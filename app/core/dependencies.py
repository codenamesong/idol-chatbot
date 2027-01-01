import hmac
import sqlite3
from collections.abc import Iterator

from fastapi import Depends, Header, HTTPException

from app.core.config import get_settings
from app.core.security import current_utc_timestamp, hash_access_token
from app.db import sessions as session_db
from app.db import users as user_db
from app.db.connection import connect_db


def get_db() -> Iterator[sqlite3.Connection]:
    connection = connect_db()
    try:
        yield connection
    finally:
        connection.close()


def get_current_user(
    authorization: str | None = Header(default=None),
    connection: sqlite3.Connection = Depends(get_db),
) -> dict:
    if authorization is None or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="로그인이 필요합니다",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = authorization.removeprefix("Bearer ").strip()
    session = session_db.get_active_session(connection, hash_access_token(token), current_utc_timestamp())
    if session is None:
        raise HTTPException(
            status_code=401,
            detail="토큰이 없거나 틀리거나 만료되었습니다",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = user_db.get_user_by_id(connection, session["user_id"])
    if user is None:
        raise HTTPException(status_code=401, detail="로그인이 필요합니다")
    return dict(user)


def require_manager(user: dict = Depends(get_current_user)) -> dict:
    if user["role"] != "manager":
        raise HTTPException(status_code=403, detail="매니저 권한이 필요합니다")
    return user


def require_fan(user: dict = Depends(get_current_user)) -> dict:
    if user["role"] != "fan":
        raise HTTPException(status_code=403, detail="팬 권한이 필요합니다")
    return user


def require_service_api_key(x_api_key: str | None = Header(default=None)) -> None:
    expected = get_settings().service_api_key
    if x_api_key is None or not hmac.compare_digest(x_api_key, expected):
        raise HTTPException(status_code=401, detail="서비스 API 키가 필요합니다")
