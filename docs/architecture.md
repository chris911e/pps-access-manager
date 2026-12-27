# Architecture

## Overview

```mermaid
flowchart LR
    user([Users])
    admin([Admins])

    subgraph projects [Your projects]
        a[Project A<br/>backend]
        b[Project B<br/>backend]
    end

    subgraph service [pps-access, one address]
        pages[Frontend container<br/>nginx: pages and proxy]
        api[Backend container<br/>FastAPI]
        db[(PostgreSQL)]
    end

    user --> a
    user --> b
    user -- log in --> pages
    admin -- manage --> pages
    a -- OAuth, tokens --> pages
    b -- OAuth, tokens --> pages
    pages -- API requests --> api
    api --> db
```

Pages and API share one address, which keeps the session cookie simple and safe. In the frontend image,
nginx serves the pages and passes API requests on to the backend. Its configuration is
`frontend/nginx.conf.template`.

Without Docker (`make run`), the backend serves the built pages itself.

In development (`make dev`), Vite serves the pages on port 5173 and passes API requests on to the
backend on port 8000, which uses a SQLite file instead of PostgreSQL.

## Backend

Requests go from top to bottom. Endpoints are thin: they check who is asking and hand over to a
module with the actual logic.

```mermaid
flowchart TD
    logs[logs.py<br/>one log line per request]
    headers[headers.py<br/>security headers]

    subgraph routers [routers/ - endpoints]
        r_auth[auth.py<br/>register, session]
        r_oauth[oauth.py<br/>authorize, token]
        r_users[users.py]
        r_keys[keys.py]
        r_projects[projects.py]
        r_pages[pages.py, docs.py]
    end

    deps[dependencies.py<br/>who is logged in, is it an admin]

    subgraph logic [Logic]
        accounts[accounts.py]
        sessions[browser_sessions.py]
        oauth[oauth.py]
        keys[registration_keys.py]
        projects[projects.py]
    end

    subgraph base [Foundations]
        security[security.py<br/>hashing, tokens]
        throttle[throttle.py<br/>failed logins]
        models[models.py<br/>tables]
    end

    logs --> headers --> routers
    routers --> deps
    r_auth --> accounts & sessions & keys
    r_oauth --> oauth & accounts
    r_users --> accounts
    r_keys --> keys
    r_projects --> projects
    accounts --> throttle
    logic --> security & models
```

Input rules, such as the minimum password length, are in `schemas.py`. Settings are in `config.py`.

### Who may call what

```mermaid
flowchart LR
    request([Request]) --> login{Valid login?}
    login -- no --> e401[401]
    login -- yes --> need{Admin<br/>endpoint?}
    need -- no --> ok([Allowed])
    need -- yes --> role{Is an<br/>admin?}
    role -- yes --> ok
    role -- no --> e403[403]
```

A login is valid if the user is active and the request has one of these:

- **A bearer token** that is correctly signed, not expired, and has the user's current `token_version`.
- **The session cookie**, together with the `X-Requested-With` header that only this service's own
  pages can send.

The role is read from the database on every request, so changes apply immediately.

### Startup

1. `database.py` applies missing [migrations](../README.md#changing-the-database).
2. `seed.py` creates the predefined admin, and the test user if configured.
3. The app accepts requests.

## Frontend

TypeScript with Preact, without a router or a state library. `main.tsx` picks the page from the
address, and the dashboard's code is loaded only on `/admin`.

```mermaid
flowchart LR
    main[main.tsx] --> auth[auth/<br/>login, register]
    main -. loaded on /admin .-> admin[admin/<br/>users, keys, projects]
    auth --> components[components/<br/>fields, dialogs]
    admin --> components
    auth --> api[api.ts<br/>all requests]
    admin --> api
```

Hiding something in the frontend is never a protection. The backend checks every request itself.

## Where to change things

| To change                         | Go to                                                          |
| --------------------------------- | -------------------------------------------------------------- |
| Colors and layout                 | `frontend/src/styles.css`, colors at the top                   |
| Email or password rules           | `schemas.py`                                                   |
| How long things last              | settings, see the [README](../README.md#configuration)         |
| Log format                        | `logs.py`                                                      |
| A table                           | `models.py`, then `make migration name="..."`                  |
| Add an admin endpoint             | the matching file in `routers/`; it is protected automatically |
| Add a dashboard tab               | `TABS` in `frontend/src/admin/AdminPage.tsx`                   |
