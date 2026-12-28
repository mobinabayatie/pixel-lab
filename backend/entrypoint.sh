#!/bin/sh
set -eu

POSTGRES_PASSWORD="$(cat /run/secrets/postgres_password)"

export DATABASE_URL="postgresql://pixellab:${POSTGRES_PASSWORD}@postgres:5432/pixellab"

exec "$@"
