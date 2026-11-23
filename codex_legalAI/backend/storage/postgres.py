"""PostgreSQL persistence for uploaded source documents."""

import os
from urllib.parse import unquote, urlparse

import pg8000


def save_pdf_to_postgres(filename: str, pdf_bytes: bytes) -> bool:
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
                    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            cursor.execute(
                "INSERT INTO uploaded_documents (filename, file_data) VALUES (%s, %s)",
                (filename, pdf_bytes),
            )
            conn.commit()
            cursor.close()
        return True
    except Exception as exc:
        raise RuntimeError(f"PostgreSQL file save failed: {exc}") from exc
