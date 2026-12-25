import pytest

from pps_access_manager.routers import pages


@pytest.fixture
def built(tmp_path, monkeypatch):
    (tmp_path / "index.html").write_text("<title>pages</title>")
    monkeypatch.setattr(pages.settings, "frontend_dir", tmp_path)


@pytest.mark.parametrize("path", ["/login", "/register", "/admin"])
def test_pages_are_served_with_security_headers(client, built, path):
    r = client.get(path)
    assert (r.status_code, r.text) == (200, "<title>pages</title>")
    assert "script-src 'self';" in r.headers["Content-Security-Policy"]
    assert "frame-ancestors 'none'" in r.headers["Content-Security-Policy"]
    assert r.headers["X-Frame-Options"] == "DENY"
    assert r.headers["Referrer-Policy"] == "no-referrer"
    assert r.headers["Cache-Control"] == "no-store"


def test_root_leads_to_login(client, built):
    assert str(client.get("/").url).endswith("/login")


def test_missing_build_is_explained(client, tmp_path, monkeypatch):
    monkeypatch.setattr(pages.settings, "frontend_dir", tmp_path)
    r = client.get("/login")
    assert r.status_code == 503
    assert "make build" in r.json()["detail"]
