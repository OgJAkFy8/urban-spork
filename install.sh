#!/usr/bin/env bash
# The Nightingale Affair: one-line installer for a Raspberry Pi.
#
#   curl -sSL https://raw.githubusercontent.com/OgJAkFy8/urban-spork/main/install.sh | sudo bash
#
# Options (put them after "bash -s --"):
#   --party           switch into party mode as soon as the install finishes
#   --reset-network   rebuild the STATION_ALPHA and cable profiles from setup/settings.sh
#   --uninstall       remove the game, its service, and its network profiles
# Environment:
#   NG_COUNTRY=GB     Wi-Fi country code (default: US)
#   NG_BRANCH=main    which branch of the repository to install
#
# Everything lives inside main(), so a half-downloaded script can't run partway.

main() {
  set -euo pipefail
  local REPO="OgJAkFy8/urban-spork"
  local BRANCH="${NG_BRANCH:-main}"
  local PARTY=0 UNINSTALL=0 INSTALL_ARGS=()

  for arg in "$@"; do
    case "$arg" in
      --party) PARTY=1 ;;
      --uninstall) UNINSTALL=1 ;;
      --reset-network) INSTALL_ARGS+=("--reset-network") ;;
      *) echo "Unknown option: $arg"; exit 1 ;;
    esac
  done

  cat <<'BANNER'

   ===============================================
     THE NIGHTINGALE AFFAIR  ·  Vienna, 1963
     A Wi-Fi spy dinner for six
   ===============================================

BANNER

  if [ "$(id -u)" -ne 0 ]; then
    echo "Please run as root, for example:"
    echo "  curl -sSL https://raw.githubusercontent.com/$REPO/$BRANCH/install.sh | sudo bash"
    exit 1
  fi

  if [ "$UNINSTALL" -eq 1 ]; then
    if [ -x /opt/nightingale/setup/uninstall.sh ]; then
      /opt/nightingale/setup/uninstall.sh
    else
      echo "The Nightingale Affair doesn't appear to be installed."
    fi
    exit 0
  fi

  # ---- checks
  if [ -r /etc/os-release ]; then
    # shellcheck disable=SC1091
    . /etc/os-release
    echo "System: ${PRETTY_NAME:-unknown}"
  fi
  if ! grep -qi "raspberry pi" /proc/device-tree/model 2>/dev/null; then
    echo "Warning: this doesn't look like a Raspberry Pi. Continuing anyway."
  else
    echo "Board:  $(tr -d '\0' < /proc/device-tree/model)"
  fi
  if ! command -v nmcli >/dev/null 2>&1; then
    echo
    echo "NetworkManager (nmcli) wasn't found. Please install Raspberry Pi OS Lite"
    echo "(Bookworm or newer) with Raspberry Pi Imager, then run this again."
    exit 1
  fi
  if ! command -v curl >/dev/null 2>&1 || ! command -v tar >/dev/null 2>&1; then
    apt-get update -qq && apt-get install -y -qq curl tar
  fi

  # ---- download
  local TMP
  TMP="$(mktemp -d)"
  trap 'rm -rf "$TMP"' EXIT
  echo
  local SRC
  if [ -n "${NG_SOURCE:-}" ]; then   # install from a local copy (for testing)
    SRC="$NG_SOURCE"
  else
  echo "== Downloading the game ($REPO, branch $BRANCH)"
  if ! curl -fsSL "https://github.com/$REPO/archive/refs/heads/$BRANCH.tar.gz" -o "$TMP/game.tar.gz"; then
    echo "Download failed. Is the Pi connected to the internet?"
    echo "(If it's in party mode, run 'sudo nightingale off' first.)"
    exit 1
  fi
  tar -xzf "$TMP/game.tar.gz" -C "$TMP"
  SRC="$(find "$TMP" -mindepth 1 -maxdepth 1 -type d | head -n 1)"
  fi
  if [ ! -x "$SRC/setup/install.sh" ]; then
    chmod +x "$SRC"/setup/*.sh 2>/dev/null || true
  fi

  # ---- install
  "$SRC/setup/install.sh" "${INSTALL_ARGS[@]+"${INSTALL_ARGS[@]}"}"

  # ---- party mode?
  if [ "$PARTY" -eq 0 ] && (: < /dev/tty) 2>/dev/null; then
    echo
    echo "Switch into party mode now? The Pi will stop using your home Wi-Fi and"
    echo "start broadcasting STATION_ALPHA. An SSH session over Wi-Fi will drop."
    local REPLY=""
    read -r -p "Party mode now? [y/N] " REPLY < /dev/tty || REPLY=""
    case "$REPLY" in y|Y|yes|YES) PARTY=1 ;; esac
  fi

  echo
  echo "Installed. Useful commands:"
  echo "  sudo nightingale on        party mode on (and on every boot)"
  echo "  sudo nightingale off       back to your home Wi-Fi"
  echo "  sudo nightingale status    show what's running"
  echo "  sudo nightingale chime     test the speaker"
  echo "  sudo nightingale update    get the latest version (needs internet)"
  echo
  echo "In party mode, phones on STATION_ALPHA open http://10.10.1.1/"
  echo "Host controls: http://10.10.1.1/admin"
  echo "Set up the GL.iNet router for STATION_BRAVO as described in the README."

  if [ "$PARTY" -eq 1 ]; then
    echo
    /opt/nightingale/setup/party.sh on
  fi
}

main "$@"
