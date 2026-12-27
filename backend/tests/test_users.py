import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from helpers import OWN_PAGES, USER, admin_headers, bearer, browser_login, login, refresh
from pps_access_manager.models import BrowserSession, User

BOB = {"email": "bob@example.com", "password": "S3cret-pass"}


@pytest.fixture
def admin(client):
    return admin_headers(client)


@pytest.fixture
def alice(client, admin):
    r = client.post("/users", json=USER, headers=admin)
    assert r.status_code == 201
    return r.json()


def my_id(client, headers):
    return client.get("/users/me", headers=headers).json()["id"]


@pytest.mark.parametrize(
    ("method", "path"),
    [("GET", ""), ("POST", ""), ("GET", "/{id}"), ("PATCH", "/{id}"), ("DELETE", "/{id}")],
)
def test_only_admins_can_manage_users(client, alice, method, path):
    url = "/users" + path.format(id=alice["id"])
    assert client.request(method, url).status_code == 401
    assert client.request(method, url, headers=bearer(login(client))).status_code == 403


def test_create_user(client, admin):
    r = client.post("/users", json=BOB | {"role": "admin"}, headers=admin)
    assert (r.status_code, r.json()["role"]) == (201, "admin")
    assert "password" not in r.text
    assert login(client, email="bob@example.com").status_code == 200


@pytest.mark.parametrize(
    ("changes", "status"),
    [
        ({"password": "weak"}, 422),
        ({"role": "owner"}, 422),
        ({"is_superuser": True}, 422),
        ({"email": "ALICE@example.com"}, 409),
        ({"email": "Admin@example.com"}, 409),
    ],
)
def test_create_user_checks_input(client, admin, alice, changes, status):
    assert client.post("/users", json=BOB | changes, headers=admin).status_code == status


def test_pagination_returns_every_user_once(client, admin):
    for i in range(5):
        user = BOB | {"email": f"user{i}@example.com"}
        client.post("/users", json=user, headers=admin)
    seen, cursor, totals = [], None, []
    while True:
        params = {"limit": 3} | ({"cursor": cursor} if cursor else {})
        page = client.get("/users", params=params, headers=admin).json()
        seen += [u["email"].split("@")[0] for u in page["items"]]
        totals.append(page["total"])
        if not (cursor := page["next_cursor"]):
            break
    # Newest first; the two accounts created at startup come last.
    assert seen[:5] == ["user4", "user3", "user2", "user1", "user0"]
    assert sorted(seen[5:]) == ["admin", "user"]
    assert totals == [7, None, None]


def test_pagination_handles_equal_timestamps(client, admin, engine):
    with Session(engine) as db:
        now = db.scalar(select(func.max(User.created_at)))
        db.add_all(User(email=f"u{i}@x.com", hashed_password="x", created_at=now) for i in range(4))
        db.commit()
    seen, cursor = [], None
    for _ in range(6):
        params = {"limit": 1} | ({"cursor": cursor} if cursor else {})
        page = client.get("/users", params=params, headers=admin).json()
        seen += [u["email"].split("@")[0] for u in page["items"]]
        cursor = page["next_cursor"]
    assert cursor is None
    assert sorted(seen) == ["admin", "u0", "u1", "u2", "u3", "user"]


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({"search": "LIC"}, {"alice"}),
        ({"search": "@example.com"}, {"alice", "admin", "user"}),
        ({"search": "%"}, set()),
        ({"search": "_"}, set()),
        ({"role": "admin"}, {"admin"}),
        ({"role": "user", "search": "ali"}, {"alice"}),
        ({"is_active": False}, set()),
    ],
)
def test_filters(client, admin, alice, params, expected):
    page = client.get("/users", params=params, headers=admin).json()
    assert {u["email"].split("@")[0] for u in page["items"]} == expected
    assert page["total"] == len(expected)


@pytest.mark.parametrize(
    ("params", "status"), [({"limit": 0}, 422), ({"limit": 101}, 422), ({"cursor": "äx"}, 400)]
)
def test_invalid_paging_is_rejected(client, admin, params, status):
    assert client.get("/users", params=params, headers=admin).status_code == status


def test_update_user(client, admin, alice):
    url = f"/users/{alice['id']}"
    changes = {"email": "alicia@example.com", "role": "admin"}
    r = client.patch(url, json=changes, headers=admin)
    assert r.json() == alice | changes
    assert client.get(url, headers=admin).json() == alice | changes
    # Changing only the case of one's own email is not a conflict.
    assert client.patch(url, json={"email": "Alicia@example.com"}, headers=admin).status_code == 200


@pytest.mark.parametrize(
    ("changes", "status"),
    [
        ({"email": "user@example.com"}, 409),
        ({"email": "admin@example.com"}, 409),
        ({"email": None}, 422),
        ({"role": None}, 422),
        ({"password": "weak"}, 422),
        ({"username": "alice"}, 422),
    ],
)
def test_update_user_checks_input(client, admin, alice, changes, status):
    r = client.patch(f"/users/{alice['id']}", json=changes, headers=admin)
    assert r.status_code == status


@pytest.mark.parametrize("changes", [{"password": "N3w-password"}, {"is_active": False}])
def test_password_change_and_deactivation_end_all_logins(client, admin, alice, changes):
    tokens = login(client)
    browser_login(client, USER["email"], USER["password"])
    url = f"/users/{alice['id']}"
    client.patch(url, json=changes, headers=admin)
    # Even if the account is active (again), old logins stay invalid.
    client.patch(url, json={"is_active": True}, headers=admin)

    assert client.get("/users/me", headers=bearer(tokens)).status_code == 401
    assert refresh(client, tokens.json()["refresh_token"]).status_code == 400
    assert client.get("/users/me", headers=OWN_PAGES).status_code == 401
    password = changes.get("password", USER["password"])
    assert login(client, password).status_code == 200


def test_inactive_user_cannot_log_in(client, admin, alice):
    client.patch(f"/users/{alice['id']}", json={"is_active": False}, headers=admin)
    r = login(client)
    assert (r.status_code, r.json()["error_description"]) == (400, "User is inactive")
    assert browser_login(client, USER["email"], USER["password"]).status_code == 403


def test_delete_user(client, admin, alice, engine):
    tokens = login(client)
    browser_login(client, USER["email"], USER["password"])
    url = f"/users/{alice['id']}"
    assert client.delete(url, headers=admin).status_code == 204
    assert client.get(url, headers=admin).status_code == 404
    assert client.delete(url, headers=admin).status_code == 404
    assert client.get("/users/me", headers=bearer(tokens)).status_code == 401
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(BrowserSession)) == 0


def test_admins_cannot_lock_themselves_out(client, admin):
    client.post("/users", json=BOB | {"role": "admin"}, headers=admin)
    bob = bearer(login(client, email="bob@example.com"))
    url = f"/users/{my_id(client, bob)}"
    assert client.patch(url, json={"role": "user"}, headers=bob).status_code == 409
    assert client.patch(url, json={"is_active": False}, headers=bob).status_code == 409
    assert client.delete(url, headers=bob).status_code == 409
    # Values that stay the same are fine, so forms can send everything.
    same = {"role": "admin", "is_active": True, "email": "new@example.com"}
    assert client.patch(url, json=same, headers=bob).status_code == 200


def test_predefined_admin_is_protected(client, admin):
    client.post("/users", json=BOB | {"role": "admin"}, headers=admin)
    bob = bearer(login(client, email="bob@example.com"))
    url = f"/users/{my_id(client, admin)}"
    assert client.patch(url, json={"role": "user"}, headers=bob).status_code == 409
    assert client.patch(url, json={"email": "new@example.com"}, headers=bob).status_code == 409
    assert client.delete(url, headers=bob).status_code == 409
    # Its email in another case is still the same, and other changes are fine.
    changes = {"email": "Admin@example.com", "password": "N3w-password"}
    assert client.patch(url, json=changes, headers=bob).status_code == 200
