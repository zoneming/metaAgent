from __future__ import annotations

import asyncio
import sqlite3
from pathlib import Path


def _load_schema_sql() -> str:
    schema_path = Path(__file__).with_name("init.sql")
    return schema_path.read_text(encoding="utf-8")


def create_sqlite_connection(db_path: str) -> sqlite3.Connection:
    connection = sqlite3.connect(db_path, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL;")
    connection.execute("PRAGMA busy_timeout=5000;")
    connection.execute("PRAGMA foreign_keys=ON;")
    connection.executescript(_load_schema_sql())
    return connection


async def create_sqlite_connection_async(db_path: str) -> sqlite3.Connection:
    return await asyncio.to_thread(create_sqlite_connection, db_path)

