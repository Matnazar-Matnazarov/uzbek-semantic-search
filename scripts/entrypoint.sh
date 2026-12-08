#!/bin/sh
# Container entrypoint. Usage: entrypoint.sh [web|worker|setup|test|<command>]
set -eu

wait_for_database() {
    python - <<'PY'
import os
import sys
import time

import psycopg

params = dict(
    host=os.environ.get("POSTGRES_HOST", "db"),
    port=os.environ.get("POSTGRES_PORT", "5432"),
    dbname=os.environ.get("POSTGRES_DB", "semantic_search"),
    user=os.environ.get("POSTGRES_USER", "semantic_search"),
    password=os.environ.get("POSTGRES_PASSWORD", ""),
    connect_timeout=3,
)
for attempt in range(60):
    try:
        psycopg.connect(**params).close()
        sys.exit(0)
    except psycopg.OperationalError as exc:
        print(f"Waiting for PostgreSQL ({attempt + 1}/60): {exc}".strip(), flush=True)
        time.sleep(2)
print("PostgreSQL is not reachable, giving up.", file=sys.stderr)
sys.exit(1)
PY
}

command="${1:-web}"
case "$command" in
    setup)
        # One-shot initialisation: database schema + embedding model download/cache.
        wait_for_database
        python manage.py migrate --noinput
        python manage.py download_model
        ;;
    web)
        wait_for_database
        exec gunicorn config.wsgi:application --config config/gunicorn.conf.py
        ;;
    worker)
        wait_for_database
        # One process, one document at a time (see apps/documents/tasks.py).
        exec celery -A config worker --pool=solo --concurrency=1 --loglevel="${LOG_LEVEL:-INFO}" \
            --without-gossip --without-mingle
        ;;
    test)
        wait_for_database
        # /app is read-only for the app user, so pytest cannot write .pytest_cache there.
        exec pytest -p no:cacheprovider
        ;;
    *)
        exec "$@"
        ;;
esac
