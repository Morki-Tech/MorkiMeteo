#!/usr/bin/env python3
"""The RPi-side daemon. Runs continuously under systemd.

Flow:
  1. Read one packet from the ESP32-S3 over RS-485/UART.
  2. Save it to the local queue (so it's never lost, even if the
     network or Proxmox is briefly down).
  3. Try to flush the whole local queue to Proxmox.
  4. Repeat.

The queue is the safety net: readings only leave it once Proxmox
has confirmed receipt.
"""

import time
import logging

from meteo_config import load_config
from meteo_serial import open_port, read_reading
from meteo_queue import enqueue, get_pending, mark_sent
from meteo_forwarder import send_reading

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger("meteo-daemon")


def flush_queue(cfg):
    """Tries to send every pending reading. Stops at the first failure
    so readings are sent in order and we don't hammer a VM that's down."""
    sent_count = 0
    for item in get_pending(cfg["queue_db_path"]):
        ok = send_reading(
            cfg["api_url"],
            cfg["api_token"],
            item["reading"],
            timeout=cfg["request_timeout_seconds"],
        )
        if ok:
            mark_sent(cfg["queue_db_path"], item["id"])
            sent_count += 1
        else:
            log.warning("Proxmox unreachable, stopping flush for now")
            break
    if sent_count:
        log.info("Flushed %d reading(s) to Proxmox", sent_count)


def main():
    cfg = load_config()
    ser = open_port(cfg["serial_port"], cfg["baud_rate"])
    log.info("Listening on %s @ %d baud", cfg["serial_port"], cfg["baud_rate"])

    last_retry = 0

    while True:
        reading = read_reading(ser)

        if reading is not None:
            enqueue(cfg["queue_db_path"], reading)
            log.info("Queued reading: %s", reading)
            flush_queue(cfg)  # try right away while we're here
            last_retry = time.time()

        # Even if nothing arrived this cycle (e.g. link idle), periodically
        # retry whatever is still stuck in the queue.
        elif time.time() - last_retry > cfg["retry_interval_seconds"]:
            flush_queue(cfg)
            last_retry = time.time()


if __name__ == "__main__":
    main()
