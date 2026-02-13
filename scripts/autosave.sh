#!/usr/bin/env bash
set -euo pipefail

# Required env vars:
#   TMUX_SESSION  e.g. atm9
#   SERVER_DIR    e.g. /opt/atm9
#   BACKUP_DIR    e.g. /opt/atm9/backups
# Optional env var:
#   RETENTION_DAYS (default: 1)

: "${TMUX_SESSION:?TMUX_SESSION is required}"
: "${SERVER_DIR:?SERVER_DIR is required}"
: "${BACKUP_DIR:?BACKUP_DIR is required}"
RETENTION_DAYS="${RETENTION_DAYS:-1}"

TIMESTAMP="$(date +"%Y-%m-%d_%H-%M-%S")"

mkdir -p "$BACKUP_DIR"

# Flush world save safely before archiving.
tmux send-keys -t "$TMUX_SESSION" "save-off" Enter
sleep 2
tmux send-keys -t "$TMUX_SESSION" "save-all flush" Enter
sleep 10
tmux send-keys -t "$TMUX_SESSION" "save-on" Enter

# Archive world folder.
tar -czf "$BACKUP_DIR/world_$TIMESTAMP.tar.gz" -C "$SERVER_DIR" world

# Remove expired backups.
find "$BACKUP_DIR" -type f -name "world_*.tar.gz" -mtime +"$RETENTION_DAYS" -delete

echo "[OK] backup created: $BACKUP_DIR/world_$TIMESTAMP.tar.gz"
