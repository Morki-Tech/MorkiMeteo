"""Sends readings to the Proxmox VM's /api/readings endpoint."""

import requests


def send_reading(api_url, api_token, reading: dict, timeout=5):
    """Returns True if Proxmox accepted the reading, False otherwise.
    Never raises -- network errors are treated as 'failed, try again later'."""
    try:
        resp = requests.post(
            api_url,
            json=reading,
            headers={"Authorization": f"Bearer {api_token}"},
            timeout=timeout,
        )
        return resp.status_code == 200
    except requests.RequestException:
        return False
