import sqlite3


def get_user_by_username(connection: sqlite3.Connection, username: str) -> sqlite3.Row | None:
    return connection.execute(
        """
        SELECT user_id, username, password_salt, password_hash, nickname, role
        FROM users
        WHERE username = ?
        """,
        (username,),
    ).fetchone()


def get_user_by_id(connection: sqlite3.Connection, user_id: int) -> sqlite3.Row | None:
    return connection.execute(
        """
        SELECT user_id, username, nickname, role
        FROM users
        WHERE user_id = ?
        """,
        (user_id,),
    ).fetchone()


def create_user(
    connection: sqlite3.Connection,
    username: str,
    password_salt: str,
    password_hash: str,
    nickname: str,
    role: str,
) -> int:
    cursor = connection.execute(
        """
        INSERT INTO users (username, password_salt, password_hash, nickname, role)
        VALUES (?, ?, ?, ?, ?)
        """,
        (username, password_salt, password_hash, nickname, role),
    )
    connection.commit()
    if cursor.lastrowid is None:
        raise RuntimeError("사용자 ID를 가져오지 못했습니다")
    return cursor.lastrowid


def update_password(connection: sqlite3.Connection, username: str, password_salt: str, password_hash: str) -> None:
    connection.execute(
        "UPDATE users SET password_salt = ?, password_hash = ? WHERE username = ?",
        (password_salt, password_hash, username),
    )
    connection.commit()
