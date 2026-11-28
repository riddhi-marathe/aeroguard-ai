from contextlib import contextmanager
import sqlite3


@contextmanager
def _connection(path):
    connection = sqlite3.connect(path)
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_db(path):
    with _connection(path) as connection:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS chat_logs ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, question TEXT NOT NULL, "
            "answer TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
        )
        connection.execute(
            "CREATE TABLE IF NOT EXISTS community_posts ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, city TEXT NOT NULL COLLATE NOCASE, "
            "kind TEXT NOT NULL CHECK (kind IN ('alert', 'pledge')), author TEXT NOT NULL, "
            "message TEXT NOT NULL, pledge_count INTEGER NOT NULL DEFAULT 0, "
            "created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
        )
        connection.execute("CREATE INDEX IF NOT EXISTS idx_community_city_created ON community_posts(city, created_at DESC)")


def log_chat(path, question, answer):
    with _connection(path) as connection:
        connection.execute("INSERT INTO chat_logs (question, answer) VALUES (?, ?)", (question, answer))


def list_community_posts(path, city):
    with _connection(path) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            "SELECT id, city, kind, author, message, pledge_count, created_at "
            "FROM community_posts WHERE city = ? COLLATE NOCASE "
            "ORDER BY created_at DESC, id DESC LIMIT 50",
            (city,),
        ).fetchall()
    return [dict(row) for row in rows]


def create_community_post(path, city, kind, author, message):
    with _connection(path) as connection:
        cursor = connection.execute(
            "INSERT INTO community_posts (city, kind, author, message) VALUES (?, ?, ?, ?)",
            (city, kind, author, message),
        )
        post_id = cursor.lastrowid
    return next(post for post in list_community_posts(path, city) if post["id"] == post_id)


def add_community_pledge(path, post_id):
    with _connection(path) as connection:
        cursor = connection.execute(
            "UPDATE community_posts SET pledge_count = pledge_count + 1 WHERE id = ? AND kind = 'pledge'",
            (post_id,),
        )
    return cursor.rowcount == 1