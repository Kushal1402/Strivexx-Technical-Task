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
