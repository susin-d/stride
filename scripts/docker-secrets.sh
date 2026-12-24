#!/usr/bin/env bash
# Creates the passwords of Postgres and Redis in .env, which docker compose reads. Existing ones stay.
set -euo pipefail

cd "$(dirname "$0")/.."
umask 077
touch .env
# Never glue a new entry to a last line without a line break
[ -z "$(tail -c 1 .env)" ] || echo >> .env

for name in POSTGRES_PASSWORD REDIS_PASSWORD; do
  if ! grep -qE "^${name}=.+" .env; then
    # Hexadecimal, because the passwords also become part of a URL
    password="$(od -An -N32 -tx1 /dev/urandom | tr -d ' \n')"
    echo "${name}=${password}" >> .env
    echo "Created ${name} in .env"
  fi
done
