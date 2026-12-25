# pps-access-manager

Sign-in for all my projects: an auth service with login pages, an admin dashboard and JWTs.
Projects send their users here to log in or register, and get them back signed in.

| Part        | Built with                                                     | What it does                               |
| ----------- | -------------------------------------------------------------- | ------------------------------------------ |
| `backend/`  | FastAPI, SQLAlchemy, Alembic, [uv](https://docs.astral.sh/uv/) | API, database, and serving the built pages |
| `frontend/` | TypeScript, Preact, Vite                                       | `/login`, `/register` and `/admin`         |

Both ship as one container on one origin, so there is nothing to connect or configure between them.

## Quick start

Requires [uv](https://docs.astral.sh/uv/getting-started/installation/) (installs Python itself),
Node.js 26 (or 22.22+, 24.15+), and `make`.

```bash
make install
cp backend/.env.example backend/.env   # then fill in JWT_SECRET, ADMIN_EMAIL and ADMIN_PASSWORD
make run                               # http://localhost:8000
```

Sign in as the admin to get to the dashboard. The API docs are at <http://localhost:8000/docs>.

| Command                     | What it does                                                   |
| --------------------------- | -------------------------------------------------------------- |
| `make dev`                  | Runs both parts with auto-reload. Open <http://localhost:5173> |
| `make run`                  | Builds the frontend and serves everything from port 8000       |
| `make test`                 | Runs all tests                                                 |
| `make lint`                 | Checks style; `make format` fixes it                           |
| `make migration name="..."` | Creates a database migration after a change to `models.py`     |

## Signing users in from another project

This is standard OAuth 2.0 with PKCE. Add the project's callback address in the dashboard under
**Projects**, copy its client ID, and configure an OAuth library in the project's backend.
[Connect a project](docs/connect-a-project.md) has the settings and a complete example.

## Documentation

- [Connect a project](docs/connect-a-project.md): settings, example, common errors
- [Login flow](docs/login-flow.md): what happens, step by step
- [Architecture](docs/architecture.md): how the parts and the code fit together
- [Data model](docs/data-model.md): tables, and how long things live
- [Security](docs/security.md): what protects what, and a checklist for going live

## API

"Admin" and "user" endpoints accept a bearer token or, on this service's own pages, the session
cookie. Details and a way to try everything are in `/docs`.

| Method             | Path                      | Who       | Description                                                                     |
| ------------------ | ------------------------- | --------- | ------------------------------------------------------------------------------- |
| POST               | `/auth/register`          | anyone    | Create an account with a registration key                                       |
| POST               | `/auth/token`             | anyone    | Get tokens; `grant_type` is `authorization_code`, `refresh_token` or `password` |
| GET                | `/auth/authorize`         | anyone    | Where projects send users to log in                                             |
| GET                | `/auth/authorize/target`  | own pages | Check a login request, tell where it leads                                      |
| POST               | `/auth/authorize/approve` | own pages | Get the address that sends the user back, with a code                           |
| POST, DELETE       | `/auth/session`           | own pages | Log in and out with a session cookie                                            |
| GET                | `/users/me`               | user      | The current user                                                                |
| GET                | `/users`                  | admin     | List users; `limit`, `cursor`, `search`, `role`, `is_active`                    |
| POST               | `/users`                  | admin     | Create a user without a registration key                                        |
| GET, PATCH, DELETE | `/users/{id}`             | admin     | Read, change or delete a user                                                   |
| GET                | `/auth/key`               | admin     | List active registration keys                                                   |
| POST               | `/auth/key`               | admin     | Create a key; optional `note` and `expires_in_days`                             |
| PATCH, DELETE      | `/auth/key/{id}`          | admin     | Change or cancel an active key                                                  |
| GET, POST          | `/projects`               | admin     | List or add projects                                                            |
| PATCH, DELETE      | `/projects/{id}`          | admin     | Change or remove a project                                                      |
| GET                | `/health`                 | anyone    | Liveness check                                                                  |

### Rules

- **Username:** 3–16 characters (letters, digits, `_`, `.`, `-`). **Email:** up to 64 characters.
  Both are unique, ignoring case.
- **Password:** 8–256 characters with at least 1 uppercase letter and 1 special character.
- **Registration keys** work once and expire after 7 days by default. A key is shown only when created.
- **Roles** are `admin` and `user`. New registrations are always `user`.
- Admins can't delete, demote or deactivate themselves, so there is always one left. The predefined
  admin (`ADMIN_USERNAME`) can't be renamed, demoted or deleted.
- Accounts created at startup (`ADMIN_*`, `TEST_USER_*`) are exempt from the password rules. If
  deleted, they come back at the next start while their settings are present.

## Configuration

Settings come from environment variables or `backend/.env`.

| Variable                                | Default               | Description                                         |
| --------------------------------------- | --------------------- | --------------------------------------------------- |
| `JWT_SECRET`                            | **required**          | Signing key, at least 32 characters                 |
| `ADMIN_USERNAME`                        | `admin`               | Username of the predefined admin                    |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD`         | unset                 | Set both to create the admin at startup             |
| `TEST_USER_USERNAME`                    | `user`                | Username of an optional test account                |
| `TEST_USER_EMAIL`, `TEST_USER_PASSWORD` | unset                 | Set both to create it. Leave unset in production    |
| `COOKIE_SECURE`                         | `true`                | Set to `false` only for local development over http |
| `DATABASE_URL`                          | `sqlite:///./auth.db` | SQLAlchemy database URL                             |
| `ACCESS_TOKEN_EXPIRE_MINUTES`           | `15`                  | Access token lifetime                               |
| `REFRESH_TOKEN_EXPIRE_DAYS`             | `7`                   | Refresh token lifetime                              |
| `SESSION_EXPIRE_HOURS`                  | `12`                  | How long a login on the pages here lasts            |
| `REGISTRATION_KEY_EXPIRE_DAYS`          | `7`                   | Default lifetime of registration keys               |
| `JWT_ALGORITHM`                         | `HS256`               | JWT signing algorithm                               |
| `FRONTEND_DIR`                          | `frontend/dist`       | Built frontend (set in the image)                   |
| `APP_NAME`                              | `PPS Access Manager`  | Title of the API docs                               |
| `APP_VERSION`                           | `0.1.0`               | Shown in the API docs (set by CI in the image)      |

Generate a secret with `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`.

## Project layout

```
backend/src/pps_access_manager/
├── main.py               # app, middleware, router wiring
├── config.py             # settings
├── models.py             # database tables
├── database.py           # engine, sessions, running migrations at startup
├── migrations/           # Alembic migrations
├── schemas.py            # request and response bodies, input rules
├── dependencies.py       # who is logged in, and are they an admin
├── security.py           # password hashing, random secrets, JWTs
├── accounts.py           # logging in and managing users
├── registration_keys.py  # single-use registration keys
├── browser_sessions.py   # session cookies
├── projects.py           # projects and their callback addresses
├── oauth.py              # signing users in to projects
├── throttle.py           # blocking after failed logins
├── headers.py            # security headers
├── seed.py               # accounts created at startup
└── routers/              # endpoints; thin, the logic is in the modules above
frontend/src/
├── main.tsx              # picks the page from the address
├── api.ts                # typed client for all endpoints
├── auth/                 # login and register pages
├── admin/                # dashboard, loaded only on /admin
├── components/           # form fields, dialogs, logo
└── styles.css            # all styles; colors are at the top
```

### Changing the database

Edit `models.py`, run `make migration name="what changed"`, and check the new file in
`migrations/versions/`. The app applies migrations when it starts. A test fails if a migration is
missing.

## Docker

```bash
docker build -t pps-access-manager .
docker run -p 8000:8000 --env-file backend/.env -v auth-data:/data pps-access-manager
```

The image keeps its SQLite database in `/data/auth.db`; mount a volume there. For more than one
replica, use a database server and add its driver to `backend/`.

If `backend/.env` contains `DATABASE_URL`, remove it for Docker, or the data ends up outside the volume.

## Deployment setup

`.github/workflows/test.yaml` runs the checks. `.github/build-and-push.yaml` builds and pushes the
image, but GitHub only runs it once it is moved to `.github/workflows/`, and it needs a `vX.Y` tag.

### `HELM_DISPATCH_TOKEN` secret

After an image is pushed, the build workflow triggers the helm repo to bump the
image tag. That call needs a token, and **every repository created from this
template needs its own copy of the secret**:

1. Get the token from the cluster (`dev` and `prod`
   namespaces):

2. In the new repository, go to **Settings → Secrets and variables → Actions →
   New repository secret** and add it with the name `HELM_DISPATCH_TOKEN`.

The token is a fine-grained personal access token with access to only
`chris911e/helm` and **Actions: Read and write**.
