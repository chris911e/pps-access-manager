USER = {"username": "alice", "email": "alice@example.com", "password": "S3cret-pass"}
# Sent by the service's own pages; the session cookie works only together with it.
OWN_PAGES = {"X-Requested-With": "test"}


def login(client, password=USER["password"], username=USER["username"]):
    return client.post("/auth/token", data={"username": username, "password": password})


def refresh(client, refresh_token, **data):
    data |= {"grant_type": "refresh_token", "refresh_token": refresh_token}
    return client.post("/auth/token", data=data)


def bearer(response):
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def admin_headers(client):
    return bearer(login(client, "admin", username="admin"))


def new_key(client):
    r = client.post("/auth/key", headers=admin_headers(client))
    assert r.status_code == 201
    return r.json()["key"]


def register_with(client, key, **changes):
    return client.post("/auth/register", json=USER | {"registration_key": key} | changes)


def register(client, **changes):
    return register_with(client, new_key(client), **changes)


def browser_login(client, username="admin", password="admin"):
    """Log in the way the login page does. The client then keeps the session cookie."""
    data = {"username": username, "password": password}
    return client.post("/auth/session", json=data, headers=OWN_PAGES)
