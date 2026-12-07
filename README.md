```
 __  __            _    _ __  __      _            
|  \/  | ___  _ __| | _(_)  \/  | ___| |_ ___  ___  
| |\/| |/ _ \| '__| |/ / | |\/| |/ _ \ __/ _ \/ _ \ 
| |  | | (_) | |  |   <| | |  | |  __/ ||  __/ (_) |
|_|  |_|\___/|_|  |_|\_\_|_|  |_|\___|\__\___|\___/ 
```

# MorkiMeteo — Weather Station (RobotEbre)

A school weather station with a public web dashboard, built across two
ESP32 boards on an outdoor tower, a Raspberry Pi acting as a data
collector, and a Proxmox VM that runs the real backend.

This is the second generation of the project. The original ESP32-only,
ESP-NOW based version lives at
[Morki-Tech/ESPMeteo](https://github.com/Morki-Tech/ESPMeteo). This
version replaces the wireless ESP-NOW link with wired RS-485, and adds
a Raspberry Pi + Proxmox backend so the data is reachable from a public
subdomain (e.g. `weather.school.com`).

## Architecture

```
┌────────────────────────────────┐         ┌──────────────────────────┐
│  Anemometer (tower top)        │         │  ENS160 + AHT21          │
│  KY-024 Hall sensor (wind, DO) │         │  in their own waterproof,│
│  ~10m+ cable down to the S3    │         │  ventilated radiation    │
└───────────────┬────────────────┘         │  shield box, right next  │
                                           │  to the ESP32-S3 box     │
                │                          └─────────────┬────────────┘
                │   shielded twisted pair,                │ I2C (local,
                │   pull-up + divider (5V→3.3V),          │ short wires)
                │   software debounce                     │
                ▼                                         ▼
┌────────────────────────────────────────────────────────────────────┐
│  ESP32-S3 (tower, sealed enclosure)                                │
│  reads the anemometer (long cable), the I2C sensor (local),        │
│  and the KY-003 rain gauge (local GPIO) — merges all three into    │
│  one packet                                                        │
└───────────────────────────────┬────────────────────────────────────┘
                                │ RS-485 (long run, tower → room)
                                ▼
┌─────────────────────┐
│  Small server room    │
│  Raspberry Pi 4B      │
│  reads RS-485, queues locally, forwards over HTTP
└──────────┬───────────┘
           │ HTTP POST (school's internal network)
           ▼
┌─────────────────────┐
│  Proxmox VM/LXC       │
│  real database, web UI, graphs, admin panel
└──────────┬───────────┘
           │ nginx reverse proxy
           ▼
    weather.school.com (public)
```

One ESP32 on the tower, not two: the ESP32-S3 itself reads all three
sensor sources directly — the ENS160+AHT21 over a short local I2C
bus, the rain gauge over a short local GPIO pulse line, and the
anemometer over a longer (~10m+) GPIO pulse line that needs some
extra care (see below) — and sends one combined packet down a single
RS-485 run to the Raspberry Pi.

## Hardware

### Tower top — anemometer
- **KY-024 Hall sensor** — wind speed, via pulse counting (DO) on the
  ESP32-S3's GPIO interrupt, over a ~10m+ cable run back down to the
  tower box
- Wiring for that long run: shielded twisted pair (signal + ground),
  a lowered pull-up resistor (~4.7kΩ) to keep edges sharp, a resistive
  voltage divider to bring the sensor's 5V logic down to a safe 3.3V
  before it reaches the ESP32-S3 pin, software debounce, and the
  cable shield grounded at the ESP32-S3 end only
- Power sent down the same cable at 5V (checked with a multimeter
  once installed; boosted to 9-12V and regulated locally at the
  sensor instead, if real voltage sag shows up over that distance)

### Tower (mid-mast) — ESP32-S3 + sensor boxes
- **ESP32-S3** — reads all three sensor sources, merges them into one
  packet, sends it down the long RS-485 run to the room
- **ENS160 + AHT21** (I2C) — temperature, humidity, CO2, TVOC/air
  quality, housed in its own small waterproof, ventilated radiation
  shield (white exterior to reflect sunlight, aluminum foil interior
  to reflect radiant heat, open at the bottom for airflow) —
  physically separate from the ESP32's own sealed enclosure, so the
  electronics' heat doesn't skew the readings, but close enough that
  I2C stays a short, reliable local connection
- **KY-003 Hall sensor** — rainfall, pulse counting, same shielded
  twisted pair + pull-up + debounce approach as the anemometer, over
  a shorter local run
- An RS-485 transceiver (MAX485/MAX3485) for the long tower → room run

### Interior (small server room) — see the [`interior/`](./interior) folder
- **Raspberry Pi 4B** — reads the final RS-485 link, parses packets,
  queues them locally (SQLite) as a buffer against network/Proxmox
  outages, and forwards them to Proxmox over HTTP
- Runs headless (CLI-only Debian/Raspberry Pi OS), managed by systemd
- Static internal IP, wired Ethernet to the school's switch
#### For Installation, check Readme.md on the [`interior/`](./interior) Folder

### Proxmox backend
- A VM or LXC container hosts:
  - the real database (the Pi's local queue is not the source of truth)
  - the API endpoint that receives readings from the Pi
  - the web UI, served behind nginx
  - graph generation — two kinds:
    - **interactive graphs** in the web UI, rendered client-side from a
      JSON API endpoint (no server-side image rendering needed)
    - **static PNG graphs** (day/week/month/year), generated with
      matplotlib, for download or embedding where interactivity isn't needed
  - an SSH-gated admin panel (only reachable by starting it manually
    over SSH, never exposed by default)
  - a 30-day data retention check that emails the school IT admin,
    toggleable via `meteo retention on/off/status`
- nginx reverse-proxies the public subdomain to this VM/LXC — the VM
  itself never needs a port open directly to the internet

## The `meteo` command

A single CLI, installed differently depending on which machine it's on:

**On the Raspberry Pi** (see [`interior/`](./interior)):
```
meteo status   # daemon state, serial port, Proxmox target, queue size
meteo queue    # list readings waiting to be sent
meteo sync     # force an immediate send attempt
```

**On the Proxmox VM** (not yet pushed):
```
meteo startadmin          # start the SSH-gated admin panel
meteo syncgraphic         # regenerate the PNG graphs now
meteo export <range>      # generate one PNG for a specific range on demand
meteo retention on/off/status  # toggle the 30-day data retention email
```

## Repository layout

```
interior/   Raspberry Pi code — reads RS-485, forwards to Proxmox (see its own README)
backend/    Proxmox VM code — API, database, web UI, graphs (coming soon)
firmware/   ESP32-S3 firmware for the tower (coming soon)
```

## Status

- [x] Sensor and radio/wiring architecture finalized (two RS-485 hops)
- [x] Raspberry Pi side written and installable (`interior/`)
- [ ] ESP32-S3 firmware for the new RS-485-based design
- [ ] Proxmox backend (API, database, web UI, graphs, admin panel)
- [ ] 30-day retention + email notification
- [ ] Public subdomain + reverse proxy, deployed with the school's IT admin

## Related

- Original ESP-NOW based prototype: [Morki-Tech/ESPMeteo](https://github.com/Morki-Tech/ESPMeteo)
