# HANDOVER: Full Stack User Authentication System
**Audience:** a Claude Code session plus the developer pairing with it.
**Deadline:** submission tomorrow. **Build budget:** about 8 hours today.
**Status of this document:** every decision below is LOCKED. Do not re-open a decision unless it conflicts with the assignment PDF. If it does, stop and ask the human (see §0.3).

---

## 0. How to use this document

### 0.1 Reading order for Claude Code
1. Read this whole file once.
2. If `docs/ASSIGNMENT.pdf` exists, read it. It is the original brief, and it wins over this file on any conflict.
3. Create `CLAUDE.md` in the repo root from §15, word for word.
4. Execute the phases in §12 **one at a time**, following the phase protocol in §0.2.

### 0.2 Phase protocol (every phase)
1. Re-read the phase's tasks and acceptance criteria (AC) in §12.
2. Implement in small steps. Run `make lint` and `make test` often.
3. Cover every edge case in §9 that is tagged with this phase. List the IDs you covered in your summary.
4. When the AC pass, **STOP**. Post a summary that contains:
   - what changed
   - the decisions made inside the phase
   - anything deferred
   - the exact commit message you propose
5. Wait for the human to review and say "commit".
6. Append 3–5 "why" bullets for this phase to `docs/NOTES.md`. The developer uses these to prepare for the walkthrough.

### 0.3 Stop and ask the human when
- This document conflicts with the PDF.
- You want a dependency that is not in §5.
- The AC still fail after two focused attempts.
- A step would delete files, rewrite git history, or change any LOCKED decision in §3.
- The phase is running more than 30 minutes over its time box. Propose a cut from §12.3.

### 0.4 Context
- This is a take-home test for a **Mid-Level Full Stack Developer** (3–5 years of experience).
- A 30-minute code walkthrough follows, including a **live code change**.
- The developer must be able to explain every line. Prefer clear code over clever code.

---

## 1. Mission and evaluation

Build a full stack user authentication system with:
- **Frontend:** Next.js (TypeScript)
- **Backend:** FastAPI (Python)
- **Database:** PostgreSQL

The reviewers value **clean, well-structured code over feature count**. They explicitly penalise over-engineering and auth libraries that do the work for you.

**Reviewer rubric (from the PDF):**

| Category | Weight | What they check |
|---|---|---|
| Security | 25% | Hashed passwords, correct token storage, refresh-token invalidation, no committed secrets, no sensitive data in responses |
| Code quality and structure | 25% | Layered architecture, naming, no dead code, DRY, readable, not over-engineered |
| API design | 20% | Verbs, status codes, consistent response shape, validation, frontend-friendly error messages |
| Frontend integration | 15% | Protected routes work, transparent token refresh, error states shown, nothing sensitive in localStorage |
| Testing | 10% | At least 3 meaningful tests of real auth scenarios |
| README and setup | 5% | Reviewer can run it locally in under 10 minutes |

---

## 2. Requirements (condensed from the PDF; IDs are used throughout)

### 2.1 Mandatory functional requirements
| ID | Requirement |
|---|---|
| R1 | Registration with name, email and password. Email must be unique. Password hashed with bcrypt or argon2, never stored in plain text. |
| R2 | Login with email and password. Returns a JWT access token and a refresh token. |
| R3 | Refresh endpoint issues a new access token from a valid refresh token without logging in again. |
| R4 | Logout invalidates the refresh token, so refresh fails afterwards. |
| R5 | At least two frontend pages that require login. Unauthenticated users are redirected to `/login`. |
| R6 | Protected profile page showing the user's name, email and account creation date. |

### 2.2 Bonus requirements (all in scope)
| ID | Requirement |
|---|---|
| B1 | Password reset: forgot password → email link (mocked or logged) → reset page. |
| B2 | Roles: at least `admin` and `user`. Admins can see a user list page; regular users cannot. |
| B3 | Rate limiting: protect login against brute force by limiting failed attempts per IP or email. |
| B4 | Email verification: a mocked link after registration. Unverified accounts get limited access. |

### 2.3 Technical requirements
| ID | Requirement |
|---|---|
| F1 | Next.js (App Router or Pages Router; be ready to justify the choice). |
| F2 | TypeScript. |
| F3 | JWT stored securely: httpOnly cookies preferred over localStorage. |
| F4 | Form library or controlled components with validation for login and registration. |
| F5 | Loading states and friendly error messages (e.g. "Invalid email or password"). |
| F6 | Routes protected by middleware or a layout guard. |
| F7 | Global state management with **Zustand**. |
| K1 | REST API with clear, consistent endpoint naming and HTTP status codes. |
| K2 | Access token lifetime 15 minutes; refresh token lifetime 7 days. |
| K3 | Refresh tokens stored in the database, not purely stateless. |
| K4 | All inputs validated, with clear error messages. |
| K5 | Correct status codes: 200, 201, 400, 401, 403, 409, 422, 500. |
| K6 | Layered structure (Clean Architecture preferred). |
| K7 | Swagger / OpenAPI spec (auto-generated is fine). |
| D1 | PostgreSQL with a migration file or schema SQL. |
| D2 | At minimum a `users` table and a `refresh_tokens` table. |
| D3 | ORM (SQLAlchemy). |
| D4 | `created_at` and `updated_at` on **all** tables. |
| Q1 | GitHub repository. |
| Q2 | README: how to run locally, environment variables, decisions made and why. |
| Q3 | `.env.example`; never commit real credentials. |
| Q4 | At least 3 backend unit or integration tests. |
| Q5 | Linting: ESLint and ruff. |
| Q6 | Docker Compose (bonus). |
| X1 | **Do not** use NextAuth or any library that implements auth for you. |

---

## 3. Locked decisions

| # | Topic | Decision |
|---|---|---|
| D-01 | Repo | Monorepo: `apps/api` (FastAPI) and `apps/web` (Next.js), with a root `docker-compose.yml` and `Makefile`. **No Turborepo or Nx.** |
| D-02 | Router | Next.js **App Router**. |
| D-03 | API path | **Same-origin proxy through Next.js rewrites.** The browser calls `/api/v1/*` on `:3000`; Next forwards to FastAPI. Cookies are first-party. |
| D-04 | Token transport | Tokens travel **only** in httpOnly cookies via `Set-Cookie`. JSON bodies never contain tokens. This satisfies R2 ("returns tokens"); explain it in ADR-001. |
| D-05 | Refresh tokens | Opaque random string, stored as a SHA-256 hash. **Rotated on every refresh, with reuse detection** and a 10-second race grace window. |
| D-06 | Sessions | A `sessions` table groups a token family. The access JWT carries `sid`; every authenticated request checks that the session is still active. |
| D-07 | Route guard | **Both:** Next.js `proxy.ts` (server-side, optimistic, uses a hint cookie) **and** a client layout guard. |
| D-08 | Password hashing | **Argon2id** via `argon2-cffi`. |
| D-09 | Password rule | 8–72 characters, at least one letter and one number. The same rule is enforced in Zod and Pydantic. |
| D-10 | Rate limiting | Stored in Postgres (`login_attempts` table). Counts **failed** attempts per email and per IP. No Redis. |
| D-11 | Unverified users | May log in and see the profile and sessions pages, with a banner and a Resend button. **Dashboard and admin endpoints return 403 `EMAIL_NOT_VERIFIED`.** |
| D-12 | Email | An `EmailSender` interface with `ConsoleEmailSender` and `SmtpEmailSender`. Docker uses **Mailpit** (inbox UI at `:8025`). A real SMTP provider (e.g. AWS SES SMTP) is configuration only, never required. |
| D-13 | Admin creation | CLI command `create-admin` reading `ADMIN_*` env vars. **Never seed credentials in a migration.** |
| D-14 | Errors | RFC 9457 Problem Details with a machine-readable `code`. |
| D-15 | Database access | Sync SQLAlchemy 2 + psycopg 3. UUID primary keys. |
| D-16 | UI | Tailwind + shadcn/ui. Basic and clean. |
| D-17 | Initiative extra | Active sessions page, "log out other devices" and "log out all devices". |
| D-18 | Quality extras | GitHub Actions CI, Vitest, pre-commit hooks, gitleaks in CI. |
| D-19 | Data fetching | **All API calls happen client-side** through `lib/api-client.ts`. Server components do not call the API. `proxy.ts` is the only server-side auth logic. |
| D-20 | Deployment | Out of scope for the main build. Stretch goal only (§12.4). |

---

## 4. Out of scope (do not build)

- OAuth or social login, 2FA, magic links
- Redis, Celery or any queue, microservices
- Profile editing, account deletion, admin editing of users
- i18n, dark mode, animations
- Server-side rendering of user data
- Playwright or E2E browser automation
- Rate limiting on registration
- Generic repository base classes, DI containers, a frontend "domain/usecases" layer

---

## 5. Stack and approved dependencies

Use the latest stable versions at install time and commit the lockfiles (`uv.lock`, `package-lock.json`). Pin runtimes:
- Python **3.12** (`.python-version`)
- Node **24 LTS** (`.nvmrc`)
- npm for the web app

**API runtime dependencies:** `fastapi`, `uvicorn[standard]`, `sqlalchemy>=2`, `psycopg[binary]>=3`, `alembic`, `pydantic>=2`, `pydantic-settings`, `email-validator`, `pyjwt`, `argon2-cffi`

**API dev dependencies:** `pytest`, `httpx`, `time-machine`, `ruff`

**Web dependencies:**
- `next`, `react`, `react-dom`, `zustand`, `react-hook-form`, `zod`, `@hookform/resolvers`, `sonner`
- shadcn/ui and whatever it installs (`@radix-ui/*`, `class-variance-authority`, `clsx`, `tailwind-merge`, `lucide-react`)

**Web dev dependencies:** `typescript`, `tailwindcss`, `eslint`, `eslint-config-next`, `prettier`, `vitest`, `@vitejs/plugin-react`, `jsdom`, `@testing-library/react`, `@testing-library/jest-dom`

**Forbidden:** `next-auth`/`@auth/*`, `fastapi-users`, `passlib`, `python-jose`, `axios`, any ORM other than SQLAlchemy.

---

## 6. Repository layout

```
.
├── apps/
│   ├── api/
│   │   ├── app/
│   │   │   ├── main.py                 # create_app(): middleware, routers, exception handlers
│   │   │   ├── cli.py                  # python -m app.cli create-admin
│   │   │   ├── core/
│   │   │   │   ├── config.py           # Settings (pydantic-settings), fail-fast validation
│   │   │   │   ├── security.py         # argon2, dummy hash, JWT, token gen + sha256
│   │   │   │   ├── cookies.py          # set_auth_cookies / clear_auth_cookies
│   │   │   │   ├── errors.py           # AppError hierarchy + RFC 9457 handlers
│   │   │   │   ├── logging.py          # formatter with request_id, mask_email()
│   │   │   │   └── middleware.py       # request-id, access log, origin check, security headers
│   │   │   ├── db/
│   │   │   │   ├── base.py             # DeclarativeBase + TimestampMixin
│   │   │   │   └── session.py          # engine, SessionLocal, get_db
│   │   │   ├── models/                 # user.py, session.py, refresh_token.py, email_token.py, login_attempt.py
│   │   │   ├── schemas/                # auth.py, user.py, session.py, dashboard.py, admin.py, common.py
│   │   │   ├── repositories/           # users.py, sessions.py, refresh_tokens.py, email_tokens.py, login_attempts.py
│   │   │   ├── services/
│   │   │   │   ├── auth_service.py     # register, login, refresh, logout
│   │   │   │   ├── email_flows.py      # verify, resend, forgot, reset
│   │   │   │   ├── session_service.py  # list/revoke sessions
│   │   │   │   ├── user_service.py     # me, dashboard, admin list
│   │   │   │   ├── rate_limiter.py     # login attempt checks
│   │   │   │   └── email/              # sender.py (Protocol), console.py, smtp.py, templates.py
│   │   │   └── api/
│   │   │       ├── deps.py             # get_current_auth, require_verified, require_role
│   │   │       └── routes/             # auth.py, users.py, dashboard.py, sessions.py, admin.py, health.py
│   │   ├── alembic/  alembic.ini
│   │   ├── tests/                      # conftest.py + test_*.py
│   │   ├── pyproject.toml  uv.lock  .python-version  Dockerfile
│   └── web/
│       ├── src/
│       │   ├── app/
│       │   │   ├── layout.tsx  page.tsx (redirects to /dashboard)  not-found.tsx
│       │   │   ├── (auth)/login/page.tsx  (auth)/register/page.tsx
│       │   │   ├── (public)/forgot-password/page.tsx  reset-password/page.tsx  verify-email/page.tsx
│       │   │   └── (protected)/layout.tsx  dashboard/  profile/  settings/sessions/  admin/users/
│       │   ├── proxy.ts                # Next >=16; name it middleware.ts on Next 15
│       │   ├── components/ui/ (shadcn)  components/auth/  components/layout/
│       │   ├── lib/api-client.ts  problem.ts  validation.ts  safe-redirect.ts  format.ts  types.ts
│       │   └── stores/auth-store.ts
│       ├── vitest.config.ts  next.config.ts  .nvmrc  Dockerfile
├── docs/  HANDOVER.md  api-contract.md  NOTES.md  schema.sql  adr/
├── scripts/  setup-env.sh  init-test-db.sql
├── .github/workflows/ci.yml
├── .pre-commit-config.yaml  docker-compose.yml  Makefile  .env.example  .gitignore  .editorconfig  README.md  CLAUDE.md
```

`docs/ASSIGNMENT.pdf` is listed in `.gitignore`. **Never commit the employer's brief.**

---

## 7. Backend specification

### 7.1 Configuration (`core/config.py`)

All settings live in one `Settings(BaseSettings)` object and are read from env or `.env`.

| Variable | Dev default | Rule |
|---|---|---|
| `APP_ENV` | `development` | `development`, `test` or `production` |
| `DATABASE_URL` | `postgresql+psycopg://auth:auth@localhost:5433/auth` | required |
| `TEST_DATABASE_URL` | `postgresql+psycopg://auth:auth@localhost:5433/auth_test` | tests only |
| `JWT_SECRET` | (generated by `make setup`) | **at least 32 characters, else refuse to start** |
| `JWT_ALGORITHM` | `HS256` | only HS256 is allowed |
| `ACCESS_TOKEN_TTL_MINUTES` | `15` | |
| `REFRESH_TOKEN_TTL_DAYS` | `7` | |
| `SESSION_MAX_AGE_DAYS` | `30` | absolute cap on a session's lifetime |
| `REFRESH_REUSE_GRACE_SECONDS` | `10` | |
| `COOKIE_SECURE` | `false` | must be `true` when `APP_ENV=production` |
| `FRONTEND_URL` | `http://localhost:3000` | used to build email links |
| `ALLOWED_ORIGINS` | `http://localhost:3000,http://localhost:8000` | used for the Origin check and CORS (Swagger) |
| `EMAIL_BACKEND` | `console` (local), `smtp` (Docker) | |
| `SMTP_HOST` / `SMTP_PORT` | `mailpit` / `1025` | |
| `SMTP_USERNAME` / `SMTP_PASSWORD` / `SMTP_STARTTLS` | empty / empty / `false` | set these to use AWS SES SMTP or similar |
| `EMAIL_FROM` | `Auth App <no-reply@auth.local>` | |
| `EMAIL_VERIFICATION_TTL_HOURS` | `24` | |
| `PASSWORD_RESET_TTL_MINUTES` | `30` | |
| `EMAIL_RESEND_COOLDOWN_SECONDS` | `60` | |
| `LOGIN_MAX_FAILURES_PER_EMAIL` | `5` | |
| `LOGIN_MAX_FAILURES_PER_IP` | `20` | |
| `LOGIN_WINDOW_MINUTES` | `15` | |
| `ADMIN_NAME` / `ADMIN_EMAIL` / `ADMIN_PASSWORD` | placeholders | used only by the CLI |
| `LOG_LEVEL` | `INFO` | |
| `FORWARDED_ALLOW_IPS` | `*` (dev only) | passed to uvicorn |

**Production validation:** when `APP_ENV=production`, refuse to start if:
- `COOKIE_SECURE` is false
- `JWT_SECRET` contains `change-me`
- `EMAIL_BACKEND` is `console`

### 7.2 Layering rules (enforced in review)

| Layer | Allowed | Not allowed |
|---|---|---|
| `api/routes` | Parse the request, call **one** service function, return a `response_model`, set or clear cookies | SQLAlchemy, business rules |
| `services` | Business rules, transactions (`db.commit()`), raise `AppError` | FastAPI or Starlette imports, HTTP status codes |
| `repositories` | `select`, `insert`, `update`; return models | `commit`, business rules |
| `models` | Columns, relationships, the mixin | Logic |
| `core/errors.py` | Map `AppError` → status + problem body | — |

Services receive a `Session` and plain values, and return models or dataclasses.

### 7.3 Data model

**Shared mixin**

`TimestampMixin` provides:
- `created_at timestamptz NOT NULL server_default now()`
- `updated_at timestamptz NOT NULL server_default now(), onupdate=func.now()`

Every model uses it, and there is a test that asserts this for every table.

**`users`**

| Column | Type | Notes |
|---|---|---|
| `id` | uuid PK | default uuid4 |
| `name` | varchar(100) not null | trimmed |
| `email` | varchar(255) not null **unique** | stored trimmed and lower-cased |
| `password_hash` | varchar(255) not null | Argon2id |
| `role` | enum `user_role` (`user`, `admin`) not null, default `user` | |
| `email_verified_at` | timestamptz null | |

**`sessions`**

| Column | Type | Notes |
|---|---|---|
| `id` | uuid PK | appears in the JWT as `sid` |
| `user_id` | uuid FK → `users.id` ON DELETE CASCADE, indexed | |
| `user_agent` | varchar(255) null | truncated to fit |
| `ip_address` | varchar(45) null | |
| `last_used_at` | timestamptz not null | |
| `expires_at` | timestamptz not null | `created_at + SESSION_MAX_AGE_DAYS` |
| `revoked_at` | timestamptz null | |
| `revoked_reason` | varchar(32) null | `logout`, `logout_others`, `revoked_by_user`, `reuse_detected`, `password_reset` |

**`refresh_tokens`**

| Column | Type | Notes |
|---|---|---|
| `id` | uuid PK | |
| `user_id` | uuid FK CASCADE, indexed | |
| `session_id` | uuid FK → `sessions.id` CASCADE, indexed | |
| `token_hash` | char(64) **unique** | SHA-256 hex |
| `expires_at` | timestamptz not null | `min(now + 7 days, session.expires_at)` |
| `rotated_at` | timestamptz null | |
| `revoked_at` | timestamptz null | |

**`email_tokens`**

| Column | Type | Notes |
|---|---|---|
| `id` | uuid PK | |
| `user_id` | uuid FK CASCADE | |
| `purpose` | enum `email_token_purpose` (`email_verification`, `password_reset`) | |
| `token_hash` | char(64) unique | |
| `expires_at` | timestamptz not null | |
| `used_at` | timestamptz null | |

Index on (`user_id`, `purpose`).

**`login_attempts`**

| Column | Type | Notes |
|---|---|---|
| `id` | bigint identity PK | |
| `email` | varchar(255) not null | normalised; also recorded for unknown emails |
| `ip_address` | varchar(45) null | |
| `succeeded` | boolean not null | |

Indexes on (`email`, `created_at`) and (`ip_address`, `created_at`).

**Alembic notes**
- One initial migration per table group is fine.
- Alembic does **not** drop Postgres enum types on downgrade by itself. Add explicit `DROP TYPE` statements in `downgrade()`.
- `upgrade head` followed by `downgrade base` must both run cleanly; this is tested.
- `make schema` writes `alembic upgrade head --sql` output to `docs/schema.sql`.

### 7.4 Security primitives (`core/security.py`)

- **`hash_password(pw)`, `verify_password(hash, pw)`, `needs_rehash(hash)`:** use `argon2.PasswordHasher` with its default (RFC 9106) parameters.
- **`DUMMY_HASH`:** computed once at import time. On login for an unknown email, verify against it so response times match.
- **`create_access_token(user_id, session_id)`:**
  - Claims: `sub` (string), `sid` (string), `type="access"`, `jti` (uuid4 hex), `iat`, `exp = now + ACCESS_TOKEN_TTL_MINUTES`.
- **`decode_access_token(token)`:**
  - `jwt.decode(..., algorithms=["HS256"], options={"require": ["exp","iat","sub","sid","type"]}, leeway=10)`.
  - Check that `type == "access"`.
  - Raise `TokenExpired` or `TokenInvalid`.
- **`generate_opaque_token()`:** `secrets.token_urlsafe(32)`.
- **`hash_token(token)`:** `hashlib.sha256(token.encode()).hexdigest()`.

### 7.5 Cookies (`core/cookies.py`)

| Cookie | Value | httpOnly | SameSite | Path | Max-Age |
|---|---|---|---|---|---|
| `access_token` | JWT | yes | `lax` | `/` | `ACCESS_TOKEN_TTL_MINUTES*60` |
| `refresh_token` | opaque token | yes | `strict` | `/api/v1/auth` | seconds until the refresh token expires |
| `session_hint` | `"1"` | yes | `lax` | `/` | same as `refresh_token` |

- `secure` is set to `settings.COOKIE_SECURE`.
- **No `Domain` attribute** (host-only cookies).
- `clear_auth_cookies(response)` deletes all three, using the **same path** each was set with.
- `session_hint` is only a routing hint for `proxy.ts`. **The API never reads it.**
- Auth responses carry `Cache-Control: no-store`.

### 7.6 Flows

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

### 7.7 Rate limiting (`services/rate_limiter.py`)

The window is `now - LOGIN_WINDOW_MINUTES`.

- **Email limit:**
  - Count failures for this email inside the window **that happened after the email's most recent success**.
  - If the count is at least `LOGIN_MAX_FAILURES_PER_EMAIL` → limited.
- **IP limit:**
  - Count failures from this IP inside the window.
  - If the count is at least `LOGIN_MAX_FAILURES_PER_IP` → limited.
- **`Retry-After`:** seconds until the oldest counted failure leaves the window (minimum 1).
- Unknown emails are counted exactly like known ones.
- **Client IP:** `request.client.host`. Uvicorn runs with `--proxy-headers` so the real client IP behind the Next proxy is used (verified in Phase 4).

### 7.8 Email (`services/email/`)

- **Interface:** `class EmailSender(Protocol): def send(self, to: str, subject: str, text: str, html: str) -> None`.
- **`ConsoleEmailSender`:** logs `"[email] to=<masked> subject=... link=..."`. The full link appears **only** when `APP_ENV != production`.
- **`SmtpEmailSender`:** uses `smtplib.SMTP` with optional STARTTLS and login. If sending fails, log an ERROR line and fall back to console output. **Never raise** to the request.
- **Factory:** `get_email_sender(settings)` picks the sender from `EMAIL_BACKEND`.
- **Templates:** plain text plus minimal inline HTML.
- **Links:**
  - `{FRONTEND_URL}/verify-email?token=...`
  - `{FRONTEND_URL}/reset-password?token=...`
- Emails are always sent through `BackgroundTasks`.

### 7.9 Errors (`core/errors.py`)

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

### 7.10 Middleware (in this order)

1. **Request ID:** use the incoming `X-Request-ID` if present and valid (≤64 characters), otherwise generate one. Store it in a contextvar and echo it in the response header.
2. **Access log:** one line per request with method, path, status, duration and request_id.
   - Never log bodies, cookies or the `Authorization` header.
   - Use `mask_email()` wherever an email must appear: `j***@example.com`.
3. **Origin check:** on POST, PUT, PATCH and DELETE, if an `Origin` header is present and not in `ALLOWED_ORIGINS` → 403 `ORIGIN_NOT_ALLOWED`. Requests without an `Origin` header (curl, tests) are allowed.
4. **Security headers:**
   - `X-Content-Type-Options: nosniff`
   - `X-Frame-Options: DENY`
   - `Referrer-Policy: no-referrer`
5. **CORS:** `allow_origins=ALLOWED_ORIGINS`, `allow_credentials=True`. Only needed for Swagger and tooling, because the browser app is same-origin.

### 7.11 OpenAPI

- **Metadata:** title, version `1.0.0`, and a description explaining the cookie auth and how to use Swagger "Try it out": call `/auth/login` first; the cookies are then sent automatically because Swagger is same-origin.
- **Tags:** `auth`, `users`, `dashboard`, `sessions`, `admin`, `health`.
- Every route declares a `response_model` and its error `responses={401: ..., 409: ...}` using a shared `ProblemDetail` schema.
- Request schemas include examples.

### 7.12 CLI (`app/cli.py`)

Usage: `python -m app.cli create-admin [--reset-password]`

- Reads `ADMIN_NAME`, `ADMIN_EMAIL` and `ADMIN_PASSWORD`, and validates them with the same rules as registration.
- **Idempotent:**
  - Creates the admin if missing, with `role=admin` and `email_verified_at=now`.
  - If the user exists, ensures `role=admin` and verified.
  - Changes the password only when `--reset-password` is passed.
- Prints `Admin ready: j***@example.com` and never prints the password.

---

## 8. Frontend specification

### 8.1 `next.config.ts`

- **Rewrites:** `{ source: "/api/v1/:path*", destination: \`${process.env.API_INTERNAL_URL}/api/v1/:path*\` }`.
  - Rewrites are resolved at **build time** for `next start`, so Docker passes `API_INTERNAL_URL` as a build arg.
- **Headers** on all routes:
  - `X-Frame-Options: DENY`
  - `X-Content-Type-Options: nosniff`
  - `Referrer-Policy: strict-origin-when-cross-origin`
  - a basic `Content-Security-Policy` that allows `'self'`, plus the inline styles and scripts Next needs in development
- `output: "standalone"` for the Docker image.

### 8.2 `proxy.ts` (server-side, optimistic)

Check the installed Next version: on Next 16+ the file is `proxy.ts`; on Next 15 it is `middleware.ts`.

The matcher excludes `/api`, `/_next` and static files.

| Path prefix | Rule |
|---|---|
| `/dashboard`, `/profile`, `/settings`, `/admin` | No `session_hint` cookie → redirect to `/login?next=<pathname+search>` |
| `/login`, `/register` | `session_hint` present → redirect to `/dashboard` |
| `/forgot-password`, `/reset-password`, `/verify-email`, `/` | Always allowed |

This is a UX optimisation, **not** a security boundary. The API enforces all access.

### 8.3 API client (`lib/api-client.ts`)

- **`apiFetch<T>(path, init)`:**
  - Relative URL `/api/v1${path}`, `credentials: "include"`, JSON headers.
  - Parses errors into `ApiError { status, code, detail, fieldErrors, retryAfter }` (`lib/problem.ts`).
  - A network failure becomes `ApiError { status: 0, code: "NETWORK_ERROR" }`.
- **Refresh logic:**
  1. A 401 from a path that does **not** start with `/auth/` → call `refreshOnce()` → retry the original request **once**.
  2. `refreshOnce()` keeps **one shared in-flight promise per tab**. Across tabs, the work is wrapped in `navigator.locks.request("auth-refresh", ...)` when that API exists.
  3. If refresh returns 401 `REFRESH_TOKEN_STALE` → retry the original request without refreshing again.
  4. Any other refresh failure:
     - call `onSessionExpired()`, which clears the store, posts `"logout"` on `BroadcastChannel("auth")` and redirects with `router.replace("/login?next=" + current)`
     - throw
- No refresh is ever attempted for `/auth/login`, `/auth/refresh`, `/auth/logout` or `/auth/register`.
- **Typed wrappers:** `authApi.login/register/logout/forgot/reset/verify/resend`, `usersApi.me`, `dashboardApi.get`, `sessionsApi.list/revoke/revokeOthers`, `adminApi.listUsers`.
- Types live in `lib/types.ts`, hand-written to match `docs/api-contract.md`.

### 8.4 Zustand store (`stores/auth-store.ts`)

- **State:** `{ user: User | null, status: "idle" | "loading" | "authenticated" | "unauthenticated" }`.
- **Actions:**
  - `bootstrap()`: calls `GET /users/me` once, de-duplicating concurrent calls with an in-flight promise.
  - `login(creds)`
  - `logout()`: API call, then `clear()`, then broadcast.
  - `setUser(u)`
  - `clear()`
- **Never** stores tokens. No `persist` middleware.
- `AuthBroadcastListener` (mounted in the root layout) listens on `BroadcastChannel("auth")`. On `"logout"` it clears the store and redirects to `/login`.

### 8.5 Pages

| Route | Content and behaviour |
|---|---|
| `/login` | Email and password fields; links to Register and Forgot. On success → `safeRedirect(next) ?? "/dashboard"`. 401 → "Invalid email or password". 429 → "Too many attempts. Try again in N minutes." (from `retryAfter`). |
| `/register` | Name, email, password, confirm password. On success → toast "Account created. Check your email to verify." → `/login`. 409 → field error on email. |
| `/forgot-password` | Email field. Always shows the generic success message after submit. |
| `/reset-password?token=` | Read the token, then **immediately** `history.replaceState` to strip it from the URL. New password + confirm. On success → toast → `/login`. 400 → message with a link to request a new email. |
| `/verify-email?token=` | Read and strip the token; POST it **once** (guarded with `useRef`). Shows verifying → success, already verified, or error. On error: a Resend button if logged in, otherwise a link to login. If logged in, update the store user on success. |
| `(protected)/layout.tsx` | Calls `bootstrap()`. Shows a full-page skeleton until resolved. `unauthenticated` → redirect to `/login?next=`. Renders the nav (Dashboard, Profile, Sessions, plus **Admin** only for admins), the user menu with Logout, and the **unverified banner** with a Resend button (shows a cooldown message on 429). |
| `/dashboard` | Cards: member since, verification status, active sessions, previous login. A 403 `EMAIL_NOT_VERIFIED` response renders a "Verify your email to unlock the dashboard" panel with Resend. |
| `/profile` | Name, email, role badge, account created date (formatted with `Intl.DateTimeFormat` in the user's locale), verification status. |
| `/settings/sessions` | Table of device (user agent shortened), IP, created, last active, and a "This device" badge. Revoke buttons. "Log out other devices" and "Log out all devices" (with confirmation). Empty state. |
| `/admin/users` | Client check: non-admins see the 403 component. Paginated table (name, email, role, verified, created). Previous/Next buttons and "Page X of Y". Empty state. |

### 8.6 Forms and validation (`lib/validation.ts`)

- `passwordSchema`: `z.string().min(8).max(72).regex(/[A-Za-z]/).regex(/\d/)`, with friendly messages.
- `emailSchema`: trimmed, lower-cased, valid email.
- `nameSchema`: trimmed, 1–100 characters.
- Confirm-password fields use `.refine` on the form schema.
- Use react-hook-form + `zodResolver` with shadcn `Form` components.
- Server `fieldErrors` are mapped onto fields with `setError`; everything else goes to a `toast.error(detail)`.
- Submit buttons are disabled with a spinner while pending. Inputs keep their values after an error.

### 8.7 Shared helpers

- **`safe-redirect.ts`:** returns the path only if it starts with `/`, does not start with `//`, and contains no `\` or scheme. Otherwise returns `null`.
- **`format.ts`:** date formatter and user-agent shortener.

---

## 9. Edge-case register

✓ = automated test required. M = manual E2E check. Phase = where it is handled.

| ID | Edge case | Handling | Phase | Test |
|---|---|---|---|---|
| E01 | Email case or whitespace duplicates | Normalise before storing and querying | 2 | ✓ |
| E02 | Concurrent duplicate registration | Catch `IntegrityError` → 409 | 2 | ✓ |
| E03 | Mass assignment (`role` in body) | `extra="forbid"` → 422 | 2 | ✓ |
| E04 | Whitespace-only or overly long name | Validator → 422 | 2 | ✓ |
| E05 | Password trimming | Never trim passwords | 2 | — |
| E06 | Hash or tokens leaking in responses | `UserOut` only; test asserts their absence | 2 | ✓ |
| E07 | User enumeration via login message or timing | Identical 401; dummy hash | 2 | ✓ |
| E08 | Brute force on one email | Failures since last success, within window → 429 | 3 | ✓ |
| E09 | Correct password while locked out | Still 429 | 3 | ✓ |
| E10 | Many failures from one IP | 429 | 3 | ✓ |
| E11 | Every request shows the proxy's IP | `--proxy-headers`; verify `X-Forwarded-For` | 4 | M |
| E12 | Expired access token | 401 `TOKEN_EXPIRED` → silent refresh | 2/4 | ✓ |
| E13 | Tampered JWT or `alg: none` | Pinned algorithm, required claims | 2 | ✓ |
| E14 | Revoked session with an unexpired access token | `sid` check → 401 | 2 | ✓ |
| E15 | Replay of a rotated refresh token | Revoke the session; `REUSED` | 2 | ✓ |
| E16 | Concurrent refresh race | Single-flight + Web Locks + grace window → `STALE` | 2/4 | ✓ + Vitest |
| E17 | Refresh after logout | 401 | 2 | ✓ |
| E18 | Session past its absolute cap | 401 | 2 | ✓ |
| E19 | Logout without cookies | 204, cookies cleared | 2 | ✓ |
| E20 | Missing or short `JWT_SECRET` | Refuse to start | 1 | ✓ |
| E21 | `Secure` cookies on http localhost | `COOKIE_SECURE=false` in dev | 1 | — |
| E22 | Password reset with other sessions active | Revoke all sessions | 3 | ✓ |
| E23 | Hard reload with a valid refresh token but expired access token | Hint cookie lets the page load → bootstrap refreshes | 4 | M |
| E24 | Hint cookie exists but the session is dead | Refresh fails → API clears cookies → redirect | 4 | M |
| E25 | Open redirect through `?next=` | `safeRedirect` | 4 | Vitest |
| E26 | Logout in one of several tabs | BroadcastChannel | 4 | M |
| E27 | Back button after logout | Store cleared → guard redirects | 5 | M |
| E28 | Double submit | Button disabled while pending | 5 | — |
| E29 | 500 or network failure | Generic toast, inputs kept | 4/5 | Vitest |
| E30 | Strict Mode runs the verify effect twice | `useRef` guard | 5 | M |
| E31 | Email scanners prefetch links | The link opens a page; state only changes via POST | 3/5 | — |
| E32 | Tokens leaking via URL or Referer | Strip with `replaceState` + Referrer-Policy | 5 | M |
| E33 | Forgot-password for an unknown email | Same 202; background send; silent cooldown | 3 | ✓ |
| E34 | Several reset or verification requests | New token deletes older unused ones | 3 | ✓ |
| E35 | Expired or used email token | 400 `TOKEN_INVALID_OR_EXPIRED` | 3 | ✓ |
| E36 | Verify link clicked again | 200 `already_verified` | 3 | ✓ |
| E37 | Resend spam | 60-s cooldown → 429 | 3 | ✓ |
| E38 | Reset on an unverified account | Mark the email verified | 3 | ✓ |
| E39 | Non-admin calls the admin API | 403 | 3 | ✓ |
| E40 | Role changes while logged in | Role read from the database per request | 3 | ✓ |
| E41 | Pagination bounds | 422; empty page still returns `total` | 3 | ✓ |
| E42 | Unverified user calls the dashboard API | 403 `EMAIL_NOT_VERIFIED` | 3 | ✓ |
| E43 | Cross-site POST (CSRF) | SameSite + Origin check → 403 | 1 | ✓ |
| E44 | API starts before the database | Healthcheck + `depends_on` | 0/6 | M |
| E45 | Rewrites baked in at build time | Docker build arg | 6 | M |
| E46 | Port 5432 taken on the host | Map the database to 5433 | 0 | — |
| E47 | Time zones | `timestamptz` UTC; local formatting | 1/5 | — |
| E48 | Unhandled error | 500 problem body + `request_id`, no trace | 1 | ✓ |
| E49 | PII or secrets in logs | `mask_email`; never log bodies or cookies | 1 | Review |
| E50 | Downgrading migrations | Explicit enum drops; up/down test | 1 | ✓ |

---

## 10. Testing specification

### 10.1 Backend harness

- **Test database:** `auth_test`, created by `scripts/init-test-db.sql`, which the db container runs on first start.
- **`conftest.py`:**
  - Session-scoped fixture: run `alembic upgrade head` against `TEST_DATABASE_URL` once.
  - Per-test: connection → outer transaction → `Session(bind=conn, join_transaction_mode="create_savepoint")`; roll back after each test.
  - Override `get_db`. Use FastAPI's `TestClient` (httpx).
- **Fixtures:**
  - `client`
  - `user_factory(verified=True, role="user", password=...)`
  - `login(client, user)`: performs a real login, so the client's cookie jar holds the cookies
  - `email_outbox`: an in-memory `EmailSender` override that captures sent emails, so tests can extract links
- **Time travel:** use `time_machine` for expiry tests. Never `sleep`.

### 10.2 Required backend tests (file → test names)

**`test_register.py`**
- `test_register_returns_201_and_never_exposes_password_hash`
- `test_register_duplicate_email_is_case_insensitive_409`
- `test_register_rejects_weak_password_422`
- `test_register_rejects_unknown_fields_422`
- `test_register_sends_verification_email`

**`test_login.py`**
- `test_login_sets_httponly_cookies_with_expected_attributes`
- `test_login_wrong_password_and_unknown_email_return_identical_401`
- `test_login_rate_limit_returns_429_with_retry_after`
- `test_login_locked_out_even_with_correct_password`

**`test_tokens.py`**
- `test_me_without_cookie_401`
- `test_expired_access_token_401_token_expired`
- `test_tampered_jwt_401`
- `test_refresh_rotates_token_and_old_token_is_rejected`
- `test_refresh_token_reuse_revokes_session`
- `test_refresh_within_grace_window_returns_stale_without_revoking`
- `test_session_absolute_expiry_rejects_refresh`

**`test_logout.py`**
- `test_logout_then_refresh_401`
- `test_logout_without_cookies_is_idempotent_204`

**`test_email_flows.py`**
- `test_unverified_user_gets_403_on_dashboard`
- `test_verify_email_marks_verified_and_is_idempotent`
- `test_resend_verification_cooldown_429`
- `test_forgot_password_same_response_for_unknown_email`
- `test_reset_password_changes_password_and_revokes_all_sessions`
- `test_reset_token_single_use_and_expiry_400`

**`test_admin.py`**
- `test_admin_list_forbidden_for_regular_user_403`
- `test_admin_list_paginates_and_validates_bounds`
- `test_role_change_takes_effect_without_relogin`

**`test_sessions.py`**
- `test_list_sessions_marks_current`
- `test_revoke_other_sessions_invalidates_other_device_immediately`

**`test_platform.py`**
- `test_healthz_ok`
- `test_all_tables_have_timestamps`
- `test_settings_reject_short_jwt_secret`
- `test_disallowed_origin_post_403`
- `test_unhandled_error_returns_problem_json_500`
- `test_migrations_downgrade_and_upgrade_cleanly`

If you are short on time, the **must-keep** set is:
- `register_duplicate_409`
- `login_identical_401`
- `refresh_rotates`
- `refresh_reuse`
- `logout_then_refresh_401`
- `rate_limit_429`
- `admin_403`
- `unverified_403`
- `reset_revokes_sessions`
- `all_tables_have_timestamps`

### 10.3 Frontend tests (Vitest, jsdom, mocked `fetch`)

- `api-client`: two concurrent 401s trigger exactly one refresh call, and both requests are retried.
- `api-client`: a failed refresh calls `onSessionExpired` once.
- `api-client`: `REFRESH_TOKEN_STALE` retries without a second refresh.
- `api-client`: no refresh is attempted on a 401 from `/auth/login`.
- `safe-redirect`: rejects `//evil.com`, `https://evil.com` and `/\\evil`; accepts `/profile?x=1`.
- `validation`: the password rules; the confirm-password mismatch message.
- `problem`: maps problem details to `fieldErrors` and `retryAfter`.

---

## 11. Tooling

### 11.1 `docker-compose.yml`

| Service | Configuration |
|---|---|
| `db` | `postgres:17-alpine`. Env from `.env`. Port `5433:5432`. Volume `pgdata`. Mounts `scripts/init-test-db.sql` into `/docker-entrypoint-initdb.d/`. Healthcheck: `pg_isready`. |
| `mailpit` | `axllent/mailpit`. Port `8025:8025` (UI). SMTP on 1025, internal only. |
| `api` | Built from `apps/api`. `env_file: .env`. Overrides: `DATABASE_URL` → host `db`, `EMAIL_BACKEND=smtp`, `SMTP_HOST=mailpit`. Command: `sh -c "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips=${FORWARDED_ALLOW_IPS:-*}"`. Port `8000:8000`. Healthcheck: `/healthz`. `depends_on: db (service_healthy)`. |
| `web` | Built from `apps/web` with build arg `API_INTERNAL_URL=http://api:8000`. Port `3000:3000`. `depends_on: api (service_healthy)`. |

Do **not** add the obsolete `version:` key.

**Dockerfiles**
- **API:** `python:3.12-slim`; `uv` copied from `ghcr.io/astral-sh/uv`; `uv sync --frozen --no-dev`; runs as a non-root user.
- **Web:** multi-stage (deps → build → `node:24-alpine` runner using the standalone output); runs as a non-root user.

### 11.2 `.env.example` (root, used by Compose and local runs)

Contains every variable from §7.1 with **placeholder or dev-only values**, `JWT_SECRET=change-me-run-make-setup`, plus `POSTGRES_USER=auth`, `POSTGRES_PASSWORD=auth`, `POSTGRES_DB=auth`, `API_INTERNAL_URL=http://localhost:8000`. Comments explain each group.

### 11.3 `Makefile` (plus `scripts/setup-env.sh`)

| Target | Does |
|---|---|
| `setup` | Copies `.env.example` → `.env` if missing and swaps in a JWT secret from `openssl rand -hex 32`. Must be portable: **do not use `sed -i`** (it differs between macOS and Linux). |
| `up` / `down` / `logs` | `docker compose up --build -d` / `down` / `logs -f` |
| `migrate` / `revision m=` | Alembic inside the api container |
| `seed-admin` | `docker compose exec api python -m app.cli create-admin` |
| `schema` | Writes `docs/schema.sql` |
| `test` / `test-api` / `test-web` | pytest (needs the db up) / vitest |
| `lint` / `format` | ruff check + format check + eslint + `tsc --noEmit` / ruff format + prettier |

### 11.4 Lint configuration

- **ruff (`pyproject.toml`):** `line-length = 100`; `select = ["E","F","I","B","UP","S","SIM","RUF"]`; allow `S101` (assert) in `tests/`.
- **ESLint:** `next/core-web-vitals` + `next/typescript`. `tsconfig` uses `"strict": true`.
- **Prettier:** defaults.

### 11.5 CI (`.github/workflows/ci.yml`)

Runs on push and pull request, with three jobs:
- **`api`:** Postgres 17 service container → `uv sync` → `ruff check` → `ruff format --check` → `pytest -q`. Env: `TEST_DATABASE_URL`, a CI-only `JWT_SECRET` 32+ characters long, `APP_ENV=test`.
- **`web`:** Node 24 → `npm ci` → `eslint` → `tsc --noEmit` → `vitest run` → `next build` (with `API_INTERNAL_URL=http://localhost:8000`).
- **`secrets`:** `gitleaks/gitleaks-action`.

### 11.6 `.pre-commit-config.yaml`

- **Hooks:** `ruff` (with `--fix`), `ruff-format`, `end-of-file-fixer`, `trailing-whitespace`, `check-added-large-files`, `detect-private-key`, `check-merge-conflict`.
- **Local hook:** `npx --prefix apps/web eslint` on staged `apps/web/**/*.{ts,tsx}`.

### 11.7 `.gitignore` must include

- Node: `node_modules`, `.next`, `out`
- Python: `.venv`, `__pycache__`, `.pytest_cache`, `.ruff_cache`, `*.pyc`
- Env files: `.env` and `.env.*`, but **not** `.env.example`
- `coverage`, `.DS_Store`, `docs/ASSIGNMENT.pdf`

---

## 12. Execution plan

### 12.1 Phases (times are from the start of the day, T+0)

**Phase 0 — Scaffold + contract (T+0:00 → 0:45)**

*Tasks*
- Root files: `.gitignore`, `.editorconfig`, `.env.example`, `Makefile`, `scripts/*`, `docker-compose.yml` (db and mailpit only at this point), `.pre-commit-config.yaml`, CI skeleton.
- `apps/api`: `uv init`, dependencies, ruff configuration, an empty `app/main.py` with `/healthz` returning ok.
- `apps/web`: `create-next-app` (TypeScript, App Router, Tailwind, ESLint, `src/`, npm); `shadcn init`; add `button input label form card table badge alert skeleton dropdown-menu sonner`; Vitest config.
- `docs/api-contract.md`, copied from §7.6, §7.9 and §7.11.
- `CLAUDE.md` from §15. `docs/NOTES.md` from §17.

*Acceptance criteria*
- `make setup && docker compose up -d db mailpit` → both services healthy.
- `make lint` passes.
- `pre-commit run --all-files` passes.

*Commit:* `chore: scaffold monorepo, tooling, CI and API contract`

**Phase 1 — API foundation (T+0:45 → 1:30)**

*Tasks*
- Settings with validation.
- DB session; `Base` + `TimestampMixin`; all five models.
- Alembic setup and initial migration(s), including enum drops on downgrade.
- `errors.py` (handlers + `ProblemDetail` schema); `logging.py`; middleware stack (§7.10).
- Real `/healthz`; OpenAPI metadata.
- Test harness (§10.1); `test_platform.py`.

*Acceptance criteria*
- `alembic upgrade head` and `downgrade base` both work.
- `/docs` renders.
- An unknown route returns problem JSON.
- `test_platform.py` passes.

*Commit:* `feat(api): settings, models, migrations, error handling, middleware`

**Phase 2 — Core auth (T+1:30 → 3:00)**

*Tasks*
- `security.py`, `cookies.py`.
- Repositories for users, sessions and refresh tokens.
- `auth_service`: register, login (no rate limiting yet), refresh, logout.
- `deps.get_current_auth`.
- Routes for auth and users/me.
- Tests: `test_register`, `test_login` (minus rate-limit tests), `test_tokens`, `test_logout`.

*Acceptance criteria*
- All of the above tests pass.
- The README's curl sequence (register → login → me → refresh → logout → refresh 401) works.

*Commit:* `feat(api): register, login, refresh rotation with reuse detection, logout`

**Phase 3 — Bonuses + sessions (T+3:00 → 4:30)**

*Tasks*
- Rate limiter, wired into login.
- `require_verified`, `require_role`.
- `/dashboard` and `/admin/users`.
- Email senders and templates; email flows (verify, resend, forgot, reset).
- Session service and routes.
- `cli create-admin`.
- `make schema` → commit `docs/schema.sql`.
- Remaining tests.

*Acceptance criteria*
- The full backend suite passes.
- Emails are visible in Mailpit when the api runs in Compose.
- `make seed-admin` works twice in a row (idempotent).

*Commit:* `feat(api): rate limiting, RBAC, email verification, password reset, sessions`

**⛳ Checkpoint at T+4:30:** if you are more than 30 minutes behind, apply cut #2 from §12.3 now.

**Phase 4 — Web foundation (T+4:30 → 5:15)**

*Tasks*
1. **Spike (15 minutes, do this first).** With the api running and `next dev` proxying, confirm:
   - **multiple `Set-Cookie` headers** survive the rewrite
   - the API logs the **browser's IP** (that is, `X-Forwarded-For` is forwarded and honoured)

   If either fails, replace the rewrites with a Route Handler proxy at `src/app/api/v1/[...path]/route.ts` that forwards the method, body, cookies and `X-Forwarded-For`, and returns every `Set-Cookie`. Record the outcome in ADR-003.
2. `next.config` headers; `proxy.ts`.
3. `lib/*`, the store and the broadcast listener; `(protected)/layout.tsx` guard with skeleton; `(auth)` and `(public)` layouts.
4. Vitest tests (§10.3).

*Acceptance criteria*
- Logged out, visiting `/dashboard` redirects server-side to `/login?next=%2Fdashboard`.
- Vitest passes.

*Commit:* `feat(web): API client with silent refresh, auth store, route guards`

**Phase 5 — Pages (T+5:15 → 6:45)**

*Tasks*
- All pages in §8.5, with forms per §8.6.
- Nav, user menu, unverified banner, 403 component.
- Loading, empty and error states; toasts.

*Acceptance criteria*
- Manual checklist §14.2 steps 1–11 pass in the browser.
- `make lint` passes.

*Commit:* `feat(web): auth pages, dashboard, profile, sessions and admin users`

**Phase 6 — Integration + hardening (T+6:45 → 7:30)**

*Tasks*
- From a **fresh clone**: `make setup && make up && make seed-admin`, timed.
- Run the full manual checklist against Docker (not dev servers).
- In devtools, verify the cookie attributes and that localStorage is empty.
- Re-check E11 in Docker.
- Fix whatever breaks.

*Acceptance criteria*
- Clean-clone setup takes under 10 minutes.
- CI is green on GitHub.

*Commit:* `fix: integration hardening`

**Phase 7 — Docs + submission (T+7:30 → 8:15)**

*Tasks*
- README (§13.1), ADRs (§13.2), Swagger screenshot (`docs/img/`).
- Final review against the Definition of Done (§14).
- Tag `v1.0.0`.

*Acceptance criteria*
- Every item in §14 is checked.

*Commit:* `docs: README, ADRs, trade-offs and walkthrough notes`

### 12.2 Commit conventions

- Conventional Commits, one or more per phase.
- The commit body lists the edge-case IDs covered.
- Any new dependency gets a one-line justification in the body.

### 12.3 Cut order if behind schedule (cut #1 first)

1. Deployment stretch
2. Sessions **UI** (keep the API and its tests; list the UI under "Next steps")
3. Vitest tests beyond the first three
4. Web Locks (keep single-flight within a tab)
5. Mailpit (keep the console sender)
6. Frontend CSP header

**Never cut:**
- R1–R6
- The must-keep tests (§10.2)
- README quick start, `.env.example`, migrations, linting

### 12.4 Stretch: deployment (only if 1.5+ hours remain)

- **Web:** Vercel, with `API_INTERNAL_URL` set to the public API URL.
- **API:** Render or Railway (about 1 hour), or AWS App Runner (2.5–3 hours).
- **Database:** Neon, Render Postgres or RDS.
- **API settings:** `APP_ENV=production`, `COOKIE_SECURE=true`, `ALLOWED_ORIGINS=<vercel url>`, a real SMTP provider, and `FORWARDED_ALLOW_IPS` set to the host's proxy.

Cookies stay first-party because the browser only talks to the Vercel origin. Add the live URLs at the top of the README.

---

## 13. Documentation specification

### 13.1 README sections

1. **Title + one-paragraph overview.** Feature list with ✅ mandatory and ⭐ bonus marked separately.
2. **Quick start:**
   ```
   make setup
   make up
   make seed-admin
   ```
   Then open:
   - App: `:3000`
   - Swagger: `:8000/docs`
   - Mailbox: `:8025`
3. **Running without Docker:** local Postgres, then `uv run`, `npm run dev`.
4. **Environment variables table** (from §7.1), plus `API_INTERNAL_URL`.
5. **Architecture:** the request-path diagram, layering rules and a folder map.
6. **Security model:**
   - the cookie table
   - the refresh rotation and reuse detection steps
   - CSRF defences
   - user-enumeration defences
7. **API overview:**
   - the endpoint table
   - the error format
   - a note that 429 and 204 are used even though the PDF's status list omits them, with the reason
   - how to use Swagger with cookies
8. **Decisions:** links to ADRs 001–009.
9. **Testing:** how to run the tests, and what is covered (list by scenario).
10. **Trade-offs and next steps:**
    - Postgres-based rate limiting → Redis at scale
    - HS256 → RS256/JWKS for multiple services
    - a session lookup on each request (the cost of instant revocation)
    - `BackgroundTasks` email → outbox table + worker
    - sync SQLAlchemy
    - 409 on registration reveals existing accounts (the PDF requires it)
    - trusting `X-Forwarded-For` in local Docker
    - no 2FA, no lockout notification emails, no E2E browser tests
11. **"Try it" checklist:** the steps from §14.2.

**No "production-ready" claims.** Use factual language only.

### 13.2 ADRs (`docs/adr/NNN-title.md`: Context, Decision, Consequences, ≤15 lines each)

| ADR | Decision |
|---|---|
| 001 | Tokens live only in httpOnly cookies. JSON bodies carry the user and expiry, never tokens. This removes XSS token theft, and still satisfies "returns tokens" through `Set-Cookie`. |
| 002 | Opaque refresh tokens, stored hashed, rotated on every use with reuse detection. Session families allow precise revocation. The grace window handles multi-tab races. |
| 003 | Same-origin proxy (rewrites, or the route-handler fallback from the Phase 4 spike) keeps cookies first-party in every deployment and lets `proxy.ts` see them. |
| 004 | App Router: route groups for auth/protected layouts, colocated loading and error UI, the `proxy.ts` guard, the current recommended router. |
| 005 | Rate limiting in Postgres: counts *failed* attempts per email and IP, survives restarts and multiple workers, no new infrastructure. Redis is the path at scale. |
| 006 | Argon2id over bcrypt: memory-hard and the current OWASP first choice. 72-character limit kept as a DoS guard and for parity with the frontend rule. |
| 007 | RFC 9457 errors with a stable `code` field, so the frontend branches on codes rather than message strings. |
| 008 | `EmailSender` interface: console and SMTP adapters; Mailpit for local development; AWS SES or another provider through SMTP configuration with no code change. |
| 009 | Unverified users: profile and sessions only; dashboard and admin return 403. Demonstrates enforced "limited access" without blocking the core flows. |

---

## 14. Definition of Done

### 14.1 Checklist

- [ ] R1–R6 work end to end in Docker.
- [ ] B1–B4 work end to end in Docker.
- [ ] No token appears in any JSON body, in localStorage, sessionStorage, or the Zustand store. Checked in devtools.
- [ ] All three cookies have the attributes in §7.5.
- [ ] Every table has `created_at` and `updated_at`. `docs/schema.sql` is committed.
- [ ] Every error response is RFC 9457 with a `code`. No stack traces leak.
- [ ] Swagger shows every endpoint with response models and error responses.
- [ ] Backend tests pass (at least the must-keep set). Vitest passes. CI is green, including gitleaks.
- [ ] `ruff`, `eslint` and `tsc` are clean. No unused code. No `console.log` or `print` left behind.
- [ ] No real secrets in git (`git log -p | grep -i secret` reviewed). `.env` is not tracked. `ASSIGNMENT.pdf` is not tracked.
- [ ] Clean clone → running app in under 10 minutes, timed.
- [ ] The README covers every item in §13.1. The ADRs exist.
- [ ] `docs/NOTES.md` has "why" notes for every phase.

### 14.2 Manual E2E checklist (also goes into the README's "Try it" section)

1. Register a user. Confirm the verification email appears in Mailpit.
2. Log in before verifying. Profile works; the dashboard shows the "verify your email" panel; the banner is visible.
3. Click the verification link. The dashboard unlocks. Clicking the link again says "already verified".
4. In devtools: the three cookies are httpOnly; localStorage is empty.
5. Delete the `access_token` cookie and navigate. The page loads without redirecting (silent refresh).
6. Log out, then try `/dashboard`. You are redirected to `/login?next=/dashboard`. Logging in returns you to the dashboard.
7. Enter a wrong password 6 times. The 6th attempt shows the 429 message with a wait time.
8. Log in from a second browser, then use "Log out other devices". The second browser is sent to `/login` on its next action.
9. Run forgot password → reset from the email. Old sessions are invalidated. Log in with the new password.
10. Run `make seed-admin` and log in as admin. The Admin nav link appears; the user list paginates. A regular user visiting `/admin/users` sees 403.
11. Open two tabs and log out in one. The other tab goes to `/login`.

---

## 15. `CLAUDE.md` (create in the repo root, word for word)

```markdown
# Working rules — Auth System take-home

## Sources of truth
docs/ASSIGNMENT.pdf (untracked, wins on conflict) → docs/HANDOVER.md → docs/api-contract.md

## Hard rules
- No auth libraries (NextAuth/Auth.js/Clerk/fastapi-users/passlib/python-jose). Hand-built flows only.
- Never put tokens in JSON bodies, localStorage, sessionStorage, or Zustand.
- Never log passwords, tokens, token hashes, cookies, request bodies, or unmasked emails.
- No hard-coded secrets; all config via app/core/config.py Settings.
- Routes: parse → one service call → response_model. No SQLAlchemy in routes. No FastAPI imports in services. Repositories never commit.
- Errors: raise AppError subclasses; core/errors.py renders RFC 9457 with a `code`.
- Every endpoint: response_model + documented error responses + tests.
- Every schema change: Alembic migration (explicit enum drops on downgrade); every model uses TimestampMixin.
- Frontend: all API calls via lib/api-client.ts; no server-component data fetching; forms use react-hook-form + zod from lib/validation.ts.
- Simplicity: no DI containers, no generic repositories, no domain/usecase layers, no abstraction without 2 real implementations (EmailSender is the only one).
- Only dependencies listed in HANDOVER §5. Anything else → ask the human.

## Phase protocol
Follow HANDOVER §0.2 exactly: implement one phase → `make lint test` → STOP with summary + proposed commit message → wait for "commit" → update docs/NOTES.md.

## Commands
make setup | up | down | logs | migrate | revision m="msg" | seed-admin | schema | test | test-api | test-web | lint | format
```

---

## 16. Prompts

**Kickoff (first message to Claude Code):**
> Read `docs/HANDOVER.md` fully, and `docs/ASSIGNMENT.pdf` if it is present. Before writing any code, list:
> 1. any conflicts between the handover and the PDF
> 2. any ambiguities you need resolved
> 3. the Next.js version you will install, and whether the guard file is `proxy.ts` or `middleware.ts`
>
> Then create `CLAUDE.md` from §15 and execute **Phase 0** only, following the phase protocol in §0.2.

**Each subsequent phase:**
> Execute **Phase N** from `docs/HANDOVER.md` §12.1. Handle every §9 edge case tagged with this phase, and list their IDs. Run `make lint` and `make test`. Stop at the acceptance criteria with a summary, the deferred items, and a proposed commit message.

**Final review (after Phase 7):**
> Review the entire repository against `docs/HANDOVER.md` §14 and the PDF's evaluation table, as a strict reviewer would. Report any failures with file paths, plus dead code, inconsistencies between the README and the code, and any place where code contradicts the layering rules. Do not change anything until I approve.

---

## 17. `docs/NOTES.md` template (filled in by the developer for the walkthrough)

```markdown
# Walkthrough notes

## Phase N — <name>
- Why: …
- Trade-off: …
- If asked "what would you change": …

## Likely questions (answer in your own words)
1. Why cookies instead of localStorage, and why aren't tokens in the JSON body?
2. Walk through refresh rotation and reuse detection. Why the 10-second grace window?
3. Why proxy the API through Next.js?
4. App Router vs Pages Router?
5. Two tabs refresh at the same time — what happens?
6. How does "log out all devices" take effect immediately?
7. How would you scale rate limiting?
8. How do the tests isolate the database?
9. What would you do with another week?

## Rehearsed live changes (do each once before the interview)
1. Access token TTL → 5 min (config + test assertion)
2. Add `phone` to the profile (model → Alembic revision → schema → zod → form → profile page)
3. Add a `manager` role that can view the user list (enum migration → require_role → nav)
4. Lower the login failure limit to 3 (config; show the test)
5. Add a new protected page (folder in (protected)/ + prefix in proxy.ts)
```
