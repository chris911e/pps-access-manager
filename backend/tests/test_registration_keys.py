from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from helpers import USER, admin_headers, login, new_key, register, register_with
from pps_access_manager import registration_keys
from pps_access_manager.models import Base, RegistrationKey

BOB = {"username": "bob", "email": "bob@example.com"}
REJECTED = {"detail": "Registration key is invalid, expired or already used"}


def test_key_expires_after_seven_days(client):
    r = client.post("/auth/key", headers=admin_headers(client))
    remaining = datetime.fromisoformat(r.json()["expires_at"]) - datetime.now(UTC)
    assert timedelta(days=6, hours=23) < remaining <= timedelta(days=7)


def test_only_admin_can_generate_keys(client):
    assert client.post("/auth/key").status_code == 401
    assert client.get("/auth/key").status_code == 401
    assert client.patch("/auth/key/1", json={}).status_code == 401
    assert client.delete("/auth/key/1").status_code == 401
    register(client)
    headers = {"Authorization": f"Bearer {login(client).json()['access_token']}"}
    assert client.post("/auth/key", headers=headers).status_code == 403
    assert client.get("/auth/key", headers=headers).status_code == 403
    assert client.patch("/auth/key/1", json={}, headers=headers).status_code == 403
    assert client.delete("/auth/key/1", headers=headers).status_code == 403


def test_register_requires_key(client):
    assert client.post("/auth/register", json=USER).status_code == 422
    r = register_with(client, "made-up-key")
    assert (r.status_code, r.json()) == (403, REJECTED)


def test_key_works_only_once(client):
    key = new_key(client)
    assert register_with(client, key).status_code == 201
    r = register_with(client, key, **BOB)
    assert (r.status_code, r.json()) == (403, REJECTED)


def test_expired_key_is_rejected(client, monkeypatch):
    monkeypatch.setattr(registration_keys.settings, "registration_key_expire_days", -1)
    r = register_with(client, new_key(client))
    assert (r.status_code, r.json()) == (403, REJECTED)


def test_failed_registration_does_not_use_up_key(client):
    register(client)
    key = new_key(client)
    assert register_with(client, key).status_code == 409
    assert register_with(client, key, **BOB).status_code == 201


@pytest.mark.parametrize("username", ["admin", "Admin"])
def test_admin_name_is_reserved(client, monkeypatch, username):
    key = new_key(client)
    # Pretend the admin account does not exist: the name must still be refused.
    monkeypatch.setattr(Session, "scalar", lambda *args, **kwargs: None)
    r = register_with(client, key, username=username)
    assert (r.status_code, r.json()["detail"]) == (409, "Username already registered")


def test_only_hash_is_stored():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        key, _ = registration_keys.create_key(db)
        stored = db.scalars(select(RegistrationKey.key_hash)).one()
    assert stored != key and len(stored) == 64
    engine.dispose()


def test_list_shows_only_active_keys(client, monkeypatch):
    headers = admin_headers(client)
    assert client.get("/auth/key", headers=headers).json() == []

    register(client)  # uses up a key
    with monkeypatch.context() as m:
        m.setattr(registration_keys.settings, "registration_key_expire_days", -1)
        new_key(client)  # already expired
    created = [client.post("/auth/key", headers=headers).json() for _ in range(2)]

    r = client.get("/auth/key", headers=headers)
    assert r.status_code == 200
    # Newest first, with the same details as when created, but without the key itself.
    fields = ("id", "note", "created_at", "expires_at")
    assert r.json() == [{f: entry[f] for f in fields} for entry in reversed(created)]


def test_cancelled_key_cannot_be_used(client):
    headers = admin_headers(client)
    cancelled, kept = (client.post("/auth/key", headers=headers).json() for _ in range(2))

    assert client.delete(f"/auth/key/{cancelled['id']}", headers=headers).status_code == 204
    assert [k["id"] for k in client.get("/auth/key", headers=headers).json()] == [kept["id"]]
    r = register_with(client, cancelled["key"])
    assert (r.status_code, r.json()) == (403, REJECTED)
    assert register_with(client, kept["key"]).status_code == 201


def test_cancel_only_works_on_active_keys(client):
    headers = admin_headers(client)
    key = client.post("/auth/key", headers=headers).json()
    url = f"/auth/key/{key['id']}"
    assert client.delete("/auth/key/999", headers=headers).status_code == 404
    assert client.delete(url, headers=headers).status_code == 204
    assert client.delete(url, headers=headers).status_code == 404  # already cancelled

    used = client.post("/auth/key", headers=headers).json()
    assert register_with(client, used["key"]).status_code == 201
    assert client.delete(f"/auth/key/{used['id']}", headers=headers).status_code == 404


def days_left(entry):
    expires_at = datetime.fromisoformat(entry["expires_at"])
    return round((expires_at - datetime.now(UTC)) / timedelta(days=1))


def test_create_key_with_note_and_expiry(client):
    data = {"note": "for Bob", "expires_in_days": 30}
    entry = client.post("/auth/key", json=data, headers=admin_headers(client)).json()
    assert (entry["note"], days_left(entry)) == ("for Bob", 30)


def test_edit_key(client):
    headers = admin_headers(client)
    created = client.post("/auth/key", json={"note": "old"}, headers=headers).json()
    url = f"/auth/key/{created['id']}"

    edited = client.patch(url, json={"expires_in_days": 14}, headers=headers).json()
    assert (edited["note"], days_left(edited)) == ("old", 14)
    edited = client.patch(url, json={"note": None}, headers=headers).json()
    assert (edited["note"], days_left(edited)) == (None, 14)

    assert client.patch(url, json={"expires_in_days": 0}, headers=headers).status_code == 422
    assert client.patch(url, json={"expires_in_days": None}, headers=headers).status_code == 422
    assert register_with(client, created["key"]).status_code == 201
    # Used keys can't be brought back.
    r = client.patch(url, json={"expires_in_days": 14}, headers=headers)
    assert r.status_code == 404
