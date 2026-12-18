#!/usr/bin/env python3
"""Make the printable envelope cards (cards/cards.html) from setup/settings.sh.

    pip install qrcode
    python3 tools/make_cards.py
Then open cards/cards.html in a browser and print it (or save as PDF).
Cards alternate ALPHA, BRAVO, ALPHA, BRAVO..., so for any table size, deal from the
top of the stack and the two stations stay balanced.
"""
import io, os, re, sys

try:
    import qrcode
    import qrcode.image.svg
except ImportError:
    sys.exit("Please run:  pip install qrcode")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARDS = 8

S = {}
for line in open(os.path.join(ROOT, "setup", "settings.sh")):
    m = re.match(r'(\w+)="([^"]*)"', line)
    if m:
        S[m[1]] = m[2]
ALPHA_URL = "http://" + S["ALPHA_ADDR"].split("/")[0] + "/"
BRAVO_URL = "http://" + S["LINK_PI"].split("/")[0] + "/"


def svg(data):
    img = qrcode.make(data, image_factory=qrcode.image.svg.SvgPathImage, box_size=10, border=1)
    b = io.BytesIO()
    img.save(b)
    s = b.getvalue().decode()
    return s[s.index("<svg"):]


def esc(v):
    return re.sub(r'([\\;,:"])', r"\\\1", v)


nets = [(S["ALPHA_SSID"], S["ALPHA_PASS"], ALPHA_URL), (S["BRAVO_SSID"], S["BRAVO_PASS"], BRAVO_URL)]
cards = []
for i in range(CARDS):
    ssid, pw, url = nets[i % 2]
    wifi = f"WIFI:T:WPA;S:{esc(ssid)};P:{esc(pw)};;"
    cards.append(f'''<div class="card">
<div class="top"><span>THE NIGHTINGALE AFFAIR</span><span>VIENNA &middot; 1963</span></div>
<div class="h">Your orders</div>
<ol><li>Turn on <b>Airplane Mode</b>, then turn <b>Wi-Fi</b> back on.</li>
<li>Scan code <b>1</b> with your camera to tune in.<br><i>If asked, choose to stay connected without internet.</i></li>
<li>Scan code <b>2</b> to open your secure channel, then tap the yellow bar to turn on your chime.</li></ol>
<div class="qrs"><div><div class="q">{svg(wifi)}</div><div class="cap">1 &middot; TUNE IN</div></div>
<div><div class="q">{svg(url)}</div><div class="cap">2 &middot; OPEN CHANNEL</div></div></div>
<div class="fine">Code not working? Wi-Fi: {ssid} &middot; password {pw} &middot; then open {url}</div>
<div class="burn">Show this card to no one. Burn after reading.</div>
</div>''')

html = f'''<!DOCTYPE html><html><head><meta charset="utf-8"><title>Nightingale cards</title><style>
@page {{ size: letter; margin: 0.4in; }}
body {{ margin:0; font-family: "Courier New", monospace; color:#1d1a16; }}
.grid {{ display:grid; grid-template-columns: 1fr 1fr; gap: 0.2in; }}
.card {{ border: 1.5px dashed #8a7d63; padding: 0.18in 0.2in; height: 3.15in; box-sizing:border-box; background:#f4ecda;
        position:relative; break-inside: avoid; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
.top {{ display:flex; justify-content:space-between; font-size:7.5pt; letter-spacing:.18em; color:#a3241b; }}
.h {{ font-family: Georgia, serif; font-size: 15pt; margin: 3pt 0 2pt; }}
ol {{ margin: 0 0 4pt 14pt; padding:0; font-size: 7.4pt; line-height:1.28; }}
ol i {{ color:#6d6350; }}
.qrs {{ display:flex; justify-content:space-around; text-align:center; }}
.q svg {{ width: 1.0in; height: 1.0in; }}
.cap {{ font-size: 7pt; letter-spacing: .12em; margin-top: 1pt; }}
.fine {{ font-size: 5.6pt; color:#6d6350; margin-top:3pt; line-height:1.25; }}
.burn {{ position:absolute; bottom:0.1in; right:0.2in; font-size:6.5pt; color:#a3241b; letter-spacing:.06em; }}
</style></head><body><div class="grid">{"".join(cards)}</div></body></html>'''

out = os.path.join(ROOT, "cards", "cards.html")
open(out, "w").write(html)
print(f"Wrote {out} ({CARDS} cards). Open it in a browser and print, or save as PDF.")
