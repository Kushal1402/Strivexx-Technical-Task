#!/bin/sh
# Create .env from .env.example and replace the placeholder JWT secret with a random one.
# Uses awk + mv instead of `sed -i`, whose flags differ between macOS and Linux.
set -eu

cd "$(dirname "$0")/.."

if [ -f .env ]; then
  echo ".env already exists; leaving it unchanged."
  exit 0
fi

if ! command -v openssl >/dev/null 2>&1; then
  echo "openssl is required to generate JWT_SECRET." >&2
  exit 1
fi

secret="$(openssl rand -hex 32)"

awk -v secret="$secret" '
  /^JWT_SECRET=/ { print "JWT_SECRET=" secret; next }
  { print }
' .env.example > .env.tmp
mv .env.tmp .env

echo "Created .env with a freshly generated JWT_SECRET."
