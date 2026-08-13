#!/usr/bin/env bash
# Pull the latest code and restart Drori Cars. Run on the server as root:
#   /var/www/drori-cars/deploy/deploy.sh
set -euo pipefail

APP_DIR=/var/www/drori-cars
DATA_DIR=/var/lib/drori-cars
BACKUP_DIR=$DATA_DIR/backups
SERVICE=drori-cars

cd "$APP_DIR"

echo "==> Pulling latest code"
git fetch --all --quiet
git reset --hard origin/main

echo "==> Backing up the database"
mkdir -p "$BACKUP_DIR"
if [ -f "$DATA_DIR/app.db" ]; then
    # sqlite3 .backup is WAL-safe; plain cp is not.
    sqlite3 "$DATA_DIR/app.db" ".backup '$BACKUP_DIR/app-$(date +%Y%m%d-%H%M%S).db'"
    # Keep the 20 most recent backups.
    ls -1t "$BACKUP_DIR"/app-*.db 2>/dev/null | tail -n +21 | xargs -r rm --
fi

echo "==> Installing dependencies"
if [ ! -d .venv ]; then
    python3 -m venv .venv
fi
.venv/bin/pip install --quiet --upgrade pip
.venv/bin/pip install --quiet -r requirements.txt

echo "==> Creating tables and seeding cars/users (idempotent)"
set -a
# shellcheck disable=SC1091
. /etc/drori-cars/app.env
set +a
.venv/bin/python -c "from app import app; from seed import seed_all; app.app_context().push(); seed_all()"

echo "==> Fixing ownership"
chown -R www-data:www-data "$DATA_DIR"
chown -R www-data:www-data "$APP_DIR"

echo "==> Restarting $SERVICE"
systemctl restart "$SERVICE"
sleep 2
systemctl is-active --quiet "$SERVICE" || { journalctl -u "$SERVICE" -n 40 --no-pager; exit 1; }

echo "==> Health check"
curl -fsS http://127.0.0.1:8100/health && echo
echo "==> Done"
