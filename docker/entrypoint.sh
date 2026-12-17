#!/bin/sh
# Container entrypoint: apply migrations once, then hand the server to the
# supervisor. The supervisor restarts only the server process, so a restart does
# not replay migrations and keeps the D1 state on the volume.
set -u

cd /app
DATA="${DATA_DIR:-/data}"
STATE="$DATA/state"

mkdir -p "$STATE"
node scripts/docker-config.mjs

if ! node --import ./scripts/sites-env.mjs ./node_modules/wrangler/bin/wrangler.js \
      d1 migrations apply DB --local \
      --config dist/server/wrangler.docker.json \
      --persist-to "$STATE" < /dev/null; then
  echo "entrypoint: migrations failed, starting the server anyway" >&2
fi

exec node scripts/supervise.mjs
