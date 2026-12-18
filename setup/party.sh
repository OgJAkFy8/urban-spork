#!/bin/bash
# Switch a Pi in or out of party mode.
#   sudo ./setup/party.sh on       start broadcasting (and every boot after this)
#   sudo ./setup/party.sh off      back to your normal home Wi-Fi
#   sudo ./setup/party.sh status
#   sudo ./setup/party.sh chime    play the chime
# Warning: if you're connected over Wi-Fi SSH, "on" will drop your session.
# Reconnect by joining STATION_ALPHA and using ssh to 10.10.1.1.
set -e
if [ "$EUID" -ne 0 ]; then echo "Please run with sudo."; exit 1; fi
PROFILES=$(nmcli -t -f NAME con show | grep '^nightingale-' || true)
if [ -z "$PROFILES" ]; then echo "Run setup/install.sh first."; exit 1; fi

case "$1" in
  on)
    for p in $PROFILES; do
      nmcli con mod "$p" connection.autoconnect yes connection.autoconnect-priority 100
    done
    echo "Party mode ON. Bringing up the network (an SSH session over Wi-Fi will drop now)."
    for p in $PROFILES; do nohup nmcli con up "$p" >/dev/null 2>&1 & done
    sleep 8
    nmcli -t -f NAME,DEVICE con show --active | grep nightingale || echo "(Cable link comes up once the Ethernet cable is plugged in.)"
    ;;
  off)
    for p in $PROFILES; do
      nmcli con mod "$p" connection.autoconnect no connection.autoconnect-priority 0
      nmcli con down "$p" >/dev/null 2>&1 || true
    done
    echo "Party mode OFF. Reconnecting to your normal network."
    nmcli device connect wlan0 >/dev/null 2>&1 || true
    ;;
  status)
    nmcli -f NAME,DEVICE,AUTOCONNECT con show | grep -E 'NAME|nightingale'
    systemctl is-active nightingale.service >/dev/null 2>&1 && echo "Game server: running" || echo "Game server: NOT running"
    ;;
  chime)
    aplay -q -D plughw:CARD=Headphones /opt/nightingale/sounds/chime.wav || aplay -q /opt/nightingale/sounds/chime.wav
    ;;
  *) echo "Usage: sudo $0 on|off|status|chime"; exit 1 ;;
esac
