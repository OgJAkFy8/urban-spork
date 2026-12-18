#!/bin/bash
# The Nightingale Affair: one-time setup for the Raspberry Pi 4.
#   sudo ./setup/install.sh
# Run this while the Pi still has its normal internet connection.
# It does NOT switch the Pi into party mode. Use ./setup/party.sh on for that.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
GAME="$(cd "$HERE/.." && pwd)"
source "$HERE/settings.sh"

if [ "$EUID" -ne 0 ]; then echo "Please run with sudo."; exit 1; fi
if ! command -v nmcli >/dev/null; then
  echo "NetworkManager (nmcli) not found. Please use Raspberry Pi OS (Trixie or Bookworm)."
  exit 1
fi

echo "== Setting Wi-Fi country to $COUNTRY"
raspi-config nonint do_wifi_country "$COUNTRY" || true
rfkill unblock wifi || true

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

echo "== Installing the game to /opt/nightingale"
mkdir -p /opt/nightingale
cp -r "$GAME/server.py" "$GAME/game_data.py" "$GAME/static" "$GAME/sounds" /opt/nightingale/
[ -f /opt/nightingale/config.json ] || cp "$GAME/config.json" /opt/nightingale/
command -v aplay >/dev/null || apt-get install -y alsa-utils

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
systemctl enable --now nightingale.service
echo "   game server running (and will start on every boot)"

echo "== Turning up the headphone jack"
amixer -c Headphones sset PCM 100% >/dev/null 2>&1 || amixer sset PCM 100% >/dev/null 2>&1 || true

echo "== Creating network profiles"
hotspot nightingale-alpha "$ALPHA_SSID" "$ALPHA_PASS" "$ALPHA_ADDR" 1
link nightingale-link "$LINK_PI"

echo
echo "Done. Nothing has changed on your normal network yet."
echo "When you're ready to switch into party mode:  sudo $HERE/party.sh on"
