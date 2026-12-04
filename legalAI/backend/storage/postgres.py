"""PostgreSQL persistence for uploaded source documents."""

import os
import json
from urllib.parse import unquote, urlparse

import pg8000


def save_pdf_to_postgres(filename: str, pdf_bytes: bytes, user_id: str = "local") -> bool:
    """Save the original PDF; return False when PostgreSQL is not configured."""
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        return False

    try:
        url = urlparse(database_url)
        with pg8000.connect(
            user=unquote(url.username),
            password=unquote(url.password),
            host=url.hostname,
            port=url.port or 5432,
            database=url.path.lstrip("/"),
        ) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS uploaded_documents (
                    id SERIAL PRIMARY KEY,
                    filename TEXT NOT NULL,
                    file_data BYTEA NOT NULL,
                    user_id TEXT,
                    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            cursor.execute("ALTER TABLE uploaded_documents ADD COLUMN IF NOT EXISTS user_id TEXT")
            cursor.execute("UPDATE uploaded_documents SET user_id = 'local' WHERE user_id IS NULL")
            cursor.execute(
                "INSERT INTO uploaded_documents (filename, file_data, user_id) VALUES (%s, %s, %s)",
                (filename, pdf_bytes, user_id),
            )
            conn.commit()
            cursor.close()
        return True
    except Exception as exc:
        raise RuntimeError(f"PostgreSQL file save failed: {exc}") from exc


def save_contract_flags(filename: str, perspective: str, results: dict, user_id: str = "local") -> bool:
    """Save a completed issue review when PostgreSQL is configured."""
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        return False

    try:
        url = urlparse(database_url)
        with pg8000.connect(
            user=unquote(url.username),
            password=unquote(url.password),
            host=url.hostname,
            port=url.port or 5432,
            database=url.path.lstrip("/"),
        ) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS contract_flags (
                    id SERIAL PRIMARY KEY,
                    filename TEXT NOT NULL,
                    user_id TEXT,
                    perspective TEXT NOT NULL,
                    results_json TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            cursor.execute("ALTER TABLE contract_flags ADD COLUMN IF NOT EXISTS user_id TEXT")
            cursor.execute("UPDATE contract_flags SET user_id = 'local' WHERE user_id IS NULL")
            cursor.execute(
                "INSERT INTO contract_flags (filename, perspective, results_json, user_id) VALUES (%s, %s, %s, %s)",
                (filename, perspective, json.dumps(results, ensure_ascii=False), user_id),
            )
            conn.commit()
            cursor.close()
        return True
    except Exception as exc:
        raise RuntimeError(f"PostgreSQL issue flag save failed: {exc}") from exc


def get_uploaded_pdf(filename: str, user_id: str = "local"):
    """Return the latest stored PDF bytes for a filename, or None."""
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        return None

    url = urlparse(database_url)
    with pg8000.connect(
        user=unquote(url.username),
        password=unquote(url.password),
        host=url.hostname,
        port=url.port or 5432,
        database=url.path.lstrip("/"),
    ) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT file_data FROM uploaded_documents WHERE filename = %s AND user_id = %s ORDER BY id DESC LIMIT 1",
            (filename, user_id),
        )
        row = cursor.fetchone()
        cursor.close()
    return row[0] if row else None
def list_uploaded_documents(limit: int = 100, user_id: str = "local"):
    """Return saved document names and upload dates, or None when PostgreSQL is unset."""
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        return None

    url = urlparse(database_url)
    with pg8000.connect(
        user=unquote(url.username),
        password=unquote(url.password),
        host=url.hostname,
        port=url.port or 5432,
        database=url.path.lstrip("/"),
    ) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS uploaded_documents (
                id SERIAL PRIMARY KEY,
                filename TEXT NOT NULL,
                file_data BYTEA NOT NULL,
                uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                user_id TEXT
            )
            """
        )
        cursor.execute("ALTER TABLE uploaded_documents ADD COLUMN IF NOT EXISTS user_id TEXT")
        cursor.execute("UPDATE uploaded_documents SET user_id = 'local' WHERE user_id IS NULL")
        conn.commit()
        cursor.execute("SELECT COUNT(*) FROM uploaded_documents WHERE user_id = %s", (user_id,))
        count = cursor.fetchone()[0]
        cursor.execute(
            "SELECT filename, uploaded_at FROM uploaded_documents WHERE user_id = %s ORDER BY id DESC LIMIT %s",
            (user_id, limit),
        )
        rows = cursor.fetchall()
        cursor.close()

    documents = [
        {"filename": row[0], "uploaded_at": row[1].isoformat() if row[1] else None}
        for row in rows
    ]
    return {"count": count, "documents": documents}
