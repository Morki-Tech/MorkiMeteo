"""Reads sensor packets from the ESP32-S3 over RS-485 -> UART.

Expects the ESP32-S3 to send ONE JSON object per line, e.g.:

    {"temp": 21.4, "hum": 55.2, "eco2": 450, "tvoc": 120,
     "wind": 3.4, "rain": 2}

A newline-delimited JSON line is much easier to parse and debug than a
raw binary struct + checksum (what the original ESP-NOW firmware
used), at the cost of a few extra bytes per packet -- a good trade for
a link this short and this infrequent.
"""

import serial
import json


def open_port(port, baud_rate, timeout=10):
    return serial.Serial(port, baud_rate, timeout=timeout)


def read_reading(ser):
    """Blocks until one valid JSON line arrives, or returns None on timeout
    or a malformed line (so the caller can just loop and try again)."""
    line = ser.readline()
    if not line:
        return None  # timed out waiting for data

    try:
        text = line.decode("utf-8", errors="strict").strip()
    except UnicodeDecodeError:
        return None  # corrupted line, likely noise on the link

    if not text:
        return None

    try:
        reading = json.loads(text)
    except json.JSONDecodeError:
        return None  # partial/garbled packet, skip it

    return reading
