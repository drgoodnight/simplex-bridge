#!/usr/bin/env bash
# =============================================================================
# SimpleX Bridge — Backup
# =============================================================================
# Backs up SimpleX identity, contacts, and bridge configuration.
#
# Usage:
#   ./scripts/backup.sh [output-directory]
# =============================================================================

set -euo pipefail

BACKUP_DIR="${1:-./backups}"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_NAME="simplex-bridge-${TIMESTAMP}"
BACKUP_PATH="${BACKUP_DIR}/${BACKUP_NAME}"

mkdir -p "${BACKUP_PATH}"

echo "=== SimpleX Bridge Backup ==="
echo "  Target: ${BACKUP_PATH}"
echo ""

# Stop bridge to ensure clean state (SimpleX data is SQLite)
echo "Stopping bridge (SimpleX continues running)..."
docker compose stop bridge 2>/dev/null || true

# Copy SimpleX data from Docker volume
echo "Backing up SimpleX identity and contacts..."
docker run --rm \
    -v simplex-bridge-simplex-data:/data:ro \
    -v "$(pwd)/${BACKUP_PATH}":/backup \
    alpine sh -c "cp -a /data/* /backup/ 2>/dev/null || echo 'No SimpleX data yet'"

# Copy .env (contains config, not secrets ideally)
echo "Backing up configuration..."
cp .env "${BACKUP_PATH}/dot-env-backup" 2>/dev/null || true

# Restart bridge
echo "Restarting bridge..."
docker compose start bridge 2>/dev/null || true

# Compress
echo "Compressing..."
tar czf "${BACKUP_DIR}/${BACKUP_NAME}.tar.gz" -C "${BACKUP_DIR}" "${BACKUP_NAME}"
rm -rf "${BACKUP_PATH}"

echo ""
echo "Backup complete: ${BACKUP_DIR}/${BACKUP_NAME}.tar.gz"
echo ""
echo "To restore: extract and mount the SimpleX data back into the volume."
