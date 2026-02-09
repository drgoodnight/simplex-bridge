#!/usr/bin/env bash
set -euo pipefail

PORT="${SIMPLEX_WS_PORT:-5225}"
DISPLAY_NAME="${SIMPLEX_DISPLAY_NAME:-bridge-bot}"
DATA_DIR="/home/simplex/.simplex"

echo "=== SimpleX CLI Container ==="
echo "  WebSocket port: ${PORT}"
echo "  Display name:   ${DISPLAY_NAME}"
echo "  Data directory:  ${DATA_DIR}"
echo ""

# Check if this is a fresh install (no database yet)
if [ ! -f "${DATA_DIR}/simplex_v1_chat.db" ]; then
    echo "First run — SimpleX will create a new profile."
    echo "The bridge will configure the profile via WebSocket commands."
fi

echo "Starting SimpleX CLI in WebSocket server mode..."
exec simplex-chat \
    -d "${DATA_DIR}" \
    -p "${PORT}" \
    --files-folder /home/simplex/files
