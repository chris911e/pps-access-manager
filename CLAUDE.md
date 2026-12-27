# pps-access-manager

Login service for all of the owner's projects: FastAPI backend, plus a small Preact frontend with login
pages and an admin dashboard. They ship as two Docker images on one origin: nginx in the frontend image
serves the pages and proxies the API. Projects connect with OAuth 2.0 (authorization code + PKCE, no client secrets, not OIDC).

Read only what the task needs:

| Topic                                     | File                        |
| ----------------------------------------- | --------------------------- |
| Setup, endpoint list, settings, file list | `README.md`                 |
| Code structure, where to change what      | `docs/architecture.md`      |
| Tables, lifetimes of tokens and codes     | `docs/data-model.md`        |
| OAuth flow, login page, registration      | `docs/login-flow.md`        |
| Security decisions, known limits          | `docs/security.md`          |
| How other projects connect                | `docs/connect-a-project.md` |

## Commands

```sh
make install     # uv sync + npm ci
make dev         # backend :8000 and Vite :5173, both reload on save
make test        # all tests; needs no .env, database or running server
make lint        # ruff + prettier
make format
make migration name="add something"   # after changing models.py

cd backend && uv run pytest tests/test_oauth.py -k refresh   # some backend tests
cd frontend && npx vitest run tests/auth.test.tsx            # some frontend tests
```

## Backend (`backend/src/pps_access_manager/`)

- `routers/` only check access and hand over. Logic is in the modules next to it: `accounts.py`,
  `registration_keys.py`, `browser_sessions.py`, `projects.py`, `oauth.py`.
- Input rules are in `schemas.py`, settings in `config.py`, tables in `models.py`.
- Use `DbSession`, `CurrentUser`, `CurrentAdmin` and `ClientIp` from `dependencies.py`.
- `/auth/token` answers errors in OAuth format (`OAuthError`); everything else uses `HTTPException`.
- Log events with `logging.getLogger(__name__)` after the commit; `logs.py` adds time, request, IP and
  user. Never log secrets, or what was typed into a failed login. Log free text from users with `%r`.
- Users log in with their email. Only the `password` grant calls that field `username`, as OAuth prescribes.
- Migrations run at app startup. With `make dev` running, a new migration file is applied to
  `backend/auth.db` as soon as it is saved, so finish it first or stop the server.
- SQLite in development, PostgreSQL in production. Code and migrations must work with both; CI tests both.
  Locally: `TEST_POSTGRES_URL=postgresql://... uv run pytest` (empties that database).
- Tests use an in-memory database per test. Helpers such as `register`, `admin_headers` and
  `browser_login` are in `tests/helpers.py`.

## Frontend (`frontend/src/`)

- Preact, TypeScript and Vite only. Keep it light: no router, state library or CSS framework.
- All requests go through `api.ts`, all styles are in `styles.css`.
- A new API path prefix must be added to the proxies in `vite.config.ts` (`make dev`) and
  `frontend/nginx.conf.template` (Docker). Security headers are repeated there too; a backend test compares them.
- Tests replace the backend with `fakeBackend` from `tests/backend.ts`.

## Don't break these

- Redirect only to an exact match of a project's address. For an unknown client or address, show the
  error on the login page and never redirect.
- PKCE (`S256`) is required. Codes work once, for 60 seconds, and belong to one project.
- Tokens never appear in a URL. Keys, session cookies and codes are stored only as hashes.
- Changing a password or deactivating a user must end all logins (`_end_all_logins` in `accounts.py`).
- The session cookie works only with the `X-Requested-With` header. Don't add CORS; it would weaken this.
- The Content Security Policy in `headers.py` is strict: no inline scripts or styles, and no
  external resources. Only `/docs` and `/redoc` are exempt, because they load from a CDN.
- Passwords use PBKDF2-HMAC-SHA512. This is the owner's choice; don't switch to Argon2.
- The email and password rules don't apply to the predefined accounts from `.env`.

## Working here

- The GitHub repo is public. Never commit or print secrets, `backend/.env`, databases or personal data.
- `backend/auth.db` is the owner's development data. Back it up before changing it directly.
- Commit messages: `feat(backend): ...`, `fix:`, `test:`, `build:`, `ci:`, `docs:`, `chore:`.
- Update `README.md` and `docs/` together with the code they describe.
- `.github/workflows/test.yaml` runs lint and tests. `build-and-push.yaml` publishes both images (`-be`, `-fe`) to ghcr.io on
  every push to `main`.
