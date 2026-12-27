from collections.abc import Iterator
from pathlib import Path
from typing import Annotated

from alembic import command
from alembic.config import Config
from fastapi import Depends
from sqlalchemy import Engine, create_engine, inspect, text
from sqlalchemy.orm import Session

from .config import get_settings

# The schema of databases created before migrations were introduced.
BASELINE_REVISION = "0001"
# Any fixed number that nothing else in the same database uses.
MIGRATION_LOCK = 7_286_409_153


def migrate(engine: Engine) -> None:
    """Bring the database schema up to date."""
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).parent / "migrations"))
    with engine.begin() as connection:
        if connection.dialect.name == "postgresql":
            # Instances that start at the same time wait here for each other.
            connection.execute(text(f"SELECT pg_advisory_xact_lock({MIGRATION_LOCK})"))
        config.attributes["connection"] = connection
        tables = inspect(connection).get_table_names()
        if "users" in tables and "alembic_version" not in tables:
            command.stamp(config, BASELINE_REVISION)
        command.upgrade(config, "head")


def get_engine() -> Iterator[Engine]:
    """Lifespan dependency: create the engine and migrate at startup, dispose at shutdown."""
    url = get_settings().database_url
    engine = create_engine(
        url,
        connect_args={"check_same_thread": False} if url.startswith("sqlite") else {},
        pool_pre_ping=True,  # reconnect after the database was restarted
    )
    migrate(engine)
    try:
        yield engine
    finally:
        engine.dispose()


def get_db(
    engine: Annotated[Engine, Depends(get_engine, scope="lifespan")],
) -> Iterator[Session]:
    """Request dependency: one session per request, sharing the app-wide engine."""
    with Session(engine, autoflush=False, expire_on_commit=False) as session:
        yield session
