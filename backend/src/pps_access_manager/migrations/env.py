"""Alembic entry point, used by the app at startup and by the `alembic` command."""

from alembic import context
from sqlalchemy import create_engine

from pps_access_manager.config import get_settings
from pps_access_manager.models import Base


def run(connection) -> None:
    # Batch mode lets SQLite change existing columns, by rebuilding the table.
    context.configure(connection=connection, target_metadata=Base.metadata, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()


connection = context.config.attributes.get("connection")
if connection is not None:
    run(connection)
else:
    with create_engine(get_settings().database_url).begin() as connection:
        run(connection)
