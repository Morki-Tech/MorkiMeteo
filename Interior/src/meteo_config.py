"""Loads the meteo station config file.

Looked up in this order so the same code works both while developing
in a home directory and once installed system-wide:
  1. /etc/meteo/config.json   (real install location)
  2. ./config.json            (next to the script, for local testing)
"""

import json
import os

DEFAULT_PATHS = [
    "/etc/meteo/config.json",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json"),
]


def load_config():
    for path in DEFAULT_PATHS:
        if os.path.exists(path):
            with open(path, "r") as f:
                return json.load(f)
    raise FileNotFoundError(
        "No config.json found. Expected at /etc/meteo/config.json "
        "or next to the script."
    )
