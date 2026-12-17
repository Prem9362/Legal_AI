"""PostgreSQL persistence for uploaded source documents."""

import os
import json
from urllib.parse import unquote, urlparse

import pg8000


def save_pdf_to_postgres(filename: str, pdf_bytes: bytes, user_id: str = "local", document_id: str | None = None) -> bool:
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
                    document_id TEXT,
                    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            cursor.execute("ALTER TABLE uploaded_documents ADD COLUMN IF NOT EXISTS user_id TEXT")
            cursor.execute("ALTER TABLE uploaded_documents ADD COLUMN IF NOT EXISTS document_id TEXT")
            cursor.execute("UPDATE uploaded_documents SET user_id = 'local' WHERE user_id IS NULL")
            cursor.execute(
                "INSERT INTO uploaded_documents (filename, file_data, user_id, document_id) VALUES (%s, %s, %s, %s)",
                (filename, pdf_bytes, user_id, document_id),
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

def get_uploaded_pdf_by_id(record_id: int, user_id: str = "local"):
    """Return a saved PDF by its row ID, restricted to its owner."""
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
            "SELECT file_data, filename FROM uploaded_documents WHERE id = %s AND user_id = %s",
            (record_id, user_id),
        )
        row = cursor.fetchone()
        cursor.close()
    return (row[0], row[1]) if row else None

def list_uploaded_documents(user_id: str = "local"):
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
                user_id TEXT,
                document_id TEXT
            )
            """
        )
        cursor.execute("ALTER TABLE uploaded_documents ADD COLUMN IF NOT EXISTS user_id TEXT")
        cursor.execute("ALTER TABLE uploaded_documents ADD COLUMN IF NOT EXISTS document_id TEXT")
        cursor.execute("UPDATE uploaded_documents SET user_id = 'local' WHERE user_id IS NULL")
        conn.commit()
        cursor.execute("SELECT COUNT(*) FROM uploaded_documents WHERE user_id = %s", (user_id,))
        count = cursor.fetchone()[0]
        cursor.execute(
            "SELECT id, document_id, filename, uploaded_at FROM uploaded_documents WHERE user_id = %s ORDER BY id DESC",
            (user_id,),
        )
        rows = cursor.fetchall()
        cursor.close()

    documents = [
        {
            "id": row[0],
            "document_id": row[1],
            "filename": row[2],
            "uploaded_at": row[3].isoformat() if row[3] else None,
        }
        for row in rows
    ]
    return {"count": count, "documents": documents}


def delete_uploaded_document(record_id: int, user_id: str = "local"):
    """Delete one user's saved PDF and report its linked index metadata."""
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("PostgreSQL is not configured.")

    url = urlparse(database_url)
    with pg8000.connect(
        user=unquote(url.username),
        password=unquote(url.password),
        host=url.hostname,
        port=url.port or 5432,
        database=url.path.lstrip("/"),
    ) as conn:
        cursor = conn.cursor()
        cursor.execute("ALTER TABLE uploaded_documents ADD COLUMN IF NOT EXISTS document_id TEXT")
        cursor.execute(
            "SELECT filename, document_id FROM uploaded_documents WHERE id = %s AND user_id = %s",
            (record_id, user_id),
        )
        row = cursor.fetchone()
        if not row:
            cursor.close()
            return None

        filename, document_id = row
        cursor.execute(
            "DELETE FROM uploaded_documents WHERE id = %s AND user_id = %s",
            (record_id, user_id),
        )
        cursor.execute(
            "SELECT COUNT(*) FROM uploaded_documents WHERE filename = %s AND user_id = %s",
            (filename, user_id),
        )
        last_same_filename = cursor.fetchone()[0] == 0
        conn.commit()
        cursor.close()

    return {
        "filename": filename,
        "document_id": document_id,
        "last_same_filename": last_same_filename,
    }


def get_comparison_sections_cache(user_id: str, content_hash: str):
    """Read previously extracted comparison clauses for a user's PDF."""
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
            CREATE TABLE IF NOT EXISTS comparison_extractions (
                user_id TEXT NOT NULL,
                content_hash TEXT NOT NULL,
                sections_json TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (user_id, content_hash)
            )
            """
        )
        conn.commit()
        cursor.execute(
            "SELECT sections_json FROM comparison_extractions WHERE user_id = %s AND content_hash = %s",
            (user_id, content_hash),
        )
        row = cursor.fetchone()
        cursor.close()

    return json.loads(row[0]) if row else None


def save_comparison_sections_cache(user_id: str, content_hash: str, sections: list[dict]):
    """Persist extracted clauses so future comparisons can skip PDF OCR and parsing."""
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        return False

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
            CREATE TABLE IF NOT EXISTS comparison_extractions (
                user_id TEXT NOT NULL,
                content_hash TEXT NOT NULL,
                sections_json TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (user_id, content_hash)
            )
            """
        )
        cursor.execute(
            """
            INSERT INTO comparison_extractions (user_id, content_hash, sections_json)
            VALUES (%s, %s, %s)
            ON CONFLICT (user_id, content_hash)
            DO UPDATE SET sections_json = EXCLUDED.sections_json,
                          created_at = CURRENT_TIMESTAMP
            """,
            (user_id, content_hash, json.dumps(sections, ensure_ascii=False)),
        )
        conn.commit()
        cursor.close()
    return True

def _ensure_auth_users_table(cursor):
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS auth_users (
            id TEXT PRIMARY KEY,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )


def create_auth_user(user_id: str, email: str, password_hash: str) -> bool:
    """Create an account; return False if the email is already registered."""
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is required to create an account.")

    url = urlparse(database_url)
    with pg8000.connect(
        user=unquote(url.username),
        password=unquote(url.password),
        host=url.hostname,
        port=url.port or 5432,
        database=url.path.lstrip("/"),
    ) as conn:
        cursor = conn.cursor()
        _ensure_auth_users_table(cursor)
        cursor.execute(
            """
            INSERT INTO auth_users (id, email, password_hash)
            VALUES (%s, %s, %s)
            ON CONFLICT (email) DO NOTHING
            RETURNING id
            """,
            (user_id, email, password_hash),
        )
        created = cursor.fetchone() is not None
        conn.commit()
        cursor.close()
    return created


def get_auth_user_by_email(email: str):
    """Return a user record for a normalized email, or None when absent."""
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is required to look up an account.")

    url = urlparse(database_url)
    with pg8000.connect(
        user=unquote(url.username),
        password=unquote(url.password),
        host=url.hostname,
        port=url.port or 5432,
        database=url.path.lstrip("/"),
    ) as conn:
        cursor = conn.cursor()
        _ensure_auth_users_table(cursor)
        cursor.execute(
            "SELECT id, email, password_hash FROM auth_users WHERE email = %s",
            (email,),
        )
        row = cursor.fetchone()
        cursor.close()

    if not row:
        return None
    return {"id": row[0], "email": row[1], "password_hash": row[2]}


def get_auth_user_by_id(user_id: str):
    """Return a user's public account details for the signed-in session."""
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is required to look up an account.")

    url = urlparse(database_url)
    with pg8000.connect(
        user=unquote(url.username),
        password=unquote(url.password),
        host=url.hostname,
        port=url.port or 5432,
        database=url.path.lstrip("/"),
    ) as conn:
        cursor = conn.cursor()
        _ensure_auth_users_table(cursor)
        cursor.execute("SELECT id, email FROM auth_users WHERE id = %s", (user_id,))
        row = cursor.fetchone()
        cursor.close()

    return {"id": row[0], "email": row[1]} if row else None
