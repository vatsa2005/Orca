import asyncio
import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")


def _connect_sync():
    """Create a synchronous PostgreSQL connection from environment settings."""
    database_url = os.getenv("DATABASE_URL")
    if database_url:
        return psycopg2.connect(database_url)

    db_name = os.getenv("DB_NAME")
    db_user = os.getenv("DB_USER")
    db_password = os.getenv("DB_PASSWORD")
    db_host = os.getenv("DB_HOST")
    db_port = os.getenv("DB_PORT")
    db_sslmode = os.getenv("DB_SSLMODE", "require")

    missing = [
        name
        for name, val in (
            ("DB_NAME", db_name),
            ("DB_USER", db_user),
            ("DB_PASSWORD", db_password),
            ("DB_HOST", db_host),
        )
        if not val
    ]
    if missing:
        raise ValueError(
            "Database configuration missing: set DATABASE_URL or "
            + ", ".join(missing)
        )

    connect_kwargs = {
        "dbname": db_name,
        "user": db_user,
        "password": db_password,
        "host": db_host,
        "sslmode": db_sslmode,
    }
    if db_port:
        connect_kwargs["port"] = db_port

    return psycopg2.connect(**connect_kwargs)


async def connect_to_db():
    """Asynchronously open a PostgreSQL connection on a worker thread."""
    return await asyncio.to_thread(_connect_sync)
