#!/bin/bash
# Remove The Nightingale Affair from this Pi:  sudo nightingale uninstall
set -e
if [ "$EUID" -ne 0 ]; then echo "Please run with sudo."; exit 1; fi

echo "== Stopping the game server"
systemctl disable --now nightingale.service >/dev/null 2>&1 || true
rm -f /etc/systemd/system/nightingale.service
systemctl daemon-reload || true

echo "== Removing network profiles"
for p in $(nmcli -t -f NAME con show 2>/dev/null | grep '^nightingale-' || true); do
  nmcli con delete "$p" >/dev/null 2>&1 || true
  echo "   removed $p"
done
nmcli device connect wlan0 >/dev/null 2>&1 || true

echo "== Removing files"
rm -f /usr/local/bin/nightingale
rm -rf /opt/nightingale

echo "Done. The Pi is back to normal."
