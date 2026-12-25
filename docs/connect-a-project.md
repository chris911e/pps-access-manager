# Connect a project

What happens behind the scenes is explained in [Login flow](login-flow.md).

This is the standard OAuth 2.0 authorization code flow with PKCE, so ordinary OAuth libraries work.
Add the project's callback address in the dashboard under **Projects**, and copy its client ID.
Then configure the library in the project's **backend**:

| Setting           | Value                                                                   |
| ----------------- | ----------------------------------------------------------------------- |
| Client ID         | from the dashboard                                                      |
| Client secret     | none (client authentication method `none`)                              |
| Authorization URL | `https://auth.example.com/auth/authorize`                               |
| Token URL         | `https://auth.example.com/auth/token`                                   |
| User info URL     | `https://auth.example.com/users/me` (`id`, `username`, `email`, `role`) |
| PKCE              | required, method `S256`                                                 |

This is plain OAuth, not OpenID Connect: there is no ID token and no discovery document, so choose
"OAuth 2.0" rather than "OIDC" where a library offers both.

## Example with FastAPI and Authlib

Needs `authlib`, `httpx` and `itsdangerous`.

```python
import os

from authlib.integrations.starlette_client import OAuth
from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from starlette.middleware.sessions import SessionMiddleware

AUTH = "http://localhost:8000"

app = FastAPI()
app.add_middleware(
    SessionMiddleware,
    secret_key=os.environ["SESSION_SECRET"],
    session_cookie="myproject_session",  # not "session": localhost shares cookies between ports
    https_only=False,  # True in production
)
oauth = OAuth()
oauth.register(
    "pps",
    client_id=os.environ["PPS_CLIENT_ID"],
    authorize_url=f"{AUTH}/auth/authorize",
    access_token_url=f"{AUTH}/auth/token",
    client_kwargs={"code_challenge_method": "S256", "token_endpoint_auth_method": "none"},
)


@app.get("/login")
async def login(request: Request):
    return await oauth.pps.authorize_redirect(request, "http://localhost:3000/callback")


@app.get("/callback")
async def callback(request: Request):
    token = await oauth.pps.authorize_access_token(request)
    user = (await oauth.pps.get(f"{AUTH}/users/me", token=token)).json()
    request.session["user"] = {"id": user["id"], "username": user["username"]}
    return RedirectResponse("/")
```

## Good to know

- Add `prompt=create` to the authorization URL to open the registration page instead of the login page.
- Keep the refresh token on the server, or throw it away if you only need to know who the user is.
- Refer to users by `id` in your own database. Username and email can change.
- Blocking a user here does not end a session your project has already started. Keep your sessions
  short, or ask `/users/me` again from time to time.
- Deleting a project stops new logins and token renewals for it.
- Don't share `JWT_SECRET` with projects to let them check tokens themselves: whoever has it can
  create tokens for others.

## When it doesn't work

| What you see                             | Usual reason                                                                      |
| ---------------------------------------- | --------------------------------------------------------------------------------- |
| "This project is not known here"         | The client ID is wrong, or the project was deleted                                |
| "This redirect address is not allowed"   | The address differs from the dashboard, for example by a final `/`                |
| `error=invalid_request` at your callback | PKCE is off, or not set to `S256`                                                 |
| `error=unsupported_response_type`        | The library is not using the code flow (`response_type=code`)                     |
| `invalid_grant` when swapping the code   | The code was already used, or is over 60 seconds old                              |
| `invalid_grant` when renewing            | The login has ended, or `client_id` was not sent along                            |
| `state` mismatch in your library         | The project's session cookie got lost, often because of a name clash on localhost |
