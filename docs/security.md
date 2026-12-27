# Security

- **Passwords** are hashed with PBKDF2-HMAC-SHA512 (salted, 220,000 rounds). Registration keys,
  session cookies and redirect codes are random; only their SHA-256 hashes are stored.
- **Redirects** go only to exact matches of an address under **Projects**, and never carry a token.
  Addresses need https, except on localhost.
- **Session cookies** are `HttpOnly`, `Secure` and `SameSite=Strict`, and work only together with a
  header that other sites can't send, which prevents cross-site request forgery.
- **Changing a password or deactivating a user** ends all their sessions and tokens immediately.
- **Failed logins:** after 10 in 15 minutes, an account is blocked for that IP address. This is
  counted in memory, per server process. Behind a proxy, set uvicorn's `FORWARDED_ALLOW_IPS` to the
  proxy's address, or all visitors share one IP address.
- **Logs** name accounts and IP addresses, but never contain passwords, keys, tokens, codes or cookies.
  An unknown email in a failed login is left out, because it could be a password typed in the wrong field.
- **Pages** have a strict Content Security Policy and can't be embedded in other sites.

## What happens if something is stolen

| Stolen                     | What the thief can do                                                 | What to do                                    |
| -------------------------- | --------------------------------------------------------------------- | --------------------------------------------- |
| A code from an address     | Nothing without the project's secret                                  | Nothing                                       |
| An access token            | Act as the user for up to 15 minutes                                  | Set a new password for the user               |
| A refresh token            | Act as the user for up to 7 days, and renew it                        | Set a new password for the user               |
| A session cookie           | Act as the user here for up to 12 hours                               | Set a new password for the user               |
| An unused registration key | Create one normal account                                             | Delete the key                                |
| A copy of the database     | See email addresses, and try to guess passwords                  | Have everyone change their password           |
| `JWT_SECRET`               | **Create tokens for anyone whose user ID they know, admins included** | Replace it at once; all tokens become invalid |

A new password ends all of a user's tokens and sessions here. Sessions that projects have started
themselves continue until the project ends them.

## Known limits

- Failed logins are counted per server process and forgotten on restart. For a public service, add
  rate limiting in front of it.
- A used refresh token stays valid until it expires, so a stolen one is not noticed automatically.
- There is no second factor, and users can't reset a forgotten password themselves. An admin sets a new
  one in the dashboard.

## Before going live

- [ ] Serve it over HTTPS only
- [ ] New, random `JWT_SECRET`, different from the one used in development
- [ ] Strong `ADMIN_PASSWORD`. It only counts when the account is first created; after that, change the
      password in the dashboard
- [ ] `COOKIE_SECURE` not set, or `true`
- [ ] No `TEST_USER_EMAIL` and `TEST_USER_PASSWORD`
- [ ] `FORWARDED_ALLOW_IPS` set to the proxy's address
- [ ] PostgreSQL has its own strong password, is not reachable from outside, and is backed up
- [ ] Only real addresses under **Projects**, no localhost
