#!/bin/bash
# meteo-rpi installer
#
# Usage on the Raspberry Pi:
#   curl -fsSL https://raw.githubusercontent.com/Morki-Tech/MorkiMeteo/main/install.sh | sudo bash
#
# Asks whether this is a fresh install or an update to an existing one,
# then does only the steps that situation needs.

set -euo pipefail

# --- EDIT THIS before pushing to GitHub ---
REPO_URL="https://github.com/Morki-Tech/MorkiMeteo.git"
# ------------------------------------------

INSTALL_DIR="/opt/meteo"
CONFIG_DIR="/etc/meteo"
QUEUE_DIR="/var/lib/meteo"
SERVICE_NAME="meteo-daemon.service"
SYSTEM_USER="meteo"

if [[ $EUID -ne 0 ]]; then
    echo "Run this as root (sudo)." >&2
    exit 1
fi

# --- Ask new vs. update -----------------------------------------------
# Reads from /dev/tty rather than stdin, so this still works when the
# script is run as `curl ... | sudo bash` (stdin is the pipe, not the
# keyboard, in that case).

ALREADY_INSTALLED=false
if [[ -d "$INSTALL_DIR/.git" ]]; then
    ALREADY_INSTALLED=true
fi

MODE=""
if [[ -t 1 ]] && [[ -r /dev/tty ]]; then
    echo ""
    echo "meteo-rpi installer"
    echo "-------------------"
    if $ALREADY_INSTALLED; then
        echo "An existing install was found at $INSTALL_DIR."
    fi
    echo ""
    echo "Is this:"
    echo "  [1] A new Raspberry Pi (first install)"
    echo "  [2] An update to an existing install (pull latest code only)"
    echo ""
    read -r -p "Choose 1 or 2: " CHOICE < /dev/tty
    case "$CHOICE" in
        1) MODE="new" ;;
        2) MODE="update" ;;
        *) echo "Didn't recognise that, assuming 'new'."; MODE="new" ;;
    esac
else
    # Non-interactive (e.g. no TTY available at all): fall back to
    # auto-detecting from whether it's already installed.
    if $ALREADY_INSTALLED; then
        MODE="update"
    else
        MODE="new"
    fi
    echo "No interactive terminal detected -- auto-selected mode: $MODE"
fi

echo ""
echo "==> Mode: $MODE"
echo ""

# --- Fetch/update the code ---------------------------------------------
echo "==> Installing system dependencies..."
apt-get update -qq
apt-get install -y -qq git python3 python3-pip

echo "==> Fetching meteo-rpi code..."
if [[ -d "$INSTALL_DIR/.git" ]]; then
    git -C "$INSTALL_DIR" pull --ff-only
else
    rm -rf "$INSTALL_DIR"
    git clone --depth 1 "$REPO_URL" "$INSTALL_DIR"
fi

echo "==> Installing Python dependencies..."
pip3 install -r "$INSTALL_DIR/requirements.txt" --break-system-packages

echo "==> Installing the 'meteo' command..."
install -m 755 "$INSTALL_DIR/bin/meteo" /usr/local/bin/meteo

echo "==> Installing systemd service..."
cp "$INSTALL_DIR/systemd/$SERVICE_NAME" "/etc/systemd/system/$SERVICE_NAME"
systemctl daemon-reload

if [[ "$MODE" == "new" ]]; then
    echo "==> Creating system user '$SYSTEM_USER'..."
    if ! id "$SYSTEM_USER" &>/dev/null; then
        useradd --system --no-create-home --group dialout "$SYSTEM_USER"
    fi

    echo "==> Setting up directories..."
    mkdir -p "$CONFIG_DIR" "$QUEUE_DIR"
    chown -R "$SYSTEM_USER:$SYSTEM_USER" "$QUEUE_DIR"

    echo "==> Installing default config..."
    if [[ ! -f "$CONFIG_DIR/config.json" ]]; then
        cp "$INSTALL_DIR/config/config.json.example" "$CONFIG_DIR/config.json"
        echo "    -> Wrote default config to $CONFIG_DIR/config.json"
    else
        echo "    -> Config already exists, leaving it untouched."
    fi

    systemctl enable "$SERVICE_NAME"

    echo ""
    echo "==> Done. First-time setup finished."
    echo ""
    echo "Next steps:"
    echo "  1. Edit $CONFIG_DIR/config.json (serial port, Proxmox URL, API token)"
    echo "  2. Start the service:   systemctl start $SERVICE_NAME"
    echo "  3. Check it's running:  meteo status"

else
    echo "==> Code and dependencies updated."
    echo "==> Restarting the service to pick up the changes..."
    systemctl restart "$SERVICE_NAME"
    sleep 1
    systemctl --no-pager status "$SERVICE_NAME" || true
    echo ""
    echo "==> Done. Update finished, service restarted."
    echo "    Run 'meteo status' to double-check."
fi
