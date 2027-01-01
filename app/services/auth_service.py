import sqlite3

from app.core.config import get_settings
from app.core.security import create_access_token, hash_access_token, hash_password, verify_password
from app.db import sessions as session_db
from app.db import users as user_db
from app.db.connection import connect_db

MANAGER_USERNAME = "manager"
MANAGER_NICKNAME = "매니저"


class DuplicateUsernameError(Exception):
    pass


def create_fan(connection: sqlite3.Connection, username: str, password: str, nickname: str) -> dict:
    password_salt, password_hash = hash_password(password)
    try:
        user_id = user_db.create_user(
            connection,
            username,
            password_salt,
            password_hash,
            nickname,
            "fan",
        )
    except sqlite3.IntegrityError as error:
        raise DuplicateUsernameError from error

    return {"user_id": user_id, "nickname": nickname, "role": "fan"}


def login(connection: sqlite3.Connection, username: str, password: str) -> dict | None:
    user = user_db.get_user_by_username(connection, username)
    if user is None or not verify_password(password, user["password_salt"], user["password_hash"]):
        return None

    token, expires_at = create_access_token()
    session_db.create_session(
        connection,
        hash_access_token(token),
        user["user_id"],
        expires_at,
    )
    return {"access_token": token, "token_type": "bearer"}


def ensure_manager_account() -> None:
    password_salt, password_hash = hash_password(get_settings().manager_password)
    connection = connect_db()
    try:
        manager = user_db.get_user_by_username(connection, MANAGER_USERNAME)
        if manager is None:
            user_db.create_user(
                connection,
                MANAGER_USERNAME,
                password_salt,
                password_hash,
                MANAGER_NICKNAME,
                "manager",
            )
        else:
            user_db.update_password(connection, MANAGER_USERNAME, password_salt, password_hash)
    finally:
        connection.close()
