import pytest

from helpers import admin_headers, bearer, login, register

APP = {"name": "App", "redirect_uri": "https://app.example.com/callback"}


@pytest.fixture
def admin(client):
    return admin_headers(client)


@pytest.fixture
def app_project(client, admin):
    r = client.post("/projects", json=APP, headers=admin)
    assert r.status_code == 201
    return r.json()


def is_allowed(client, project, uri):
    params = {"client_id": project["id"], "redirect_uri": uri}
    return client.get("/auth/authorize/target", params=params).status_code == 200


@pytest.mark.parametrize(
    ("method", "path"), [("GET", ""), ("POST", ""), ("PATCH", "/{id}"), ("DELETE", "/{id}")]
)
def test_only_admins_can_manage_projects(client, app_project, method, path):
    url = "/projects" + path.format(id=app_project["id"])
    assert client.request(method, url).status_code == 401
    register(client)
    assert client.request(method, url, headers=bearer(login(client))).status_code == 403


def test_changes_apply_immediately(client, admin):
    old = APP["redirect_uri"]
    project = client.post("/projects", json=APP, headers=admin).json()
    assert is_allowed(client, project, old)

    url, new = f"/projects/{project['id']}", "https://new.example.com/cb"
    r = client.patch(url, json={"redirect_uri": new}, headers=admin)
    assert r.json() == project | {"redirect_uri": new}
    assert is_allowed(client, project, new) and not is_allowed(client, project, old)

    assert client.delete(url, headers=admin).status_code == 204
    assert not is_allowed(client, project, new)
    assert client.delete(url, headers=admin).status_code == 404


def test_list_is_sorted_by_name(client, admin):
    for name in ("beta", "Alpha", "Gamma"):
        data = {"name": f" {name} ", "redirect_uri": f"https://{name}.example.com/"}
        client.post("/projects", json=data, headers=admin)
    names = [p["name"] for p in client.get("/projects", headers=admin).json()]
    assert names == ["Alpha", "beta", "Gamma"]


def test_addresses_are_unique(client, admin, app_project):
    assert client.post("/projects", json=APP, headers=admin).status_code == 409
    other = APP | {"redirect_uri": "https://other.example.com/"}
    url = f"/projects/{client.post('/projects', json=other, headers=admin).json()['id']}"
    assert client.patch(url, json=APP, headers=admin).status_code == 409
    # Saving without changes is fine.
    assert client.patch(url, json=other, headers=admin).status_code == 200


@pytest.mark.parametrize(
    "uri",
    [
        "http://localhost:3000/callback",
        "http://127.0.0.1/cb",
        "http://[::1]:3000/cb",
        "https://app.example.com",
        "https://app.example.com:8443/cb?a=b",
    ],
)
def test_safe_addresses_are_accepted(client, admin, uri):
    r = client.post("/projects", json=APP | {"redirect_uri": uri}, headers=admin)
    assert r.status_code == 201
    assert is_allowed(client, r.json(), uri)


@pytest.mark.parametrize(
    "changes",
    [
        {"redirect_uri": "http://app.example.com/cb"},
        {"redirect_uri": "http://localhost.evil.com/cb"},
        {"redirect_uri": "https://a.com/#x"},
        {"redirect_uri": "https://a.com/#"},
        {"redirect_uri": "https://user:pass@a.com/"},
        {"redirect_uri": "https://a.com\\@evil.com/"},
        {"redirect_uri": "https://a.com/\n"},
        {"redirect_uri": "https://a.com/a b"},
        {"redirect_uri": "https://a.com:port/"},
        {"redirect_uri": "https://[a/"},
        {"redirect_uri": "javascript:alert(1)"},
        {"redirect_uri": "//a.com/cb"},
        {"redirect_uri": "/cb"},
        {"redirect_uri": ""},
        {"redirect_uri": None},
        {"redirect_uri": "https://a.com/" + "a" * 500},
        {"name": "  "},
        {"name": "a" * 51},
        {"extra": 1},
    ],
)
def test_invalid_input_is_rejected(client, admin, app_project, changes):
    assert client.post("/projects", json=APP | changes, headers=admin).status_code == 422
    url = f"/projects/{app_project['id']}"
    assert client.patch(url, json=changes, headers=admin).status_code == 422
