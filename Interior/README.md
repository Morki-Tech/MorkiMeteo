# meteo-rpi

Raspberry Pi side of the weather station. Reads sensor packets from the
ESP32-S3 over RS-485/UART, and forwards them to the Proxmox VM that
runs the real database, web UI, and graphs.

The Pi itself stores nothing permanently — it only keeps a small local
queue so readings aren't lost if the network or Proxmox is briefly down.

## Layout

```
src/        the actual Python code
bin/meteo   thin bash wrapper so `meteo <command>` works as a normal command
systemd/    the service that keeps the daemon running on boot
config/     example config -- copied to /etc/meteo/config.json on install
install.sh  one-shot installer
```

## Install on the Raspberry Pi

```
curl -fsSL https://raw.githubusercontent.com/Morki-Tech/MorkiMeteo/main/Interior/install.sh | sudo bash
```

Then:

1. Edit `/etc/meteo/config.json` — set the real serial port, the
   Proxmox API URL, and a long random API token (must match whatever
   the Proxmox side expects).
2. Start it: `sudo systemctl start meteo-daemon`
3. Check it: `meteo status`

## Commands

- `meteo status` — daemon state, serial port, Proxmox target, pending queue size
- `meteo queue` — list readings waiting to be sent
- `meteo sync` — force an immediate send attempt right now

## Re-running the installer

Safe to run again after a `git push` — it pulls the latest code and
restarts nothing on its own (so a config edit never gets clobbered,
and you control when the service restarts):

```
sudo systemctl restart meteo-daemon  # after re-running install.sh
```
