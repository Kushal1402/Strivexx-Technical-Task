# Walkthrough notes

## Phase 0 — Scaffold + contract
- Why a plain monorepo + Makefile (no Turborepo/Nx): two apps, one command surface. A reviewer runs `make setup && make up`. Every target delegates to `scripts/tasks.sh`, so the commands live in one place and also run without make (`sh scripts/tasks.sh lint` in Git Bash on Windows).
- Why Postgres on host port 5433, healthchecks and a separate `auth_test` database: 5433 avoids clashing with a locally installed Postgres (E46). Healthchecks let the api wait for a ready database later (E44). The test suite gets its own database, so it never touches dev data.
- Why `make setup` generates the JWT secret: the repo only ever holds placeholders (`.env.example`). Real values live in the untracked `.env`. gitleaks in CI and the `detect-private-key` hook are backstops.
- Why shadcn `Field` + react-hook-form `Controller` instead of shadcn `Form`: shadcn 4 replaced `Form` with `Field`. This is the current documented pattern, and it has no extra context wrapper to explain.
- Trade-off: the pre-commit eslint hook lints the whole web app (a few seconds) instead of only staged files, so ESLint resolves React and the App Router correctly. Next 16's `cacheComponents` is off because server components never fetch data (D-19).
- If asked "what would you change": add Renovate/Dependabot for the pinned versions (Mailpit, CI actions, hooks), and call `make` in CI so the Makefile itself is exercised.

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
