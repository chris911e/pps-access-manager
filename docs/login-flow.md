# Login flow

Projects never see passwords. They send their users here, and get them back with a one-time code that
the project's backend swaps for tokens. This is the OAuth 2.0 authorization code flow with PKCE.

## Logging in to a project

```mermaid
sequenceDiagram
    autonumber
    actor A as Alice's browser
    participant P as Project backend
    participant S as pps-access

    A->>P: Click "Log in"
    Note over P: Creates state and a secret,<br/>remembers both for this visitor
    P-->>A: Redirect to /auth/authorize
    A->>S: client_id, redirect_uri, state,<br/>fingerprint of the secret
    Note over S: Does this address belong<br/>to this project?
    S-->>A: Login page
    A->>S: Username and password
    S-->>A: Session cookie, and redirect to the project
    A->>P: /callback with code and state
    Note over P: Is it the state from step 1?
    P->>S: POST /auth/token with code and secret
    Note over S: Code unused and under 60 seconds old?<br/>Does the secret match the fingerprint?
    S-->>P: Access token and refresh token
    P->>S: GET /users/me with the access token
    S-->>P: ID, username, email, role
    P-->>A: Logged in, with the project's own session
```

An OAuth library in the project does steps 2, 8 and 10, and checks the `state`. See
[Connect a project](connect-a-project.md).

### The values involved

| Value            | Made by    | What it is for                                                        |
| ---------------- | ---------- | --------------------------------------------------------------------- |
| `client_id`      | pps-access | Says which project is asking. Not secret.                             |
| `redirect_uri`   | project    | Where the user returns to. Must be exactly the project's address.     |
| `state`          | project    | Proves that this visitor started this login.                          |
| `code_verifier`  | project    | The secret. Leaves the project's backend only when swapping the code. |
| `code_challenge` | project    | The fingerprint (SHA-256) of the secret. Safe to show.                |
| `code`           | pps-access | One-time slip to swap for tokens. Useless without the secret.         |

## What the login page decides

```mermaid
flowchart TD
    start([Someone opens the login page]) --> asked{Sent here<br/>by a project?}
    asked -- yes --> valid{Client ID and address<br/>belong together?}
    valid -- no --> refused[Error page, no form,<br/>no redirect]
    valid -- yes --> session{Already signed<br/>in here?}
    asked -- no --> session
    session -- no --> form[Log in or register]
    session -- yes --> confirm[Continue, or use<br/>another account]
    form --> where{Sent here<br/>by a project?}
    confirm --> where
    where -- yes --> back([Back to the project, with a code])
    where -- no --> role{Admin?}
    role -- yes --> dashboard([Dashboard])
    role -- no --> stay([Signed in, nothing more to do])
```

Because a login here lasts 12 hours, one login works for all projects: in the next one, the user only
clicks **Continue**.

## Registering

```mermaid
sequenceDiagram
    autonumber
    actor Admin
    participant S as pps-access
    actor Bob

    Admin->>S: New key in the dashboard
    S-->>Admin: Key, shown only this once
    Admin->>Bob: Sends the key privately
    Bob->>S: Key, username, email, password
    alt Key is valid and the name is free
        Note over S: Creates the account and uses up<br/>the key in one step
        S-->>Bob: Account created, signed in
    else Something is wrong
        Note over S: The key stays usable
        S-->>Bob: Error message
    end
```

## Staying logged in

A project that only needs to know who the user is can throw the tokens away after `/users/me` and rely
on its own session. A project that keeps calling this service renews them:

```mermaid
sequenceDiagram
    participant P as Project backend
    participant S as pps-access

    P->>S: GET /users/me
    S-->>P: 401, the access token is older than 15 minutes
    P->>S: POST /auth/token with the refresh token and client_id
    alt Allowed
        S-->>P: New access token and new refresh token
    else Token over 7 days old, password changed,<br/>user blocked, or project deleted
        S-->>P: 400 invalid_grant
        Note over P: Send the user to log in again
    end
```

## Logging out

There are two separate logins, and ending one does not end the other:

- the **project's own session**, which the project ends itself
- the **session here**, which ends with "Sign out" on this service's pages, or after 12 hours
