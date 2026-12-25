from collections.abc import Awaitable, Callable

from fastapi import Request, Response

CONTENT_SECURITY_POLICY = "; ".join(
    [
        "default-src 'none'",
        "script-src 'self'",
        "style-src 'self'",
        "img-src 'self' data:",
        "connect-src 'self'",
        "form-action 'self'",
        "base-uri 'none'",
        "frame-ancestors 'none'",
    ]
)
# These load Swagger UI and ReDoc from a CDN, which the policy above would block.
API_DOCS = {"/docs", "/redoc"}


async def add_security_headers(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    response = await call_next(request)
    path = request.url.path
    headers = response.headers
    headers["X-Content-Type-Options"] = "nosniff"
    headers["X-Frame-Options"] = "DENY"  # nobody can embed the login page
    headers["Referrer-Policy"] = "no-referrer"
    if path not in API_DOCS:
        headers["Content-Security-Policy"] = CONTENT_SECURITY_POLICY
    # Built assets have a hash in their name, so they never change. Everything else may be private.
    built_asset = path.startswith("/assets/") and response.status_code == 200
    headers["Cache-Control"] = "public, max-age=31536000, immutable" if built_asset else "no-store"
    return response
