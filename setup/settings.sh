# shellcheck shell=bash disable=SC2034
# Settings for the game network. Change these before running install.sh.
# If you change a network name or password, the printed cards must be regenerated.
COUNTRY="US"                       # two-letter Wi-Fi country code

# Broadcast by the Raspberry Pi 4
ALPHA_SSID="STATION_ALPHA"
ALPHA_PASS="danube-cipher-417"
ALPHA_ADDR="10.10.1.1/24"

# Broadcast by the GL.iNet travel router (typed into its settings page, see README)
BRAVO_SSID="STATION_BRAVO"
BRAVO_PASS="sacher-signal-862"

# The Ethernet cable between the Pi 4 and the router's WAN port
LINK_PI="10.10.0.2/24"             # Pi 4 end
ROUTER_WAN_IP="10.10.0.3"          # router end (static IP on the router's Internet/WAN page)
