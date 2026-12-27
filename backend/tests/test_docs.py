def test_docs_page_hides_client_fields(client):
    r = client.get("/docs")
    assert r.status_code == 200
    assert "/openapi.json" in r.text
    assert 'label[for^="client_secret"]' in r.text


def test_login_accepts_standard_oauth2_fields(client):
    # Swagger UI and other OAuth2 clients also send grant_type and scope.
    form = {"grant_type": "password", "scope": "", "username": "admin@example.com"}
    form["password"] = "admin"
    assert client.post("/auth/token", data=form).status_code == 200
