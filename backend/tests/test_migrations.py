from concurrent.futures import ThreadPoolExecutor

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, text

from conftest import POSTGRES_URL
from pps_access_manager.database import migrate
from pps_access_manager.models import Base


def schema_differences(engine):
    with engine.connect() as connection:
        return compare_metadata(MigrationContext.configure(connection), Base.metadata)


def test_migrations_match_the_models(empty_engine):
    """Fails if a model was changed without adding a migration."""
    migrate(empty_engine)
    assert schema_differences(empty_engine) == []
    migrate(empty_engine)  # running again changes nothing


@pytest.mark.skipif(not POSTGRES_URL, reason="SQLite is only used by one instance")
def test_instances_can_start_at_the_same_time(empty_engine):
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(migrate, [empty_engine] * 4))
    assert schema_differences(empty_engine) == []


def test_database_from_before_migrations_is_upgraded(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path}/old.db")
    with engine.begin() as db:
        db.execute(
            text(
                "CREATE TABLE users (id CHAR(32) NOT NULL PRIMARY KEY, "
                "username VARCHAR(64) NOT NULL, email VARCHAR(255) NOT NULL, "
                "hashed_password VARCHAR(255) NOT NULL, is_active BOOLEAN NOT NULL, "
                "role VARCHAR(16) DEFAULT 'user' NOT NULL, created_at DATETIME NOT NULL)"
            )
        )
        db.execute(text("CREATE UNIQUE INDEX ix_users_username ON users (username)"))
        db.execute(text("CREATE UNIQUE INDEX ix_users_email ON users (email)"))
        db.execute(
            text(
                "CREATE TABLE registration_keys (id INTEGER NOT NULL PRIMARY KEY, "
                "key_hash VARCHAR(64) NOT NULL, created_at DATETIME NOT NULL, "
                "expires_at DATETIME NOT NULL, used_at DATETIME)"
            )
        )
        db.execute(
            text(
                "CREATE UNIQUE INDEX ix_registration_keys_key_hash ON registration_keys (key_hash)"
            )
        )
        db.execute(
            text("INSERT INTO users VALUES ('a', 'old', 'o@x.com', 'h', 1, 'admin', '2026')")
        )
    migrate(engine)
    assert schema_differences(engine) == []
    with engine.connect() as db:
        assert db.execute(text("SELECT email, role, token_version FROM users")).all() == [
            ("o@x.com", "admin", 0)
        ]
    engine.dispose()
