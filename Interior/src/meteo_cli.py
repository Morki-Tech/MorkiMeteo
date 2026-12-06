#!/usr/bin/env python3
"""RPi-side `meteo` subcommands: sync, status, queue.

The continuous reading/forwarding itself runs in meteo_daemon.py under
systemd -- this CLI is just for manual checks and nudges.
"""

import argparse
import subprocess

from meteo_config import load_config
from meteo_queue import count_pending, get_pending
from meteo_daemon import flush_queue


def cmd_sync(args):
    cfg = load_config()
    print("Forcing an immediate flush of the local queue to Proxmox...")
    flush_queue(cfg)
    remaining = count_pending(cfg["queue_db_path"])
    if remaining:
        print(f"{remaining} reading(s) still pending (Proxmox unreachable?)")
    else:
        print("Queue is empty -- everything synced.")


def cmd_status(args):
    cfg = load_config()
    pending = count_pending(cfg["queue_db_path"])

    result = subprocess.run(
        ["systemctl", "is-active", "meteo-daemon.service"],
        capture_output=True, text=True,
    )
    daemon_state = result.stdout.strip()

    print(f"Daemon:         {daemon_state}")
    print(f"Serial port:    {cfg['serial_port']}")
    print(f"Proxmox target: {cfg['api_url']}")
    print(f"Pending in queue: {pending}")


def cmd_queue(args):
    cfg = load_config()
    items = get_pending(cfg["queue_db_path"], limit=20)
    if not items:
        print("Queue is empty.")
        return
    for item in items:
        print(f"#{item['id']}  {item['reading']}")


def main():
    parser = argparse.ArgumentParser(prog="meteo")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("sync", help="force-send the local queue now").set_defaults(func=cmd_sync)
    subparsers.add_parser("status", help="show daemon + queue state").set_defaults(func=cmd_status)
    subparsers.add_parser("queue", help="list readings waiting to be sent").set_defaults(func=cmd_queue)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
