from uuid import UUID

import jwt
import pytest
from sqlalchemy.orm import Session

from helpers import USER, admin_headers, login, new_key, refresh, register, register_with
from pps_access_manager.config import get_settings


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_register(client):
    r = register(client)
    assert r.status_code == 201
    body = r.json()
    assert body["username"] == "alice"
    assert UUID(body["id"]).version == 4
    assert "password" not in body and "hashed_password" not in body


@pytest.mark.parametrize(
    ("changes", "detail"),
    [
        ({"email": "other@example.com"}, "Username already registered"),
        ({"email": "other@example.com", "username": "ALICE"}, "Username already registered"),
        ({"username": "bob"}, "Email already registered"),
        ({"username": "bob", "email": "ALICE@example.com"}, "Email already registered"),
    ],
)
def test_register_duplicate(client, changes, detail):
    register(client)
    r = register(client, **changes)
    assert r.status_code == 409
    assert r.json()["detail"] == detail


def test_register_race_returns_conflict(client, monkeypatch):
    register(client)
    key = new_key(client)
    # Simulate both requests passing the duplicate checks before either is saved.
    monkeypatch.setattr(Session, "scalar", lambda *args, **kwargs: None)
    assert register_with(client, key).status_code == 409


def test_register_accepts_maximum_lengths(client):
    user = {
        "username": "a" * 16,
        "email": "a" * 52 + "@example.com",
        "password": "S-" + "a" * 254,
    }
    assert register(client, **user).status_code == 201
    form = {"username": user["username"], "password": user["password"]}
    assert client.post("/auth/token", data=form).status_code == 200


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("username", "al", "at least 3 characters"),
        ("username", "a" * 17, "at most 16 characters"),
        ("email", "not-an-email", "valid email"),
        ("email", "a" * 53 + "@example.com", "at most 64 characters"),
        ("password", "S3cret-", "at least 8 characters"),
        ("password", "S-" + "a" * 255, "at most 256 characters"),
        ("password", "s3cret-pass", "at least 1 uppercase letter"),
        ("password", "S3cretpass", "at least 1 special character"),
        ("password", "s3cretpass", "1 uppercase letter and 1 special character"),
    ],
)
def test_register_rejects_invalid_input(client, field, value, message):
    r = register(client, **{field: value})
    assert r.status_code == 422
    error = r.json()["detail"][0]
    assert error["loc"] == ["body", field]
    assert message in error["msg"]


def test_login_and_me(client):
    register(client)
    r = login(client)
    assert r.status_code == 200
    token = r.json()["access_token"]
    me = client.get("/users/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == USER["email"]


def test_login_wrong_password(client):
    register(client)
    r = login(client, "wrong-password")
    assert r.status_code == 400
    assert r.json() == {
        "error": "invalid_grant",
        "error_description": "Incorrect username or password",
    }


def test_me_requires_token(client):
    missing = client.get("/users/me")
    assert missing.status_code == 401
    assert missing.json() == {"detail": "Not logged in"}
    assert missing.headers["WWW-Authenticate"] == "Bearer"
    bad = client.get("/users/me", headers={"Authorization": "Bearer nope"})
    assert bad.status_code == 401


def test_refresh(client):
    register(client)
    tokens = login(client).json()
    r = refresh(client, tokens["refresh_token"])
    assert r.status_code == 200
    assert r.json()["access_token"]


def test_tokens_not_interchangeable(client):
    register(client)
    tokens = login(client).json()
    # access token cannot be used to refresh
    r = refresh(client, tokens["access_token"])
    assert (r.status_code, r.json()["error"]) == (400, "invalid_grant")
    # refresh token cannot be used as bearer token
    r = client.get("/users/me", headers={"Authorization": f"Bearer {tokens['refresh_token']}"})
    assert r.status_code == 401


def test_predefined_admin_has_admin_role(client):
    assert client.get("/users/me", headers=admin_headers(client)).json()["role"] == "admin"


def test_registration_always_creates_normal_users(client):
    assert register(client, role="admin").json()["role"] == "user"


def test_malformed_tokens_are_rejected(client):
    # Correctly signed, but from before tokens had a version and IDs were UUIDs.
    claims = {"sub": "1", "type": "access", "iat": 0, "exp": 2**40}
    token = jwt.encode(claims, get_settings().jwt_secret, algorithm="HS256")
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/users/me", headers=headers).status_code == 401


def test_too_many_failed_logins_are_blocked(client):
    register(client)
    for _ in range(10):
        assert login(client, "wrong").status_code == 400
    blocked = login(client)
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) > 0
    # Other accounts are not affected.
    assert login(client, "admin", username="admin").status_code == 200


def test_successful_login_resets_failure_count(client):
    register(client)
    for _ in range(2):
        for _ in range(9):
            login(client, "wrong")
        assert login(client).status_code == 200


def test_null_characters_are_no_server_error(client):
    # PostgreSQL can't store or compare them.
    assert login(client, username="a\0b").status_code in (400, 422)
    r = client.get("/users", params={"search": "\0"}, headers=admin_headers(client))
    assert r.status_code < 500
