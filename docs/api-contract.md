# API contract

The agreement between `apps/api` and `apps/web`. Copied from `docs/HANDOVER.md` §7.6 (flows), §7.9 (errors) and §7.11 (OpenAPI).
Cookie names and attributes are defined in HANDOVER §7.5. The frontend's types in `apps/web/src/lib/types.ts` are hand-written to match this file.

## Endpoint index

All paths are under `/api/v1` except `/healthz`. JSON is snake_case. Tokens travel only in httpOnly cookies, never in a body.

| Method | Path | Requires | Success |
|---|---|---|---|
| POST | `/auth/register` | — | 201 `UserOut` |
| POST | `/auth/login` | — | 200 `{user, access_expires_at}` + auth cookies |
| POST | `/auth/refresh` | `refresh_token` cookie | 200 `{access_expires_at}` + rotated cookies |
| POST | `/auth/logout` | — | 204, cookies cleared |
| POST | `/auth/verify-email` | — | 200 `{user, already_verified}` |
| POST | `/auth/verify-email/resend` | login | 202 |
| POST | `/auth/password/forgot` | — | 202 (always) |
| POST | `/auth/password/reset` | — | 204 |
| GET | `/users/me` | login | 200 `UserOut` |
| GET | `/dashboard` | login + verified | 200 |
| GET | `/sessions` | login | 200 list |
| DELETE | `/sessions/{id}` | login | 204 |
| DELETE | `/sessions` | login | 204 |
| GET | `/admin/users?page=&page_size=` | login + verified + admin | 200 `{items, total, page, page_size}` |
| GET | `/healthz` | — | 200, or 503 when the database is down |

## Flows

All emails are normalised: `.strip().lower()`. Passwords are **never** trimmed.

**Register — `POST /api/v1/auth/register`**
- **Body:** `{name, email, password}` with `extra="forbid"`.
  - `name`: trimmed, 1–100 characters, not whitespace-only.
  - `password`: follows D-09.
1. If the email already exists → `ConflictError(EMAIL_ALREADY_REGISTERED)`. Also catch `IntegrityError` → same error, which covers the race where two requests register at once.
2. Insert the user and create a verification token.
3. Send the verification email via `BackgroundTasks`.
4. Return **201** `UserOut`. **No cookies.** There is no auto-login; the frontend redirects to `/login`.

**Login — `POST /api/v1/auth/login`**
- **Body:** `{email, password}`.
1. **Rate-limit check (§7.7).** If limited → 429 `TOO_MANY_ATTEMPTS` with `Retry-After`. Do not record a new attempt while limited.
2. Load the user. Verify the password, or verify against `DUMMY_HASH` if the user doesn't exist.
3. **On failure:** record a failed attempt, then return 401 `INVALID_CREDENTIALS` with detail "Invalid email or password."
4. **On success:**
   1. Record a successful attempt.
   2. Re-hash the password if `needs_rehash`.
   3. Create a session using the request's user agent and client IP.
   4. Create a refresh token.
   5. Mint an access token.
   6. Set all three cookies.
   7. Return 200 `{user: UserOut, access_expires_at}`.

**Refresh — `POST /api/v1/auth/refresh`**
1. No `refresh_token` cookie → 401 `REFRESH_TOKEN_INVALID`, and clear the cookies.
2. Run `SELECT ... FOR UPDATE` on the token row by hash, joined with its session. Not found → 401 `REFRESH_TOKEN_INVALID` and clear the cookies.
3. If `rotated_at` or `revoked_at` is set:
   - `rotated_at` within `REFRESH_REUSE_GRACE_SECONDS` and no `revoked_at` → 401 `REFRESH_TOKEN_STALE`. **Do not revoke and do not clear cookies.** The browser already holds the newer cookies from the winning request.
   - Otherwise → **reuse detected**:
     - Revoke the session (`reuse_detected`) and every token in it.
     - Log a WARN line containing `user_id`, `session_id` and `request_id`.
     - Return 401 `REFRESH_TOKEN_REUSED` and clear the cookies.
4. If the token is expired, or the session is revoked or past `expires_at` → 401 `REFRESH_TOKEN_INVALID` and clear the cookies.
5. Rotate:
   1. Set `rotated_at = now` on the old token.
   2. Insert a new token with `expires_at = min(now + 7 days, session.expires_at)`.
   3. Set `session.last_used_at = now`.
   4. Mint a new access token, commit, and set the cookies.
   5. Return 200 `{access_expires_at}`.

**Logout — `POST /api/v1/auth/logout`** (idempotent, always 204)
1. If the refresh cookie maps to a token, revoke its session (`logout`) and all of the session's tokens.
2. Otherwise, if a valid access cookie exists, revoke the session named by its `sid`.
3. Always clear the cookies and return **204**.

**Current user dependency — `get_current_auth`** (returns `CurrentAuth(user, session)`)
1. Read the `access_token` cookie. If it is absent → 401 `NOT_AUTHENTICATED`.
2. Decode it. Expired → 401 `TOKEN_EXPIRED`. Invalid → 401 `TOKEN_INVALID`.
3. Load the session by `sid`, joined with its user, where `session.user_id == sub`.
4. If the session is missing, revoked or expired → 401 `SESSION_REVOKED`.

**Other dependencies**
- **`require_verified`:** if `user.email_verified_at` is null → 403 `EMAIL_NOT_VERIFIED`.
- **`require_role(*roles)`:** if the user's role, **read from the database**, is not in `roles` → 403 `FORBIDDEN`.

**Verify email — `POST /api/v1/auth/verify-email`**
- **Body:** `{token}`.
1. Look up a `purpose=email_verification` token by hash. Not found, or expired → 400 `TOKEN_INVALID_OR_EXPIRED`.
2. If `used_at` is set and the user is already verified → 200 `{user, already_verified: true}` (idempotent).
3. Otherwise set `used_at = now` and `email_verified_at = now`, then return 200 `{user, already_verified: false}`.

**Resend verification — `POST /api/v1/auth/verify-email/resend`** (requires login)
1. Already verified → 409 `EMAIL_ALREADY_VERIFIED`.
2. Latest verification token created within the cooldown → 429 `RESEND_COOLDOWN` with `Retry-After`.
3. Otherwise:
   - Delete the user's unused verification tokens.
   - Create a new one and send it in the background.
   - Return **202**.

**Forgot password — `POST /api/v1/auth/password/forgot`**
- **Body:** `{email}`.
- **Always** returns 202 `{"detail": "If an account exists for that email, a reset link has been sent."}`.
- Only if the user exists **and** no reset token was created within the cooldown:
  - Delete the user's unused reset tokens.
  - Create a new one and send it in the background.
- The cooldown is **silent**. Returning 429 here would reveal which emails have accounts.

**Reset password — `POST /api/v1/auth/password/reset`**
- **Body:** `{token, new_password}`.
1. Look up a valid, unused `password_reset` token. Not found → 400 `TOKEN_INVALID_OR_EXPIRED`.
2. Update `password_hash`.
3. Set `used_at`.
4. Set `email_verified_at` if it is null (the link proves the user owns the address).
5. Revoke **all** of the user's sessions (`password_reset`) and their tokens.
6. Delete the user's other reset tokens.
7. Return **204**.

**Me — `GET /api/v1/users/me`**
- Returns 200 `UserOut`.

**Dashboard — `GET /api/v1/dashboard`** (requires login + verified email)
- Returns 200 `{member_since, email_verified_at, active_sessions, previous_login_at}`.
- `previous_login_at` is the second most recent successful `login_attempts` row for the user's email, or null.

**Sessions**
- **`GET /api/v1/sessions`:** returns active sessions (not revoked, not expired), newest `last_used_at` first. Each item: `{id, user_agent, ip_address, created_at, last_used_at, current}`.
- **`DELETE /api/v1/sessions/{id}`:**
  - Session not found, or not owned by the caller → 404 `NOT_FOUND`.
  - Otherwise revoke it (`revoked_by_user`).
  - If it is the caller's current session, also clear the cookies.
  - Return 204.
- **`DELETE /api/v1/sessions`:**
  - Revoke every session **except the current one** (`logout_others`).
  - Return 204.
  - "Log out all devices" in the UI is `DELETE /sessions` followed by `POST /auth/logout`.

**Admin users — `GET /api/v1/admin/users?page=1&page_size=20`** (requires login + verified + admin)
- Validation: `page >= 1`, `1 <= page_size <= 100`; otherwise 422.
- Sort order: `created_at DESC, id`.
- Response: 200 `{items: UserOut[], total, page, page_size}`.
- A page past the last one returns empty `items` with the correct `total`.

**Health — `GET /healthz`**
- Runs `SELECT 1`.
- Returns 200 `{status:"ok", db:"ok"}`, or 503 if the database is unreachable.

**`UserOut` shape** (snake_case JSON everywhere):

```
{id, name, email, role, email_verified: bool, created_at}
```

It never contains `password_hash`, and no response ever contains a token.


## Errors

**Response format**

Content type `application/problem+json`. Body:

```json
{ "type": "about:blank", "title": "Conflict", "status": 409,
  "detail": "An account with this email already exists.",
  "code": "EMAIL_ALREADY_REGISTERED",
  "errors": [{"field": "email", "message": "Already registered"}],
  "request_id": "..." }
```

- `errors` is present only for validation and field errors.
- `RequestValidationError` → 422 `VALIDATION_ERROR`, with `errors[]` built from the Pydantic error `loc` (body prefix stripped) and a readable message.
- Unhandled exceptions → 500 `INTERNAL_ERROR` with a generic `detail`. The traceback is logged with the `request_id` and never returned.
- Returning 404 for unknown routes and 405 for wrong methods also uses this format.

**Codes**

| Code | Status |
|---|---|
| `VALIDATION_ERROR` | 422 |
| `EMAIL_ALREADY_REGISTERED` | 409 |
| `EMAIL_ALREADY_VERIFIED` | 409 |
| `INVALID_CREDENTIALS` | 401 |
| `NOT_AUTHENTICATED` | 401 |
| `TOKEN_EXPIRED` | 401 |
| `TOKEN_INVALID` | 401 |
| `SESSION_REVOKED` | 401 |
| `REFRESH_TOKEN_INVALID` | 401 |
| `REFRESH_TOKEN_STALE` | 401 |
| `REFRESH_TOKEN_REUSED` | 401 |
| `EMAIL_NOT_VERIFIED` | 403 |
| `FORBIDDEN` | 403 |
| `ORIGIN_NOT_ALLOWED` | 403 |
| `NOT_FOUND` | 404 |
| `TOKEN_INVALID_OR_EXPIRED` | 400 |
| `TOO_MANY_ATTEMPTS` | 429 |
| `RESEND_COOLDOWN` | 429 |
| `INTERNAL_ERROR` | 500 |
| `SERVICE_UNAVAILABLE` | 503 |

Note for the README: 429 and 204 are not in the PDF's list of status codes, but they are the correct codes for these cases.

## OpenAPI

- **Metadata:** title, version `1.0.0`, and a description explaining the cookie auth and how to use Swagger "Try it out": call `/auth/login` first; the cookies are then sent automatically because Swagger is same-origin.
- **Tags:** `auth`, `users`, `dashboard`, `sessions`, `admin`, `health`.
- Every route declares a `response_model` and its error `responses={401: ..., 409: ...}` using a shared `ProblemDetail` schema.
- Request schemas include examples.
