from datetime import UTC, datetime

import pytest
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from helpers import OWN_PAGES, browser_login
from pps_access_manager import browser_sessions
from pps_access_manager.models import BrowserSession


def test_login_and_logout(client, engine):
    r = browser_login(client)
    assert (r.status_code, r.json()["email"]) == (200, "admin@example.com")
    cookie = client.cookies["session"]
    assert client.get("/users/me", headers=OWN_PAGES).status_code == 200
    with Session(engine) as db:
        assert db.scalars(select(BrowserSession.token_hash)).one() != cookie

    assert client.delete("/auth/session", headers=OWN_PAGES).status_code == 204
    assert "session" not in client.cookies
    # The session is gone on the server too, not only in the browser.
    client.cookies.set("session", cookie)
    assert client.get("/users/me", headers=OWN_PAGES).status_code == 401


def test_wrong_password_sets_no_cookie(client):
    r = browser_login(client, password="wrong")
    assert r.status_code == 401
    assert "set-cookie" not in r.headers


def test_cookie_only_works_from_own_pages(client):
    browser_login(client)
    assert client.get("/users").status_code == 401
    assert client.post("/auth/key").status_code == 401
    assert client.delete("/auth/session").status_code == 403
    # Without the header, another site could log a visitor in to an account it controls.
    data = {"email": "admin@example.com", "password": "admin"}
    assert client.post("/auth/session", json=data).status_code == 403


def test_other_sites_may_not_send_the_header(client):
    r = client.options(
        "/users",
        headers={
            "Origin": "https://app.example.com",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "x-requested-with",
        },
    )
    assert not [name for name in r.headers if name.startswith("access-control-")]


def test_expired_session_is_rejected(client, engine):
    browser_login(client)
    with Session(engine) as db:
        db.execute(update(BrowserSession).values(expires_at=datetime.now(UTC)))
        db.commit()
    assert client.get("/users/me", headers=OWN_PAGES).status_code == 401


@pytest.mark.parametrize("secure", [True, False])
def test_cookie_attributes(client, monkeypatch, secure):
    monkeypatch.setattr(browser_sessions.settings, "cookie_secure", secure)
    cookie = browser_login(client).headers["set-cookie"]
    assert cookie.startswith("__Host-session=" if secure else "session=")
    assert ("Secure" in cookie) == secure
    for attribute in ("HttpOnly", "SameSite=strict", "Path=/", "Max-Age=43200"):
        assert attribute in cookie
