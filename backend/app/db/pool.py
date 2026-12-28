"""PostgreSQL connection pool."""

import logging
from typing import Any

from psycopg import Connection, Error
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool, PoolTimeout

logger = logging.getLogger(__name__)

DbPool = ConnectionPool[Connection[dict[str, Any]]]


def create_pool(database_url: str) -> DbPool:
    """Create a closed pool. The caller opens and closes it."""
    return ConnectionPool(
        database_url,
        # These settings are required by LangGraph's PostgresSaver.
        kwargs={
            "autocommit": True,
            "prepare_threshold": 0,
            "row_factory": dict_row,
        },
        open=False,
    )


def database_is_healthy(pool: DbPool) -> bool:
    try:
        with pool.connection(timeout=2) as conn:
            conn.execute("SELECT 1")
        return True
    except (Error, PoolTimeout):
        logger.exception("Database health check failed")
        return False
