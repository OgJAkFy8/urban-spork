# The Nightingale Affair: setup guide

A seated spy dinner for 4 to 8 guests. One or two of them are moles. The house deals the roles, sends the evidence, rings the chimes, and counts the votes, so the host plays like everyone else.

## What you need

- **Raspberry Pi 4**: runs the game, broadcasts `STATION_ALPHA`, and plays the chimes.
- **GL.iNet travel router**: broadcasts `STATION_BRAVO`.
- **A short Ethernet cable** from the router's **WAN** port to the Pi 4.
- **A small powered speaker** plugged into the Pi 4's headphone jack.
- `cards/Nightingale_cards.pdf`, printed and cut out. There are eight cards, alternating ALPHA and BRAVO; seal one per guest in identical envelopes.

```
 phones ))) STATION_ALPHA ))) [ Raspberry Pi 4 ] ==cable== [ GL.iNet router ] ((( STATION_BRAVO ((( phones
                                   |  speaker
```

## Step 1: Put Raspberry Pi OS on the Pi 4

Use **Raspberry Pi OS Lite (64-bit)**. It's the version without a desktop, which is all the game needs.

1. On your computer, install **Raspberry Pi Imager** from raspberrypi.com/software and insert the Pi's microSD card.
2. Choose **Raspberry Pi 4** → **Raspberry Pi OS (other)** → **Raspberry Pi OS Lite (64-bit)** → your SD card.
3. When Imager offers to customize settings, fill them in:
   - a username and password
   - your **home Wi-Fi** name and password, so the Pi can download things during setup
   - your Wi-Fi country
   - **turn on SSH**, so you can control the Pi from your computer
4. Write the card, put it in the Pi 4, and power it on. After a couple of minutes, connect from your computer with `ssh <username>@<pi-name>.local`.

Any Raspberry Pi OS from Bookworm onward works, because the setup relies on NetworkManager, which these versions use.

## Step 2: Install the game on the Pi 4

While the Pi is still on your home Wi-Fi, connect to it with SSH and run:

```
curl -sSL https://raw.githubusercontent.com/OgJAkFy8/urban-spork/main/install.sh | sudo bash
```

This downloads the game, installs it, starts it automatically on every boot, prepares the party network, and adds a `nightingale` command for everything else. It doesn't change your normal Wi-Fi unless you say yes when it asks about party mode.

Outside the US, set your Wi-Fi country by adding it in front of `bash`:
```
curl -sSL https://raw.githubusercontent.com/OgJAkFy8/urban-spork/main/install.sh | sudo NG_COUNTRY=GB bash
```

**Prefer not to pipe a script into bash?** Download it, read it, then run it:
```
curl -sSLO https://raw.githubusercontent.com/OgJAkFy8/urban-spork/main/install.sh
less install.sh
sudo bash install.sh
```

**The `nightingale` command:**

| Command | What it does |
|---|---|
| `sudo nightingale on` | Party mode on: broadcast STATION_ALPHA (stays on after reboots) |
| `sudo nightingale off` | Party mode off: back to your home Wi-Fi |
| `sudo nightingale status` | Show the network profiles and the game server |
| `sudo nightingale chime` | Play the chime to test the speaker |
| `sudo nightingale restart` | Restart the game server |
| `sudo nightingale logs` | Show the game server's recent log |
| `sudo nightingale update` | Install the latest version (needs internet, so use `off` first) |
| `sudo nightingale uninstall` | Remove everything from the Pi |

## Step 3: Set up the GL.iNet router

Join the router's own Wi-Fi (the name and password are on its label), then open `http://192.168.8.1` and set an admin password.

1. **Wireless → 2.4 GHz Wi-Fi:**
   - Network name (SSID): `STATION_BRAVO`
   - Password: `sacher-signal-862`
   - Security: **WPA2-PSK**
   - Channel: **11**
   - Turn **off** the guest Wi-Fi, and any 5 GHz Wi-Fi if your model has it.
2. **Internet → Ethernet / Cable → Static IP:**
   - IP address: `10.10.0.3`
   - Netmask: `255.255.255.0`
   - Gateway: `10.10.0.2`
   - DNS: `10.10.0.2`
3. Save. The router will say it has no internet. That's expected.

These values must match the cards. If you ever change them, change `setup/settings.sh` too and regenerate the cards.

## Step 4: Switch the Pi into party mode

On the Pi:
```
sudo nightingale on
```
Your SSH session will freeze, because the Pi just stopped using your home Wi-Fi. That's expected. From now on, the Pi goes straight into party mode every time it boots.

To get back in afterwards, join `STATION_ALPHA` from your computer and run `ssh <username>@10.10.1.1`.

To return the Pi to normal: `sudo nightingale off`.

## Step 5: Rehearse (10 minutes, do it before the night)

1. Connect the Ethernet cable from the router's **WAN** port to the Pi 4, and plug the speaker into the Pi.
2. Power on both and wait about a minute.
3. Scan an **ALPHA** card with your phone. The sign-in page should say *tuned to STATION ALPHA*.
4. Scan a **BRAVO** card. It should say *tuned to STATION BRAVO*.
5. Test the speaker: from a laptop on STATION_ALPHA, `ssh` in and run `sudo nightingale chime`.

If BRAVO says your phone isn't on a game network, check that the cable is in the router's WAN port, not its LAN port, and that the router's static IP is exactly `10.10.0.3`.

Before the real game, open `http://10.10.1.1/admin` (PIN `1963`) and press **Reset game** to clear your rehearsal.

## On the night

1. Before guests sit down, power on the Pi and the router.
2. Take one card per guest, using a mix of ALPHA and BRAVO (for an odd number, one station gets the extra card). Seal them in envelopes, shuffle, and put one at each place.
3. Everyone turns on Airplane Mode, turns Wi-Fi back on, scans code 1, then code 2, and signs in with their first name.
4. When everyone has signed in, anyone presses **Begin the evening**. (The table fills at the number of guests set on the host page; see below.) The first chime rings, and everyone reads their character introduction aloud.
5. After that, a chime rings at a random point every 9 to 12 minutes. When it does, everyone picks up their phone, reads, and puts it face down when the channel closes.

**Phone chimes:** once guests are signed in, a yellow bar at the top of their page says *Tap here to turn on your chime*. One tap and the phone plays the chime (and vibrates, on Android) at every transmission, so the speaker on the Pi becomes optional. For this to work:
- The game page has to stay open. The page tries to keep the screen awake, so phones can lie face down with the screen on.
- Phones should be off silent mode, with the volume up.
- If a guest reloads the page, they need to tap the yellow bar again.

**Guest list:** on the host page, before the game starts, you can:
- **Set the number of guests** (4 to 8) ahead of time. The Begin button unlocks once that many have signed in.
- **Close the guest list** with whoever has joined so far, if someone doesn't show up.
- **Close list & begin** to do both in one step.
- **Choose the number of moles:** *Auto* gives 1 mole for 4–5 guests and 2 for 6–8, or pick 1 or 2 yourself.

The game won't start if everyone is on the same station, because each station hears different evidence.

**Host controls:** `http://10.10.1.1/admin` (PIN `1963`; you can change it in `config.json`). From there you can pause, ring the next chime early, rescue a guest whose phone lost the page, or reset. The page never shows roles or evidence, so the host can still play.

## Game summary

| Chime | What happens |
|---|---|
| 1 | Briefing: character and secret role. Everyone reads their intro aloud. |
| 2–5 | Transmissions 1–4. Network bulletin, plus private clues and microfilm leads. |
| 3+ | Polygraph unlocked (everyone, once). |
| 4–5 | Moles can send one forged cable each. |
| 6 | Final cable plus the accusation. Everyone votes for as many guests as there are moles. |

- **ALPHA** hears where people were at 9 p.m. and who smokes. **BRAVO** hears about Russian, travel, and glasses. Neither network can solve it alone.
- **Loyal agents win** if exactly the moles are arrested, unless the moles then guess where the microfilm is hidden.
- **Moles win** if either of them escapes, if an innocent guest is arrested, or if they find the microfilm after arrest.

## Adjusting things

Edit `/opt/nightingale/config.json` on the Pi, then run `sudo nightingale restart`:
- `interval_min_s` / `interval_max_s`: time between chimes (540–720 = 9–12 minutes)
- `window_round_s`: how long the channel stays open after each chime
- `lock_between_windows`: set to `false` to let phones show evidence at any time
- `admin_pin`: the host page PIN

## Changing network names or passwords

Edit `setup/settings.sh` in this repository (the Pi installs from GitHub, so commit the change there), then regenerate the cards so their QR codes match:
```
pip install qrcode
python3 tools/make_cards.py
```
Open `cards/cards.html` in a browser and print it. On the Pi, run `sudo nightingale update --reset-network` so the Pi's network uses the new settings, and update the router's Wi-Fi to match.

## Trying it on a computer first

You don't need the Pi to try the game. On any computer with Python 3:
```
python3 server.py --test
```
Then open one browser tab per test guest: `http://localhost:8080/?p=1`, `?p=2`, and so on. Set the guest count on `http://localhost:8080/admin` (PIN `1963`). In test mode, you pick ALPHA or BRAVO on the sign-in screen, and the clock runs 20 times faster (about 30 seconds between chimes).

## Troubleshooting

- **A phone keeps leaving the network:** that phone isn't in Airplane Mode, or it switched back to your home Wi-Fi. Turn on Airplane Mode, turn Wi-Fi on, and tell it to stay connected without internet.
- **A guest's page reset:** on the admin page, release their seat, then they sign in with the exact same name.
- **A phone doesn't chime:** the guest needs to tap the yellow bar (again after any reload), keep the game page open and on screen, and take the phone off silent.
- **No chime from the Pi:** check that the speaker is on and plugged into the Pi's headphone jack, not HDMI. Try `sudo nightingale chime`.
- **The Pi restarts mid-game:** the game saves its state constantly, so after it boots everyone's page picks up where it left off.
