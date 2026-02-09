#!/usr/bin/env bash
# =============================================================================
# SimpleX Bridge — Quick Deploy
# =============================================================================
# Run this on your VPS after cloning the repo into ~/stack/simplex-bridge
#
# Usage:
#   cd ~/stack/simplex-bridge
#   chmod +x scripts/deploy.sh
#   ./scripts/deploy.sh
# =============================================================================

set -euo pipefail

log() { echo "" && echo "==> $*" && echo ""; }

# ─── Preflight ───────────────────────────────────────────────────────────────

if [[ "${EUID}" -eq 0 ]]; then
    echo "ERROR: Don't run as root. Use your normal user."
    exit 1
fi

if ! command -v docker &>/dev/null; then
    echo "ERROR: Docker not found. Run your VPS bootstrap first."
    exit 1
fi

if ! docker compose version &>/dev/null 2>&1; then
    echo "ERROR: docker compose not found."
    exit 1
fi

# ─── Configuration ───────────────────────────────────────────────────────────

if [[ ! -f .env ]]; then
    log "Creating .env from template"
    cp .env.example .env
    echo ""
    echo "  ┌─────────────────────────────────────────────┐"
    echo "  │  EDIT .env BEFORE CONTINUING                │"
    echo "  │                                             │"
    echo "  │  At minimum, set:                           │"
    echo "  │    BACKEND_TYPE=                            │"
    echo "  │    (and the matching backend settings)      │"
    echo "  │                                             │"
    echo "  │  Then re-run this script.                   │"
    echo "  └─────────────────────────────────────────────┘"
    echo ""
    exit 0
fi

# Source .env to check config
set -a
source .env
set +a

log "Configuration"
echo "  Backend:  ${BACKEND_TYPE:-openclaw}"
echo "  Whisper:  ${WHISPER_ENABLED:-true}"
echo ""

# ─── Determine compose profiles ─────────────────────────────────────────────

PROFILES=""
if [[ "${WHISPER_ENABLED:-true}" == "true" ]]; then
    PROFILES="--profile whisper"
    echo "  Whisper profile enabled (model: ${WHISPER_MODEL:-base})"
fi

# ─── Build and start ────────────────────────────────────────────────────────

log "Building containers"
docker compose ${PROFILES} build

log "Starting stack"
docker compose ${PROFILES} up -d

log "Waiting for services..."
sleep 10

# ─── Verify ─────────────────────────────────────────────────────────────────

log "Service status"
docker compose ${PROFILES} ps

echo ""
log "Checking bridge health"
HEALTH_PORT="${HEALTH_PORT:-8080}"
curl -s "http://localhost:${HEALTH_PORT}/health" | python3 -m json.tool 2>/dev/null || {
    echo "  Health endpoint not ready yet — give it 30 seconds."
}

echo ""
log "Deploy complete!"
echo ""
echo "  Next steps:"
echo ""
echo "  1. Get your SimpleX address:"
echo "     docker compose exec bridge python -m bridge.cli address"
echo ""
echo "  2. Share it with your SimpleX app to connect"
echo ""
echo "  3. Send a test message from your phone"
echo ""
echo "  4. View logs:"
echo "     docker compose logs -f bridge"
echo ""
