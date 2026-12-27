import os

# Set before the app is imported, so that a local .env can't influence the tests.
os.environ |= {
    "JWT_SECRET": "test-secret-that-is-long-enough-for-hs256",
    "COOKIE_SECURE": "false",
    "ADMIN_USERNAME": "admin",
    "ADMIN_EMAIL": "admin@example.com",
    "ADMIN_PASSWORD": "admin",
    "TEST_USER_USERNAME": "user",
    "TEST_USER_EMAIL": "user@example.com",
    "TEST_USER_PASSWORD": "user",
}

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.pool import StaticPool

from pps_access_manager.database import get_engine
from pps_access_manager.main import app
from pps_access_manager.models import Base
from pps_access_manager.throttle import login_throttle

# Optional: run the tests against this PostgreSQL database instead of SQLite. It gets emptied!
POSTGRES_URL = os.environ.get("TEST_POSTGRES_URL")


@pytest.fixture
def empty_engine():
    """An empty database, without tables."""
    if POSTGRES_URL:
        engine = create_engine(POSTGRES_URL)
        with engine.begin() as db:
            db.execute(text("DROP SCHEMA public CASCADE"))
            db.execute(text("CREATE SCHEMA public"))
    else:
        engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
        )
    yield engine
    engine.dispose()


@pytest.fixture
def engine(empty_engine):
    Base.metadata.create_all(empty_engine)
    return empty_engine


@pytest.fixture
def client(engine):
    # Overrides apply to lifespan dependencies too: each test gets a fresh in-memory DB.
    app.dependency_overrides[get_engine] = lambda: engine
    login_throttle.clear()
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
