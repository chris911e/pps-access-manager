import logging
import re

import pytest

from helpers import USER, admin_headers, browser_login, login, new_key, register, register_with
from pps_access_manager.logs import Formatter, configure_logging


@pytest.fixture
def lines(client):
    """Returns the log lines so far, formatted like in production."""
    formatter = logging.getLogger().handlers[0].formatter
    assert isinstance(formatter, Formatter)
    written = []

    class Collect(logging.Handler):
        def emit(self, record):
            written.append(formatter.format(record))

    handler = Collect()
    logging.getLogger("pps_access_manager").addHandler(handler)
    yield written
    logging.getLogger("pps_access_manager").removeHandler(handler)


def test_lines_have_time_request_and_user(client, lines):
    client.get("/users", params={"search": "secret"}, headers=admin_headers(client))
    timestamp = r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}[+-]\d\d:\d\d"
    request = r"\[[0-9a-f]{8} testclient admin@example\.com\]"
    pattern = rf"{timestamp} INFO    pps_access_manager\.logs {request} GET /users 200 in \d+ ms"
    assert re.fullmatch(pattern, lines[-1])


def test_lines_of_one_request_share_an_id(client, lines):
    browser_login(client)
    ids = {re.search(r"\[(\w{8}) ", line)[1] for line in lines}
    assert len(lines) == 2 and len(ids) == 1
    client.get("/users/me")
    assert re.search(r"\[(\w{8}) ", lines[-1])[1] not in ids


def test_failed_logins_give_the_reason(client, lines):
    register(client)
    login(client, "wrong")
    login(client, email="typed-my-Passw0rd-here")
    text = "\n".join(lines)
    assert "Login failed for alice@example.com: wrong password" in text
    assert "Login failed: no account with this email" in text
    assert "typed-my-Passw0rd-here" not in text


def test_secrets_are_not_logged(client, lines):
    key = new_key(client)
    register_with(client, key)
    tokens = login(client).json()
    browser_login(client, USER["email"], USER["password"])
    text = "\n".join(lines)
    assert "Created user alice@example.com" in text
    for secret in (key, USER["password"], *tokens.values(), client.cookies["session"]):
        if isinstance(secret, str) and secret != "bearer":
            assert secret not in text


def test_line_breaks_in_the_address_cannot_fake_lines(client, lines):
    client.get("/x%0Afake")
    assert "GET /x%0Afake 404" in lines[-1]
    assert "\n" not in lines[-1]


def test_uvicorn_uses_the_same_format():
    # Uvicorn sets up its own handlers before it loads the app.
    logging.getLogger("uvicorn").addHandler(logging.StreamHandler())
    logging.getLogger("uvicorn").propagate = False
    configure_logging()
    assert logging.getLogger("uvicorn").handlers == []
    assert logging.getLogger("uvicorn").propagate
    assert not logging.getLogger("uvicorn.access").hasHandlers()
