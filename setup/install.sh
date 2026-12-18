#!/bin/bash
# The Nightingale Affair: setup for the Raspberry Pi 4.
# Usually run for you by the one-line installer:
#   curl -sSL https://raw.githubusercontent.com/OgJAkFy8/urban-spork/main/install.sh | sudo bash
# Or from a copy of the repository:
#   sudo ./setup/install.sh [--reset-network]
# Safe to run again to update. It keeps your config.json, and it keeps your network
# profiles (and party mode) unless you pass --reset-network.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
GAME="$(cd "$HERE/.." && pwd)"
# shellcheck source=settings.sh
source "$HERE/settings.sh"
COUNTRY="${NG_COUNTRY:-$COUNTRY}"
RESET_NET=0
[ "$1" = "--reset-network" ] && RESET_NET=1

if [ "$EUID" -ne 0 ]; then echo "Please run with sudo."; exit 1; fi
if ! command -v nmcli >/dev/null; then
  echo "NetworkManager (nmcli) not found. Please use Raspberry Pi OS (Bookworm or newer)."
  exit 1
fi

echo "== Checking packages"
NEED=()
command -v python3 >/dev/null || NEED+=(python3)
command -v aplay >/dev/null || NEED+=(alsa-utils)
if [ ${#NEED[@]} -gt 0 ]; then
  apt-get update -qq && apt-get install -y -qq "${NEED[@]}"
fi

echo "== Setting Wi-Fi country to $COUNTRY"
raspi-config nonint do_wifi_country "$COUNTRY" >/dev/null 2>&1 || true
rfkill unblock wifi 2>/dev/null || true

echo "== Installing the game to /opt/nightingale"
mkdir -p /opt/nightingale
rm -rf /opt/nightingale/static /opt/nightingale/sounds /opt/nightingale/setup
cp -R "$GAME/server.py" "$GAME/game_data.py" "$GAME/static" "$GAME/sounds" "$GAME/setup" /opt/nightingale/
cp "$GAME/README.md" /opt/nightingale/ 2>/dev/null || true
[ -f /opt/nightingale/config.json ] || cp "$GAME/config.json" /opt/nightingale/
chmod +x /opt/nightingale/setup/*.sh /opt/nightingale/setup/nightingale
install -m 755 /opt/nightingale/setup/nightingale /usr/local/bin/nightingale

cat > /etc/systemd/system/nightingale.service <<EOF
[Unit]
Description=The Nightingale Affair game server
After=network.target

[Service]
WorkingDirectory=/opt/nightingale
ExecStart=/usr/bin/python3 /opt/nightingale/server.py
Restart=always
RestartSec=2

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable nightingale.service >/dev/null 2>&1
systemctl restart nightingale.service
echo "   game server running (and will start on every boot)"

echo "== Turning up the headphone jack"
amixer -c Headphones sset PCM 100% >/dev/null 2>&1 || amixer sset PCM 100% >/dev/null 2>&1 || true

hotspot () {  # name ssid pass addr channel
  nmcli con delete "$1" >/dev/null 2>&1 || true
  nmcli con add type wifi ifname wlan0 con-name "$1" autoconnect no ssid "$2" \
    802-11-wireless.mode ap 802-11-wireless.band bg 802-11-wireless.channel "$5" \
    ipv4.method shared ipv4.addresses "$4" ipv6.method disabled \
    wifi-sec.key-mgmt wpa-psk wifi-sec.psk "$3" \
    wifi-sec.proto rsn wifi-sec.pairwise ccmp wifi-sec.group ccmp wifi-sec.pmf disable >/dev/null
  echo "   created hotspot profile $1 ($2)"
}
link () {  # name addr
  nmcli con delete "$1" >/dev/null 2>&1 || true
  nmcli con add type ethernet ifname eth0 con-name "$1" autoconnect no \
    ipv4.method manual ipv4.addresses "$2" ipv6.method disabled >/dev/null
  echo "   created cable profile $1 ($2)"
}
exists () { nmcli -t -f NAME con show | grep -qx "$1"; }

echo "== Network profiles"
if [ "$RESET_NET" -eq 1 ] || ! exists nightingale-alpha; then
  hotspot nightingale-alpha "$ALPHA_SSID" "$ALPHA_PASS" "$ALPHA_ADDR" 1
else
  echo "   kept existing nightingale-alpha (use --reset-network to rebuild it)"
fi
if [ "$RESET_NET" -eq 1 ] || ! exists nightingale-link; then
  link nightingale-link "$LINK_PI"
else
  echo "   kept existing nightingale-link"
fi

echo
echo "Done. Your normal network hasn't been changed."
echo "When you're ready for the party:  sudo nightingale on"
