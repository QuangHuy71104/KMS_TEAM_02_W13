#!/usr/bin/env sh
set -eu

DB_HOST="${POSTGRES_HOST:-db}"
DB_PORT="${POSTGRES_PORT:-5432}"
DB_NAME="${POSTGRES_DB:-odoo17}"
DB_USER="${POSTGRES_USER:-odoo}"
DB_PASSWORD="${POSTGRES_PASSWORD:-odoo}"
ODOO_DATA_DIR="${ODOO_DATA_DIR:-/var/lib/odoo}"
DUMP_PATH="${DUMP_PATH:-/seed/odoo17_latest_with_website.dump}"
FILESTORE_PATH="${FILESTORE_PATH:-/seed/filestore/odoo17}"
MARKER_PATH="${MARKER_PATH:-$ODOO_DATA_DIR/.kms_team_02_data_restored}"
FORCE_RESTORE="${FORCE_RESTORE_ODOO_DATA:-false}"

export PGPASSWORD="$DB_PASSWORD"

if [ "$FORCE_RESTORE" != "true" ] && [ -f "$MARKER_PATH" ]; then
  echo "Odoo seed data already restored at $MARKER_PATH. Skipping restore."
  exit 0
fi

echo "Waiting for PostgreSQL at $DB_HOST:$DB_PORT..."
for attempt in $(seq 1 60); do
  if pg_isready -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d postgres >/dev/null 2>&1; then
    break
  fi

  if [ "$attempt" -eq 60 ]; then
    echo "PostgreSQL did not become ready in time." >&2
    exit 1
  fi

  sleep 2
done

echo "Restoring PostgreSQL database '$DB_NAME' from $DUMP_PATH..."
dropdb -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" --if-exists "$DB_NAME"
createdb -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -O "$DB_USER" "$DB_NAME"
pg_restore -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" --no-owner --role="$DB_USER" "$DUMP_PATH"

echo "Restoring Odoo filestore into $ODOO_DATA_DIR/filestore/$DB_NAME..."
mkdir -p "$ODOO_DATA_DIR/filestore"
rm -rf "$ODOO_DATA_DIR/filestore/$DB_NAME"
cp -a "$FILESTORE_PATH" "$ODOO_DATA_DIR/filestore/$DB_NAME"
chown -R 101:101 "$ODOO_DATA_DIR"
chmod -R u+rwX "$ODOO_DATA_DIR"

date -u +"%Y-%m-%dT%H:%M:%SZ" > "$MARKER_PATH"
echo "Odoo seed data restore completed."
