#!/bin/sh
# Project task runner. The Makefile targets call this script, so the commands live in one place.
# Without GNU make (for example on Windows with Git Bash), run it directly:
#   sh scripts/tasks.sh <task> [argument]
set -eu

cd "$(dirname "$0")/.."

usage() {
  echo "Usage: sh scripts/tasks.sh <task> [argument]"
  echo "Tasks: setup up down logs migrate revision seed-admin schema test test-api test-web lint format"
}

lint() {
  (cd apps/api && uv run ruff check . && uv run ruff format --check .)
  (cd apps/web && npm run lint && npm run typecheck)
}

format() {
  (cd apps/api && uv run ruff format .)
  (cd apps/web && npm run format)
}

test_api() {
  (cd apps/api && uv run pytest -q)
}

schema() {
  # alembic's offline SQL has trailing spaces (and CRLF line endings on Windows) and ends with a
  # blank line; tidy it so the committed file passes the whitespace pre-commit hooks.
  (cd apps/api && uv run alembic upgrade head --sql) > docs/schema.sql.tmp
  awk '{ sub(/[ \t\r]+$/, "")
         if ($0 == "") { blank++ } else { while (blank > 0) { print ""; blank-- }; print } }' \
    docs/schema.sql.tmp > docs/schema.sql
  rm docs/schema.sql.tmp
}

test_web() {
  (cd apps/web && npm test)
}

task="${1:-}"

case "$task" in
  setup)      sh scripts/setup-env.sh ;;
  up)         docker compose up --build -d ;;
  down)       docker compose down ;;
  logs)       docker compose logs -f ;;
  migrate)    docker compose exec api alembic upgrade head ;;
  revision)
    message="${2:-}"
    if [ -z "$message" ]; then
      echo 'A message is required: make revision m="add phone to users"' >&2
      exit 1
    fi
    docker compose exec api alembic revision --autogenerate -m "$message"
    ;;
  seed-admin) docker compose exec api python -m app.cli create-admin ;;
  schema)     schema ;;
  test)       test_api && test_web ;;
  test-api)   test_api ;;
  test-web)   test_web ;;
  lint)       lint ;;
  format)     format ;;
  *)          usage; exit 1 ;;
esac
