# Data model

The tables are defined in `backend/src/pps_access_manager/models.py`.

```mermaid
erDiagram
    users ||--o{ browser_sessions : "is signed in with"
    users ||--o{ auth_codes : "is sent back with"
    projects ||--o{ auth_codes : "receives"

    users {
        uuid id PK
        string username UK
        string email UK
        string hashed_password
        bool is_active
        string role "admin or user"
        datetime created_at
        int token_version "goes up to end all logins"
    }
    registration_keys {
        int id PK
        string key_hash UK
        string note "optional"
        datetime created_at
        datetime expires_at
        datetime used_at "empty until used"
    }
    projects {
        uuid id PK "the client ID"
        string name
        string redirect_uri UK
        datetime created_at
    }
    browser_sessions {
        string token_hash PK
        uuid user_id FK
        datetime expires_at
    }
    auth_codes {
        string code_hash PK
        uuid user_id FK
        uuid project_id FK
        string redirect_uri
        string code_challenge
        datetime expires_at
    }
```

- **Registration keys** are not linked to the account they created.
- **Access and refresh tokens** are not stored. They are signed, and carry the user's ID and
  `token_version`. Raising the version in the database makes all earlier tokens invalid.
- **Keys, session cookies and codes** are stored only as SHA-256 hashes, so a copy of the database
  contains nothing to log in with.
- In your own projects, refer to users by `id`. Username and email can change.

## How long things live

| What             | Lifetime   | Ends early when                                               |
| ---------------- | ---------- | ------------------------------------------------------------- |
| Code             | 60 seconds | it is used, or the project is deleted                         |
| Access token     | 15 minutes | password changed, user blocked or deleted                     |
| Refresh token    | 7 days     | same, or the project it was issued to is deleted              |
| Session here     | 12 hours   | the user signs out, password changed, user blocked or deleted |
| Registration key | 7 days     | it is used, or an admin deletes it                            |

## Life of a registration key

```mermaid
stateDiagram-v2
    [*] --> Active: an admin creates it
    Active --> Active: note or expiry edited
    Active --> Used: someone registers
    Active --> Expired: time runs out,<br/>or an admin deletes it
    Used --> [*]
    Expired --> [*]
```

Only active keys can be edited or used, and there is no way back. The entries stay in the database, so
that an ID never refers to a different key later.
