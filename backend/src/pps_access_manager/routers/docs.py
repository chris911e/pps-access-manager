from fastapi import APIRouter, Request
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse

router = APIRouter(include_in_schema=False)

# Swagger UI always shows the OAuth2 client fields and has no option to turn them off.
# This service has no OAuth2 clients, so hide those rows in the Authorize window.
HIDE_CLIENT_FIELDS = """<style>
.auth-container .wrapper:has(> label[for="password_type"]),
.auth-container .wrapper:has(> label[for^="client_id"]),
.auth-container .wrapper:has(> label[for^="client_secret"]) { display: none; }
</style>
</head>"""


@router.get("/docs")
def swagger_ui(request: Request) -> HTMLResponse:
    app = request.app
    page = get_swagger_ui_html(
        openapi_url=request.scope.get("root_path", "").rstrip("/") + app.openapi_url,
        title=f"{app.title} - Swagger UI",
    )
    return HTMLResponse(page.body.decode().replace("</head>", HIDE_CLIENT_FIELDS, 1))
