"""
Bridge CLI — Utility commands.

Usage:
  python -m bridge.cli address    — Show/create SimpleX address
  python -m bridge.cli contacts   — List contacts
  python -m bridge.cli send       — Send a message
  python -m bridge.cli health     — Check health
"""

import asyncio
import argparse
import json
import sys

import aiohttp

from bridge.config import load_config
from bridge.simplex_client import SimplexClient


async def cmd_address(config):
    client = SimplexClient(ws_url=config.simplex_ws_url)
    task = asyncio.create_task(client.connect())
    await client._connected.wait()

    address = await client.get_address()
    if address:
        print(f"\nYour SimpleX address:\n{address}\n")
        print("Share this with contacts to let them message you.")
    else:
        print("Could not retrieve or create address.")

    await client.stop()
    task.cancel()


async def cmd_contacts(config):
    client = SimplexClient(ws_url=config.simplex_ws_url)
    task = asyncio.create_task(client.connect())
    await client._connected.wait()

    resp = await client.send_command("/contacts")
    print(json.dumps(resp, indent=2))

    await client.stop()
    task.cancel()


async def cmd_send(config, contact: str, message: str):
    client = SimplexClient(ws_url=config.simplex_ws_url)
    task = asyncio.create_task(client.connect())
    await client._connected.wait()

    await client.send_message(contact, message)
    print(f"Sent to {contact}: {message}")

    await client.stop()
    task.cancel()


async def cmd_health(config):
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(f"http://localhost:{config.health_port}/health") as resp:
                data = await resp.json()
                print(json.dumps(data, indent=2))
                sys.exit(0 if data.get("status") == "ok" else 1)
    except aiohttp.ClientError as e:
        print(f"Health check failed: {e}")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="SimpleX Bridge CLI")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("address", help="Show/create SimpleX address")
    sub.add_parser("contacts", help="List connected contacts")
    sub.add_parser("health", help="Check bridge health")

    send_p = sub.add_parser("send", help="Send a message")
    send_p.add_argument("--contact", "-c", required=True)
    send_p.add_argument("message", nargs="+")

    args = parser.parse_args()
    config = load_config()

    if args.command == "address":
        asyncio.run(cmd_address(config))
    elif args.command == "contacts":
        asyncio.run(cmd_contacts(config))
    elif args.command == "send":
        asyncio.run(cmd_send(config, args.contact, " ".join(args.message)))
    elif args.command == "health":
        asyncio.run(cmd_health(config))
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
