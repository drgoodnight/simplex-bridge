"""
SimpleX Bridge — Main Entry Point.

Starts all components:
  1. Health check server (HTTP)
  2. Backend connection
  3. SimpleX CLI WebSocket client
  4. Message handler (connects SimpleX events → backend → SimpleX replies)
"""

import asyncio
import logging
import signal
import sys

from bridge.config import load_config
from bridge.simplex_client import SimplexClient
from bridge.backends import create_backend
from bridge.handler import MessageHandler
from bridge import health

log = logging.getLogger(__name__)


async def main():
    config = load_config()

    # Configure logging
    logging.basicConfig(
        level=getattr(logging, config.log_level.upper(), logging.INFO),
        format="%(asctime)s [%(name)s] %(levelname)s %(message)s",
        stream=sys.stdout,
    )

    log.info("=" * 50)
    log.info("  SimpleX Bridge starting")
    log.info("=" * 50)
    log.info("  Backend:  %s", config.backend_type)
    log.info("  SimpleX:  %s", config.simplex_ws_url)
    log.info("  Whisper:  %s", "enabled" if config.whisper_enabled else "disabled")
    log.info("  Contacts: %s", config.allowed_contacts or "all")
    log.info("=" * 50)

    # Start health server
    health.state.backend_type = config.backend_type
    health.state.whisper_enabled = config.whisper_enabled
    health.start_health_server(config.health_port)

    # Create components
    backend = create_backend(config)
    simplex = SimplexClient(
        ws_url=config.simplex_ws_url,
        auto_accept=config.simplex_auto_accept,
        display_name=config.simplex_display_name,
    )
    handler = MessageHandler(config, simplex, backend)

    # Register the message handler
    simplex.on_event(handler.handle_event)

    # Graceful shutdown
    shutdown_event = asyncio.Event()

    def on_signal():
        log.info("Shutdown signal received")
        shutdown_event.set()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, on_signal)
        except NotImplementedError:
            pass  # Windows

    # Start components
    try:
        await backend.startup()
        health.state.backend_ok = True
        log.info("Backend ready: %s", config.backend_type)
    except Exception as e:
        log.error("Backend startup failed: %s", e)
        health.state.last_error = str(e)

    await handler.startup()

    # Run SimpleX client (reconnects automatically)
    simplex_task = asyncio.create_task(simplex.connect())

    # Monitor connection state for health reporting
    async def monitor():
        while not shutdown_event.is_set():
            health.state.simplex_connected = simplex.is_connected
            await asyncio.sleep(5)

    monitor_task = asyncio.create_task(monitor())

    # Wait for shutdown
    await shutdown_event.wait()

    # Cleanup
    log.info("Shutting down...")
    await simplex.stop()
    await handler.shutdown()
    await backend.shutdown()
    simplex_task.cancel()
    monitor_task.cancel()

    try:
        await simplex_task
    except asyncio.CancelledError:
        pass
    try:
        await monitor_task
    except asyncio.CancelledError:
        pass

    log.info("Shutdown complete.")


if __name__ == "__main__":
    asyncio.run(main())
