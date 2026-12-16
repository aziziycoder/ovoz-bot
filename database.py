from contextlib import contextmanager
from datetime import datetime
from typing import Any, Optional

import psycopg2
from psycopg2 import pool
from psycopg2.extras import RealDictCursor

import config
from seed_data import DEFAULT_CHANNELS, DEFAULT_ORGANIZATIONS

_pool: Optional[pool.ThreadedConnectionPool] = None


def init_pool() -> None:
    global _pool
    if _pool is None:
        _pool = pool.ThreadedConnectionPool(
            minconn=1,
            maxconn=20,
            host=config.DB_HOST,
            port=config.DB_PORT,
            dbname=config.DB_NAME,
            user=config.DB_USER,
            password=config.DB_PASSWORD,
        )


def close_pool() -> None:
    global _pool
    if _pool is not None:
        _pool.closeall()
        _pool = None


@contextmanager
def get_conn():
    if _pool is None:
        init_pool()
    conn = _pool.getconn()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        _pool.putconn(conn)


def init_db() -> None:
    init_pool()
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id BIGINT PRIMARY KEY,
                    username TEXT,
                    full_name TEXT NOT NULL DEFAULT '',
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );

                CREATE TABLE IF NOT EXISTS organizations (
                    id SERIAL PRIMARY KEY,
                    number INTEGER NOT NULL UNIQUE,
                    name TEXT NOT NULL,
                    mfy TEXT NOT NULL DEFAULT '',
                    address TEXT NOT NULL DEFAULT '',
                    director TEXT NOT NULL DEFAULT '',
                    is_active BOOLEAN NOT NULL DEFAULT TRUE,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );

                CREATE TABLE IF NOT EXISTS votes (
                    id SERIAL PRIMARY KEY,
                    user_id BIGINT NOT NULL UNIQUE REFERENCES users(user_id) ON DELETE CASCADE,
                    org_id INTEGER NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );

                CREATE INDEX IF NOT EXISTS idx_votes_org_id ON votes(org_id);

                CREATE TABLE IF NOT EXISTS channels (
                    id SERIAL PRIMARY KEY,
                    username TEXT NOT NULL UNIQUE,
                    title TEXT NOT NULL,
                    url TEXT NOT NULL,
                    is_active BOOLEAN NOT NULL DEFAULT TRUE,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );

                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS channel_posts (
                    id SERIAL PRIMARY KEY,
                    chat_id TEXT NOT NULL,
                    message_id BIGINT NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    UNIQUE (chat_id, message_id)
                );
                """
            )

            # Seed default organizations if table is empty
            cur.execute("SELECT COUNT(*) FROM organizations;")
            if cur.fetchone()[0] == 0:
                cur.executemany(
                    """
                    INSERT INTO organizations (number, name, mfy, address, director)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (number) DO NOTHING;
                    """,
                    DEFAULT_ORGANIZATIONS,
                )

            # Seed default channels if table is empty
            cur.execute("SELECT COUNT(*) FROM channels;")
            if cur.fetchone()[0] == 0:
                for ch in DEFAULT_CHANNELS:
                    cur.execute(
                        """
                        INSERT INTO channels (username, title, url)
                        VALUES (%s, %s, %s)
                        ON CONFLICT (username) DO NOTHING;
                        """,
                        (ch["username"], ch["title"], ch["url"]),
                    )

            # Seed default settings
            default_settings = {
                "voting_open": "true",
                "show_results_to_users": "true",
                "deadline": config.VOTING_DEADLINE_DEFAULT,
            }
            for key, value in default_settings.items():
                cur.execute(
                    """
                    INSERT INTO settings (key, value)
                    VALUES (%s, %s)
                    ON CONFLICT (key) DO NOTHING;
                    """,
                    (key, value),
                )


# ---------------- USERS ---------------- #

def upsert_user(user_id: int, username: Optional[str], full_name: str) -> None:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO users (user_id, username, full_name)
                VALUES (%s, %s, %s)
                ON CONFLICT (user_id) DO UPDATE
                SET username = EXCLUDED.username,
                    full_name = EXCLUDED.full_name,
                    updated_at = NOW();
                """,
                (user_id, username, full_name),
            )


def get_users_count() -> int:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM users;")
            return int(cur.fetchone()[0])


def get_all_user_ids() -> list[int]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT user_id FROM users ORDER BY created_at ASC;")
            return [int(row[0]) for row in cur.fetchall()]


# ---------------- ORGANIZATIONS ---------------- #

def get_active_organizations() -> list[dict[str, Any]]:
    with get_conn() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT id, number, name, mfy, address, director, is_active
                FROM organizations
                WHERE is_active = TRUE
                ORDER BY number ASC;
                """
            )
            return [dict(row) for row in cur.fetchall()]


def get_all_organizations() -> list[dict[str, Any]]:
    with get_conn() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT id, number, name, mfy, address, director, is_active
                FROM organizations
                ORDER BY number ASC;
                """
            )
            return [dict(row) for row in cur.fetchall()]


def get_organization_by_id(org_id: int) -> Optional[dict[str, Any]]:
    with get_conn() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT id, number, name, mfy, address, director, is_active
                FROM organizations
                WHERE id = %s;
                """,
                (org_id,),
            )
            row = cur.fetchone()
            return dict(row) if row else None


def search_organizations(query: str) -> list[dict[str, Any]]:
    q = query.strip()
    if not q:
        return []
    like = f"%{q}%"
    with get_conn() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            if q.isdigit():
                cur.execute(
                    """
                    SELECT id, number, name, mfy, address, director, is_active
                    FROM organizations
                    WHERE is_active = TRUE
                      AND (number = %s OR CAST(number AS TEXT) ILIKE %s OR name ILIKE %s OR mfy ILIKE %s)
                    ORDER BY (number = %s) DESC, number ASC
                    LIMIT 15;
                    """,
                    (int(q), like, like, like, int(q)),
                )
            else:
                cur.execute(
                    """
                    SELECT id, number, name, mfy, address, director, is_active
                    FROM organizations
                    WHERE is_active = TRUE
                      AND (name ILIKE %s OR mfy ILIKE %s OR address ILIKE %s)
                    ORDER BY number ASC
                    LIMIT 15;
                    """,
                    (like, like, like),
                )
            return [dict(row) for row in cur.fetchall()]


def add_organization(number: int, name: str, mfy: str = "", address: str = "", director: str = "") -> tuple[bool, str]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            try:
                cur.execute(
                    """
                    INSERT INTO organizations (number, name, mfy, address, director)
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING id;
                    """,
                    (number, name, mfy, address, director),
                )
                return True, "Tashkilot muvaffaqiyatli qo‘shildi."
            except psycopg2.errors.UniqueViolation:
                conn.rollback()
                return False, f"{number}-sonli tashkilot bazada allaqachon mavjud."


def toggle_organization_active(org_id: int) -> Optional[bool]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE organizations
                SET is_active = NOT is_active
                WHERE id = %s
                RETURNING is_active;
                """,
                (org_id,),
            )
            row = cur.fetchone()
            return bool(row[0]) if row else None


# ---------------- VOTES ---------------- #

def get_user_vote(user_id: int) -> Optional[dict[str, Any]]:
    with get_conn() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT v.id, v.org_id, v.created_at, o.number, o.name, o.mfy
                FROM votes v
                JOIN organizations o ON o.id = v.org_id
                WHERE v.user_id = %s;
                """,
                (user_id,),
            )
            row = cur.fetchone()
            return dict(row) if row else None


def cast_vote(user_id: int, org_id: int) -> bool:
    """Atomically inserts a vote. Returns True if recorded, False if user already voted."""
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO votes (user_id, org_id)
                VALUES (%s, %s)
                ON CONFLICT (user_id) DO NOTHING
                RETURNING id;
                """,
                (user_id, org_id),
            )
            return cur.fetchone() is not None


def get_total_votes() -> int:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM votes;")
            return int(cur.fetchone()[0])


def get_results(include_inactive: bool = False) -> list[dict[str, Any]]:
    where_clause = "" if include_inactive else "WHERE o.is_active = TRUE"
    with get_conn() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                f"""
                SELECT
                    o.id,
                    o.number,
                    o.name,
                    o.mfy,
                    o.address,
                    o.director,
                    o.is_active,
                    COUNT(v.id)::INTEGER AS vote_count
                FROM organizations o
                LEFT JOIN votes v ON v.org_id = o.id
                {where_clause}
                GROUP BY o.id
                ORDER BY vote_count DESC, o.number ASC;
                """
            )
            return [dict(row) for row in cur.fetchall()]


def get_organizations_with_votes() -> list[dict[str, Any]]:
    """Returns active organizations ordered by number ASC with current vote counts (for channel post buttons)."""
    with get_conn() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT
                    o.id,
                    o.number,
                    o.name,
                    o.mfy,
                    COUNT(v.id)::INTEGER AS vote_count
                FROM organizations o
                LEFT JOIN votes v ON v.org_id = o.id
                WHERE o.is_active = TRUE
                GROUP BY o.id
                ORDER BY o.number ASC;
                """
            )
            return [dict(row) for row in cur.fetchall()]


# ---------------- CHANNEL POSTS ---------------- #

def save_channel_post(chat_id: str | int, message_id: int) -> None:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO channel_posts (chat_id, message_id)
                VALUES (%s, %s)
                ON CONFLICT (chat_id, message_id) DO NOTHING;
                """,
                (str(chat_id), int(message_id)),
            )


def get_channel_posts() -> list[dict[str, Any]]:
    with get_conn() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT id, chat_id, message_id, created_at
                FROM channel_posts
                ORDER BY created_at DESC;
                """
            )
            return [dict(row) for row in cur.fetchall()]


def delete_channel_post(post_id: int) -> None:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM channel_posts WHERE id = %s;", (post_id,))


# ---------------- CHANNELS ---------------- #

def get_active_channels() -> list[dict[str, Any]]:
    with get_conn() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT id, username, title, url
                FROM channels
                WHERE is_active = TRUE
                ORDER BY id ASC;
                """
            )
            return [dict(row) for row in cur.fetchall()]


def add_channel(username: str, title: str, url: str) -> tuple[bool, str]:
    clean_username = username.strip()
    if not clean_username.startswith("@") and not clean_username.lstrip("-").isdigit():
        clean_username = f"@{clean_username}"
    with get_conn() as conn:
        with conn.cursor() as cur:
            try:
                cur.execute(
                    """
                    INSERT INTO channels (username, title, url, is_active)
                    VALUES (%s, %s, %s, TRUE)
                    ON CONFLICT (username) DO UPDATE
                    SET title = EXCLUDED.title,
                        url = EXCLUDED.url,
                        is_active = TRUE;
                    """,
                    (clean_username, title.strip(), url.strip()),
                )
                return True, f"Kanal qo‘shildi: {clean_username}"
            except Exception as e:
                conn.rollback()
                return False, f"Xatolik: {e}"


def remove_channel(channel_id: int) -> bool:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM channels WHERE id = %s RETURNING id;", (channel_id,))
            return cur.fetchone() is not None


# ---------------- SETTINGS ---------------- #

def get_setting(key: str, default: str = "") -> str:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT value FROM settings WHERE key = %s;", (key,))
            row = cur.fetchone()
            return str(row[0]) if row else default


def set_setting(key: str, value: str) -> None:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO settings (key, value)
                VALUES (%s, %s)
                ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value;
                """,
                (key, value),
            )


def is_voting_allowed() -> tuple[bool, str]:
    """Checks both manual voting_open toggle and deadline in Asia/Tashkent."""
    if get_setting("voting_open", "true").lower() != "true":
        return False, "⏸ Ovoz berish hozircha vaqtincha to‘xtatilgan."

    deadline_str = get_setting("deadline", config.VOTING_DEADLINE_DEFAULT)
    try:
        deadline_dt = datetime.strptime(deadline_str, "%Y-%m-%d %H:%M:%S").replace(
            tzinfo=config.TASHKENT_TZ
        )
        now_dt = datetime.now(config.TASHKENT_TZ)
        if now_dt > deadline_dt:
            return (
                False,
                "⏰ Ovoz berish muddati yakunlandi!\n"
                "📢 Natijalar 25-dekabr kuni rasman eʼlon qilinadi.",
            )
    except ValueError:
        pass

    return True, ""
