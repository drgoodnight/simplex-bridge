# SimpleX Bridge

A standalone, modular bridge that connects [SimpleX Chat](https://simplex.chat) to AI backends, automation platforms, and custom services.

**SimpleX Chat is the most private messenger — no user IDs, no phone numbers, no metadata.**
This bridge lets you use it as the frontend for your AI agent, automation engine, or any HTTP service.

```
SimpleX App (Phone/Desktop)
        │
        ▼
┌─────────────────────────────────┐
│     SimpleX CLI (WebSocket)     │  ← Docker container
│     ws://localhost:5225         │
└────────────┬────────────────────┘
             │
             ▼
┌─────────────────────────────────┐
│       SimpleX Bridge            │  ← Python service
│                                 │
│  ┌──────────┐  ┌─────────────┐  │
│  │  Router   │  │  Whisper    │  │
│  │ (backend  │  │  (voice →   │  │
│  │  select)  │  │   text)     │  │
│  └─────┬────┘  └─────────────┘  │
└────────┼────────────────────────┘
         │
    ┌────┴─────┬──────────┐
    ▼          ▼          ▼
 OpenClaw    n8n       Custom
 (WS/HTTP)  (webhook)  (HTTP)
```

## Features

- **Privacy-first**: SimpleX has no user identifiers — not even random ones
- **Voice messages**: Local Whisper transcription (no cloud APIs), configurable model size
- **Multiple backends**: OpenClaw, n8n webhook, any HTTP endpoint, or direct LLM API
- **Docker-native**: Full `docker compose` stack, or run components individually
- **File handling**: Receive and forward files/images from SimpleX
- **Contact allowlist**: Only respond to approved contacts
- **Health monitoring**: Built-in healthcheck endpoints
- **Auto-reconnect**: Resilient WebSocket connection to SimpleX CLI

## Quick Start

```bash
# 1. Clone
git clone https://github.com/YOUR_USER/simplex-bridge.git
cd simplex-bridge

# 2. Configure
cp .env.example .env
# Edit .env with your settings

# 3. Launch
docker compose up -d

# 4. Get your SimpleX address (for sharing with contacts)
docker compose exec bridge python -m bridge.cli address
```

## Backends

### OpenClaw (Moltbot)

The bridge forwards messages to your running OpenClaw gateway via WebSocket or HTTP.

```env
BACKEND_TYPE=openclaw
OPENCLAW_WS_URL=ws://localhost:18789
# or via Tailscale:
OPENCLAW_WS_URL=ws://your-vps:18789
```

### n8n Webhook

Send messages to an n8n webhook, receive responses back.

```env
BACKEND_TYPE=n8n
N8N_WEBHOOK_URL=https://your-n8n.example.com/webhook/simplex-bridge
N8N_WEBHOOK_SECRET=your-shared-secret
```

### Direct LLM API

Use Claude or GPT directly without an orchestration layer.

```env
BACKEND_TYPE=llm
LLM_PROVIDER=anthropic
LLM_API_KEY=sk-ant-...
LLM_MODEL=claude-sonnet-4-5-20250929
LLM_SYSTEM_PROMPT="You are a helpful assistant."
```

### Custom HTTP

Forward to any HTTP endpoint that accepts JSON and returns a response.

```env
BACKEND_TYPE=http
HTTP_ENDPOINT_URL=https://your-api.example.com/chat
HTTP_ENDPOINT_AUTH_HEADER=Authorization
HTTP_ENDPOINT_AUTH_VALUE=Bearer your-token
```

## Voice Messages (Whisper)

Voice messages received via SimpleX are automatically transcribed using local Whisper.

```env
WHISPER_ENABLED=true
WHISPER_MODEL=base          # tiny, base, small, medium, large-v3
WHISPER_LANGUAGE=en         # or auto for detection
WHISPER_DEVICE=cpu          # cpu or cuda
```

The Whisper container downloads the model on first run. Model sizes:
| Model | VRAM/RAM | Speed | Accuracy |
|-------|----------|-------|----------|
| tiny | ~1 GB | Fastest | Basic |
| base | ~1 GB | Fast | Good |
| small | ~2 GB | Medium | Better |
| medium | ~5 GB | Slow | Great |
| large-v3 | ~10 GB | Slowest | Best |

## Configuration

All configuration is via environment variables (`.env` file or Docker env).

See [.env.example](.env.example) for the full reference.

### Contact Allowlist

By default, the bridge auto-accepts all connection requests. To restrict:

```env
# Comma-separated SimpleX display names
ALLOWED_CONTACTS=alice,bob
# Or allow all (default)
ALLOWED_CONTACTS=*
```

### Message Formatting

```env
# Prefix added to transcribed voice messages
VOICE_PREFIX=[🎤 Voice]
# Max message length before truncation
MAX_MESSAGE_LENGTH=4096
```

## Architecture

### SimpleX CLI Container

Runs `simplex-chat` CLI in WebSocket server mode (`-p 5225`). This is the actual SimpleX client that holds your identity, contacts, and message queues. Its data directory is persisted in a Docker volume.

### Bridge Container

Python asyncio service that:
1. Connects to SimpleX CLI via WebSocket
2. Listens for incoming messages (text, voice, files)
3. Routes voice messages through Whisper for transcription
4. Forwards processed messages to the configured backend
5. Sends backend responses back through SimpleX

### Whisper Container (Optional)

Runs a lightweight HTTP API wrapping OpenAI's Whisper model for local speech-to-text. Only started when `WHISPER_ENABLED=true`.

## Deployment

### With Tailscale (Recommended)

If your OpenClaw instance is on a different machine, use Tailscale for secure connectivity:

```env
OPENCLAW_WS_URL=ws://your-openclaw-hostname:18789
```

### Standalone on VPS

```bash
# On your Hetzner VPS (as your non-root user)
cd ~/stack
git clone https://github.com/YOUR_USER/simplex-bridge.git
cd simplex-bridge
cp .env.example .env
nano .env  # configure
docker compose up -d
```

### Backup

**Critical**: The SimpleX CLI data directory contains your identity and contacts.

```bash
# Backup SimpleX identity and bridge data
docker compose stop
tar czf simplex-bridge-backup-$(date +%Y%m%d).tar.gz \
  ./data/simplex/ \
  .env
docker compose start
```

## CLI Commands

```bash
# View SimpleX address (share this to receive messages)
docker compose exec bridge python -m bridge.cli address

# List connected contacts
docker compose exec bridge python -m bridge.cli contacts

# Send a test message
docker compose exec bridge python -m bridge.cli send --contact alice "Hello from the bridge"

# Health check
docker compose exec bridge python -m bridge.cli health

# View logs
docker compose logs -f bridge
docker compose logs -f simplex
docker compose logs -f whisper
```

## Development

```bash
# Run bridge locally (without Docker)
pip install -r bridge/requirements.txt
python -m bridge.main

# Run tests
pip install pytest pytest-asyncio
pytest tests/
```

## Security Notes

- SimpleX CLI data directory contains private keys — treat it like SSH keys
- The bridge container does NOT need root or host network access
- Whisper runs fully offline — no audio leaves your infrastructure
- Use Tailscale or SSH tunnels for cross-machine backend connectivity
- Never expose the SimpleX WebSocket port (5225) to the public internet

## License

MIT

## Credits

- [SimpleX Chat](https://simplex.chat) — Private messaging protocol
- [OpenAI Whisper](https://github.com/openai/whisper) — Speech recognition
- [OpenClaw](https://openclaw.ai) — AI agent gateway
