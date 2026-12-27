"""The frontend image serves the pages with nginx, which repeats some of the backend's settings."""

import re
from pathlib import Path

import pytest

from pps_access_manager.main import app

NGINX = (Path(__file__).parents[2] / "frontend" / "nginx.conf.template").read_text()


@pytest.mark.parametrize(
    "name",
    ["Content-Security-Policy", "X-Content-Type-Options", "X-Frame-Options", "Referrer-Policy"],
)
def test_security_headers_match(client, name):
    assert f'add_header {name} "{client.get("/health").headers[name]}" always;' in NGINX


def test_all_api_paths_reach_the_backend():
    pattern = re.search(r"location ~ (\S+\|health\)\S*) \{", NGINX)[1]
    for path in [*app.openapi()["paths"], "/docs", "/redoc", "/openapi.json"]:
        assert re.match(pattern, path), path
