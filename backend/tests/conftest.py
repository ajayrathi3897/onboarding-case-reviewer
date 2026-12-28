import os
from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from dotenv import load_dotenv
from psycopg import sql
from psycopg.conninfo import make_conninfo

from app.agents import base
from app.db.pool import DbPool, create_pool
from app.db.repository import Repository

load_dotenv(Path(__file__).resolve().parents[2] / ".env")


@pytest.fixture
def sleeps(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Record the retry delays instead of waiting for them."""
    recorded: list[float] = []
    monkeypatch.setattr(base.time, "sleep", recorded.append)
    return recorded


@pytest.fixture
def db_url() -> Iterator[str]:
    """A URL for a temporary schema, so tests never touch real app data."""
    url = os.environ["DATABASE_URL"]
    schema = f"test_{uuid4().hex}"
    with psycopg.connect(url, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        try:
            yield make_conninfo(url, options=f"-c search_path={schema}")
        finally:
            admin.execute(
                sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema))
            )


@pytest.fixture
def db_pool(db_url: str) -> Iterator[DbPool]:
    pool = create_pool(db_url)
    try:
        pool.open(wait=True, timeout=10)
        yield pool
    finally:
        pool.close()


@pytest.fixture
def repository(db_pool: DbPool) -> Repository:
    repo = Repository(db_pool)
    repo.apply_schema()
    return repo
