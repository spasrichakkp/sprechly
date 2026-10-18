"""Database schema at startup: create tables and missing columns (SQLite) or run Alembic."""

import asyncio
import os

from alembic.config import Config
from loguru import logger
from sqlalchemy import inspect
from sqlalchemy.schema import CreateColumn

from alembic import command
from app.core.config import settings


def add_missing_sqlite_columns(sync_conn) -> None:  # noqa: ANN001
    """Add nullable columns that models gained after the local database was created.

    Local SQLite uses create_all, which only creates missing tables. Only nullable
    columns without constraints are added (ALTER TABLE ADD COLUMN); anything else is
    logged and left for an Alembic migration.
    """
    from app.core.database import Base

    inspector = inspect(sync_conn)
    for table in Base.metadata.sorted_tables:
        if not inspector.has_table(table.name):
            continue
        existing = {column["name"] for column in inspector.get_columns(table.name)}
        for column in table.columns:
            if column.name in existing:
                continue
            if not column.nullable or column.primary_key or column.unique:
                logger.warning(f"Column {table.name}.{column.name} needs a migration; not added")
                continue
            ddl = CreateColumn(column).compile(dialect=sync_conn.dialect)
            sync_conn.exec_driver_sql(f'ALTER TABLE "{table.name}" ADD COLUMN {ddl}')
            logger.info(f"Added column {table.name}.{column.name}")


def run_migrations() -> None:
    """Bring the schema up to date (blocking; run it in a thread)."""
    if "sqlite" in settings.DATABASE_URL:
        from app.core.database import Base, engine

        async def _init() -> None:
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
                await conn.run_sync(add_missing_sqlite_columns)

        asyncio.run(_init())
        return

    alembic_path = os.getenv("ALEMBIC_CONFIG", "/app/alembic.ini")
    if not os.path.exists(alembic_path):
        alembic_path = os.path.join(os.path.dirname(__file__), "..", "..", "alembic.ini")
    if os.path.exists(alembic_path):
        command.upgrade(Config(alembic_path), "head")
