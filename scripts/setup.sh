#!/bin/sh
# One-shot setup: Postgres -> database "load" -> demo users + API key -> modules + languages.
# Run from the repository root after `uv sync`.
# RESET=1 drops and recreates the database. COMPOSE="docker compose" forces a compose tool.
set -eu
cd "$(dirname "$0")/.."

CONF=conf/test_connection.conf
ODOO="uv run odoo"
if [ -z "${COMPOSE:-}" ]; then
    if command -v podman >/dev/null 2>&1; then COMPOSE="podman compose"; else COMPOSE="docker compose"; fi
fi
PGCHECK="import psycopg2,sys; psycopg2.connect(host='127.0.0.1', port=5434, user='odoo', password='odoo', dbname=sys.argv[1])"

$COMPOSE -p fluvo-example-20 up -d
echo "waiting for postgres..."
until uv run python -c "$PGCHECK" postgres 2>/dev/null; do sleep 1; done

if [ "${RESET:-0}" = 1 ]; then
    $ODOO db -c odoo.conf drop load 2>/dev/null || true
fi

# 1) create the database with base only; everything else goes in through fluvo below
if ! uv run python -c "$PGCHECK" load 2>/dev/null; then
    $ODOO db -c odoo.conf init load
fi

# 2) demo users + API key for admin, written into $CONF
CONF=$CONF $ODOO shell -c odoo.conf -d load --no-http < scripts/create_api_key.py

# 3) start Odoo, install modules and languages through fluvo, stop Odoo
.venv/bin/odoo server -c odoo.conf -d load --max-cron-threads=0 >odoo-setup.log 2>&1 &
ODOO_PID=$!
trap 'kill $ODOO_PID 2>/dev/null || true' EXIT
until uv run python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:20069/web/login')" 2>/dev/null; do
    kill -0 $ODOO_PID 2>/dev/null || { echo "odoo exited, see odoo-setup.log"; exit 1; }
    sleep 2
done

uv run fluvo module install --connection-file "$CONF" \
    -m sale_management,purchase,website_sale,product_template_attribute_value_xmlid,partner_title,import_metadata,import_res_id
# `fluvo module install-languages` currently fails against Odoo 20 over json2
# (create() returns a list there, so lang_install receives [[id]] -> "unhashable type: 'list'"),
# so languages are loaded with Odoo's own CLI. Swap back once fluvo fixes it.
$ODOO i18n loadlang -c odoo.conf -d load -l fr_BE en_US nl_NL
echo "setup done"
