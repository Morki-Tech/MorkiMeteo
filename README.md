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
┌─────────────────────┐
│  Anemometer (top)    │
│  ENS160 + AHT21 (I2C) │
│  KY-024 anemometer (pulse)
│  ESP32-C3 SuperMini   │
└──────────┬───────────┘
           │ RS-485 (short run, within the tower)
           ▼
┌─────────────────────┐
│  Tower (mid)          │
│  ESP32-S3             │
│  KY-003 rain gauge (direct GPIO pulse)
│  merges both sensor sets into one packet
└──────────┬───────────┘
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

Two separate RS-485 hops, not one: the anemometer's ESP32-C3 only has
to cross the short distance to the mid-tower ESP32-S3, which then
carries the combined data the rest of the way down to the room. This
avoids stretching I2C (which only tolerates roughly a meter) across the
whole tower.

## Hardware

### Anemometer end (tower top)
- **ESP32-C3 SuperMini** — reads the local sensors, sends packets over UART → RS-485
- **ENS160 + AHT21** (I2C) — temperature, humidity, CO2, TVOC/air quality
- **KY-024 Hall sensor** — wind speed, via pulse counting on a GPIO interrupt
- Housed in its own ventilated radiation shield (white exterior to reflect
  sunlight, aluminum foil interior to reflect radiant heat, open at the
  bottom for airflow) — kept physically separate from the sealed ESP32
  enclosure so the electronics' own heat doesn't skew the readings
- RS-485 link out via a MAX485/MAX3485 transceiver module

### Tower (mid-mast)
- **ESP32-S3** — receives the anemometer's RS-485 packet, reads the rain
  gauge directly over GPIO, merges everything into one combined packet,
  and sends it down the long RS-485 run to the room
- **KY-003 Hall sensor** — rainfall, pulse counting
- Wiring for the rain gauge: shielded twisted pair, pull-up resistor,
  software debounce, shield grounded at one end only (no Schmitt
  trigger chip needed at this distance)
- A second RS-485 transceiver for the long tower → room run

### Interior (small server room) — see the [`interior/`](./interior) folder
- **Raspberry Pi 4B** — reads the final RS-485 link, parses packets,
  queues them locally (SQLite) as a buffer against network/Proxmox
  outages, and forwards them to Proxmox over HTTP
- Runs headless (CLI-only Debian/Raspberry Pi OS), managed by systemd
- Static internal IP, wired Ethernet to the school's switch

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
firmware/   ESP32-C3 and ESP32-S3 firmware for the tower (coming soon)
```

## Status

- [x] Sensor and radio/wiring architecture finalized (two RS-485 hops)
- [x] Raspberry Pi side written and installable (`interior/`)
- [ ] ESP32-C3 / ESP32-S3 firmware for the new RS-485-based design
- [ ] Proxmox backend (API, database, web UI, graphs, admin panel)
- [ ] 30-day retention + email notification
- [ ] Public subdomain + reverse proxy, deployed with the school's IT admin

## Related

- Original ESP-NOW based prototype: [Morki-Tech/ESPMeteo](https://github.com/Morki-Tech/ESPMeteo)
