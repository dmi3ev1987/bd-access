#!/usr/bin/env bash
# Installs a daily 00:00 cron job for `manage.py sync_access`.
#
# Usage:
#   PROJECT_DIR=/home/andre/dev/bd-access PYTHON_BIN=/home/andre/dev/bd-access/.venv/bin/python \
#     ./scripts/install_cron.sh

set -euo pipefail

PROJECT_DIR="${PROJECT_DIR:-$(cd "$(dirname "$0")/.." && pwd)}"
PYTHON_BIN="${PYTHON_BIN:-"$PROJECT_DIR/.venv/bin/python"}"

mkdir -p "$PROJECT_DIR/logs"
CRON_LINE="0 0 * * * cd \"$PROJECT_DIR\" && \"$PYTHON_BIN\" manage.py sync_access >> \"$PROJECT_DIR/logs/sync_access.log\" 2>&1"

if ! command -v crontab >/dev/null 2>&1; then
  echo "crontab is not installed. Add this line manually:" >&2
  echo "$CRON_LINE" >&2
  exit 1
fi

(current_crontab=$(crontab -l 2>/dev/null || true)
printf '%s\n' "$current_crontab" \
  | grep -vF "$PROJECT_DIR/manage.py sync_access" \
  | sed '/^$/d' > /tmp/bd-access-cron.$$
printf '%s\n' "$CRON_LINE" >> /tmp/bd-access-cron.$$
crontab /tmp/bd-access-cron.$$
rm -f /tmp/bd-access-cron.$$)

echo "Installed cron job:"
echo "$CRON_LINE"
