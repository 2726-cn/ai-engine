import sqlite3
from datetime import datetime
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = str(ROOT_DIR / "data" / "app.db")


def _ensure_column(cursor, table, column, col_type):
    cursor.execute(f"PRAGMA table_info({table})")
    existing = {row[1] for row in cursor.fetchall()}
    if column not in existing:
        cursor.execute(
            f"ALTER TABLE {table} ADD COLUMN {column} {col_type}"
        )


def _migrate_contents_columns(cursor):
    for col, typ in (
        ("title_analysis", "TEXT"),
        ("operation_advice", "TEXT"),
        ("optimized_content", "TEXT"),
    ):
        _ensure_column(cursor, "contents", col, typ)


def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT,
        created_at TEXT
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS contents (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        topic TEXT,
        platform TEXT,
        audience TEXT,
        style TEXT,
        result TEXT,
        score TEXT,
        created_at TEXT
    )
    """)

    _migrate_contents_columns(cursor)

    conn.commit()
    conn.close()


def save_content(user_id, topic, platform, audience, style, result):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
    INSERT INTO contents (
        user_id, topic, platform, audience, style, result, score,
        title_analysis, operation_advice, optimized_content, created_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        user_id,
        topic,
        platform,
        audience,
        style,
        result,
        "",
        "",
        "",
        "",
        str(datetime.now())
    ))

    content_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return content_id


def update_score(content_id, score):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
    UPDATE contents
    SET score = ?
    WHERE id = ?
    """, (score, content_id))

    conn.commit()
    conn.close()


def update_content_results(
    content_id,
    user_id,
    title_analysis=None,
    operation_advice=None,
    optimized_content=None,
):
    fields = []
    values = []

    if title_analysis is not None:
        fields.append("title_analysis = ?")
        values.append(title_analysis)
    if operation_advice is not None:
        fields.append("operation_advice = ?")
        values.append(operation_advice)
    if optimized_content is not None:
        fields.append("optimized_content = ?")
        values.append(optimized_content)

    if not fields:
        return

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    values.extend([content_id, user_id])
    cursor.execute(
        f"""
        UPDATE contents
        SET {", ".join(fields)}
        WHERE id = ? AND user_id = ?
        """,
        tuple(values),
    )

    conn.commit()
    conn.close()


def get_content_by_id(user_id, content_id):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute("""
    SELECT id, topic, platform, audience, style, result, score,
           title_analysis, operation_advice, optimized_content, created_at
    FROM contents
    WHERE id = ? AND user_id = ?
    """, (content_id, user_id))

    row = cursor.fetchone()
    conn.close()

    if row is None:
        return None
    return dict(row)


def get_history(user_id, limit=20):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
    SELECT id, topic, platform, result, created_at
    FROM contents
    WHERE user_id = ?
    ORDER BY id DESC
    LIMIT ?
    """, (user_id, limit))

    rows = cursor.fetchall()
    conn.close()

    return rows


def create_user(username, password):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    try:
        cursor.execute("""
        INSERT INTO users (
            username,
            password,
            created_at
        ) VALUES (?, ?, ?)
        """, (
            username,
            password,
            str(datetime.now())
        ))

        conn.commit()
        return True

    except Exception:
        return False

    finally:
        conn.close()


def login_user(username, password):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
    SELECT * FROM users
    WHERE username = ?
    AND password = ?
    """, (username, password))

    user = cursor.fetchone()

    conn.close()

    return user


def delete_content(content_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
    DELETE FROM contents
    WHERE id = ?
    """, (content_id,))

    conn.commit()
    conn.close()


def search_contents(user_id, keyword="", platform="全部"):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    sql = """
    SELECT id, topic, platform, result, created_at
    FROM contents
    WHERE user_id = ?
    """

    params = [user_id]

    if keyword:
        sql += """
        AND (
            topic LIKE ?
            OR result LIKE ?
        )
        """
        params.append(f"%{keyword}%")
        params.append(f"%{keyword}%")

    if platform != "全部":
        sql += " AND platform = ? "
        params.append(platform)

    sql += " ORDER BY id DESC "

    cursor.execute(sql, tuple(params))

    rows = cursor.fetchall()

    conn.close()

    return rows
