from datetime import UTC, datetime
from urllib.parse import parse_qs, parse_qsl, urlsplit

import pytest
from sqlalchemy import update
from sqlalchemy.orm import Session

from helpers import OWN_PAGES, admin_headers, bearer, browser_login, refresh, register
from pps_access_manager.models import AuthCode
from pps_access_manager.security import pkce_challenge

CALLBACK = "https://app.example.com/callback"
VERIFIER = "v" * 43
CHALLENGE = pkce_challenge(VERIFIER)
REJECTED = {
    "error": "invalid_grant",
    "error_description": "Code is invalid, expired or already used",
}


def add_project(client, uri):
    data = {"name": "Test", "redirect_uri": uri}
    return client.post("/projects", json=data, headers=admin_headers(client)).json()["id"]


@pytest.fixture
def client_id(client):
    return add_project(client, CALLBACK)


def start(client, client_id, **changes):
    """What a project's login link does. A None value leaves the parameter out."""
    params = {
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": CALLBACK,
        "code_challenge": CHALLENGE,
        "code_challenge_method": "S256",
        "state": "xyz",
    } | changes
    params = {name: value for name, value in params.items() if value is not None}
    r = client.get("/auth/authorize", params=params, follow_redirects=False)
    assert r.status_code == 302
    return urlsplit(r.headers["location"])


def approve(client, client_id, **changes):
    """What the login page does after the user has signed in."""
    data = {"client_id": client_id, "redirect_uri": CALLBACK, "code_challenge": CHALLENGE}
    return client.post("/auth/authorize/approve", json=data | changes, headers=OWN_PAGES)


def get_code(client, client_id):
    url = approve(client, client_id).json()["redirect_to"]
    return parse_qs(urlsplit(url).query)["code"][0]


def exchange(client, client_id, code, **changes):
    data = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": CALLBACK,
        "client_id": client_id,
        "code_verifier": VERIFIER,
    } | changes
    return client.post("/auth/token", data=data)


def test_pkce_challenge_matches_rfc_7636_example():
    verifier = "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"
    assert pkce_challenge(verifier) == "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM"


def test_full_flow(client, client_id):
    register(client)
    login_page = start(client, client_id, state="a b&c")
    assert (login_page.netloc, login_page.path) == ("", "/login")
    query = dict(parse_qsl(login_page.query))
    assert (query["client_id"], query["state"]) == (client_id, "a b&c")

    browser_login(client, "alice@example.com", "S3cret-pass")
    url = approve(client, client_id, state=query["state"]).json()["redirect_to"]
    assert url.startswith(CALLBACK + "?")
    returned = dict(parse_qsl(urlsplit(url).query))
    assert returned["state"] == "a b&c"

    r = exchange(client, client_id, returned["code"])
    assert r.status_code == 200
    assert (r.json()["token_type"], r.json()["expires_in"]) == ("bearer", 900)
    assert r.headers["Cache-Control"] == "no-store"
    client.cookies.clear()
    assert client.get("/users/me", headers=bearer(r)).json()["email"] == "alice@example.com"


def test_prompt_create_opens_registration(client, client_id):
    assert start(client, client_id, prompt="create").path == "/register"


def test_existing_query_is_kept(client):
    uri = "http://localhost:3000/cb?x=1"
    client_id = add_project(client, uri)
    browser_login(client)
    url = approve(client, client_id, redirect_uri=uri).json()["redirect_to"]
    assert url.startswith(f"{uri}&code=")


@pytest.mark.parametrize(
    ("changes", "error"),
    [
        ({"response_type": "token"}, "unsupported_response_type"),
        ({"response_type": None}, "unsupported_response_type"),
        ({"code_challenge": None}, "invalid_request"),
        ({"code_challenge": "short"}, "invalid_request"),
        ({"code_challenge": CHALLENGE + "\n"}, "invalid_request"),
        ({"code_challenge_method": "plain"}, "invalid_request"),
        ({"code_challenge_method": None}, "invalid_request"),
    ],
)
def test_bad_requests_are_reported_to_the_project(client, client_id, changes, error):
    url = start(client, client_id, **changes)
    assert f"{url.scheme}://{url.netloc}{url.path}" == CALLBACK
    query = dict(parse_qsl(url.query))
    assert (query["error"], query["state"]) == (error, "xyz")


@pytest.mark.parametrize(
    "uri",
    [
        "https://evil.example.com/callback",
        "https://app.example.com/callback/",
        "https://app.example.com/callback?next=https://evil.example.com",
        "https://app.example.com.evil.com/callback",
        "https://app.example.com@evil.com/callback",
        "http://app.example.com/callback",
        "javascript:alert(1)",
        "//evil.example.com",
        "",
    ],
)
def test_other_addresses_are_never_redirected_to(client, client_id, uri):
    # Not even with an error: the user stays on the login page, which explains the problem.
    for changes in ({}, {"response_type": "token"}):
        url = start(client, client_id, redirect_uri=uri, **changes)
        assert (url.netloc, url.path) == ("", "/login")
    params = {"client_id": client_id, "redirect_uri": uri}
    assert client.get("/auth/authorize/target", params=params).status_code == 400
    browser_login(client)
    assert approve(client, client_id, redirect_uri=uri).status_code == 400


@pytest.mark.parametrize("unknown", ["", "x", "8185060c-942d-4ac9-aaab-7f0f73df0c2f", None])
def test_unknown_projects_are_refused(client, client_id, unknown):
    assert start(client, unknown).path == "/login"
    params = {"client_id": unknown or "", "redirect_uri": CALLBACK}
    assert client.get("/auth/authorize/target", params=params).status_code == 400


def test_a_projects_address_does_not_work_for_another(client, client_id):
    other = add_project(client, "https://other.example.com/cb")
    browser_login(client)
    assert approve(client, other).status_code == 400


def test_target_returns_host(client, client_id):
    params = {"client_id": client_id, "redirect_uri": CALLBACK}
    r = client.get("/auth/authorize/target", params=params)
    assert r.json() == {"host": "app.example.com"}


def test_approve_requires_login_and_pkce(client, client_id):
    assert approve(client, client_id).status_code == 401
    browser_login(client)
    assert approve(client, client_id, code_challenge="short").status_code == 422


def test_code_works_only_once(client, client_id):
    browser_login(client)
    code = get_code(client, client_id)
    assert exchange(client, client_id, code).status_code == 200
    r = exchange(client, client_id, code)
    assert (r.status_code, r.json()) == (400, REJECTED)


@pytest.mark.parametrize(
    "changes",
    [
        {"code_verifier": "w" * 43},
        {"redirect_uri": "http://localhost:3000/cb"},
        {"client_id": "8185060c-942d-4ac9-aaab-7f0f73df0c2f"},
    ],
)
def test_mismatch_is_rejected_and_uses_up_the_code(client, client_id, changes):
    browser_login(client)
    code = get_code(client, client_id)
    data = {"client_id": client_id, "code": code} | changes
    assert exchange(client, **data).json() == REJECTED
    assert exchange(client, client_id, code).json() == REJECTED


def test_expired_and_unknown_codes_are_rejected(client, client_id, engine):
    browser_login(client)
    code = get_code(client, client_id)
    with Session(engine) as db:
        db.execute(update(AuthCode).values(expires_at=datetime.now(UTC)))
        db.commit()
    assert exchange(client, client_id, code).json() == REJECTED
    assert exchange(client, client_id, "made-up").json() == REJECTED


def test_refresh_is_tied_to_the_project(client, client_id):
    other = add_project(client, "https://other.example.com/cb")
    browser_login(client)
    tokens = exchange(client, client_id, get_code(client, client_id)).json()
    assert refresh(client, tokens["refresh_token"]).status_code == 400
    assert refresh(client, tokens["refresh_token"], client_id=other).status_code == 400
    renewed = refresh(client, tokens["refresh_token"], client_id=client_id)
    assert renewed.status_code == 200

    # Renewed tokens are tied to it too, and deleting the project ends them.
    token = renewed.json()["refresh_token"]
    assert refresh(client, token).status_code == 400
    client.delete(f"/projects/{client_id}", headers=admin_headers(client))
    assert refresh(client, token, client_id=client_id).status_code == 400


def test_deleting_a_project_removes_its_codes(client, client_id):
    browser_login(client)
    code = get_code(client, client_id)
    r = client.delete(f"/projects/{client_id}", headers=admin_headers(client))
    assert r.status_code == 204
    assert exchange(client, client_id, code).json() == REJECTED


@pytest.mark.parametrize(
    ("data", "error"),
    [
        ({"grant_type": "client_credentials"}, "unsupported_grant_type"),
        ({"grant_type": "authorization_code"}, "invalid_request"),
        ({"grant_type": "authorization_code", "code": "x"}, "invalid_request"),
        ({"grant_type": "refresh_token"}, "invalid_request"),
        ({"grant_type": "refresh_token", "refresh_token": "x"}, "invalid_grant"),
        ({"grant_type": "password", "username": "admin"}, "invalid_request"),
        ({}, "invalid_request"),
    ],
)
def test_token_errors_have_the_standard_format(client, data, error):
    r = client.post("/auth/token", data=data)
    assert (r.status_code, r.json()["error"]) == (400, error)
    assert set(r.json()) == {"error", "error_description"}
