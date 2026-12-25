from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from pps_access_manager.models import Base, Role, User
from pps_access_manager.seed import _ensure_account


def test_admin_can_log_in(client):
    r = client.post("/auth/token", data={"username": "admin", "password": "admin"})
    assert r.status_code == 200


def test_existing_admin_is_kept():
    engine = create_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(engine)
    _ensure_account(engine, "admin", "admin@example.com", "first", Role.ADMIN)
    with Session(engine) as db:
        before = db.scalar(select(User.hashed_password))
    _ensure_account(engine, "admin", "admin@example.com", "second", Role.ADMIN)
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(User)) == 1
        assert db.scalar(select(User.hashed_password)) == before
    engine.dispose()


def test_existing_account_gets_admin_role():
    engine = create_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(User(username="admin", email="admin@example.com", hashed_password="x"))
        db.commit()
        assert db.scalar(select(User.role)) == Role.USER
    _ensure_account(engine, "admin", "admin@example.com", "admin", Role.ADMIN)
    with Session(engine) as db:
        assert db.scalar(select(User.role)) == Role.ADMIN
    engine.dispose()


def test_test_user_is_a_normal_user(client):
    r = client.post("/auth/token", data={"username": "user", "password": "user"})
    assert r.status_code == 200
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert client.get("/users/me", headers=headers).json()["role"] == "user"
    assert client.post("/auth/key", headers=headers).status_code == 403


def test_test_user_never_changes_an_existing_admin():
    engine = create_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(engine)
    _ensure_account(engine, "admin", "admin@example.com", "admin", Role.ADMIN)
    _ensure_account(engine, "admin", "user@example.com", "user", Role.USER)
    with Session(engine) as db:
        assert db.scalars(select(User.role)).all() == [Role.ADMIN]
    engine.dispose()
