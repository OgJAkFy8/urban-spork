"""Story content and clue logic for The Nightingale Affair."""
from itertools import combinations
import random

ROOMS = ["Library", "Garden", "Ballroom"]

CHARACTERS = [
    {
        "id": "irina", "name": "Countess Irina Valenti", "title": "Art dealer",
        "room": "Library", "smoker": True, "russian": True, "car": True, "glasses": False,
        "intro": "I deal in paintings that are not always where their owners believe them to be. "
                 "I arrived by car, I smoke far too much, and my Russian is better than my German. "
                 "At nine o'clock I was in the Library, admiring a very questionable Klimt.",
    },
    {
        "id": "hugh", "name": "Colonel Hugh Ashby", "title": "Military attaché",
        "room": "Garden", "smoker": True, "russian": False, "car": True, "glasses": True,
        "intro": "Thirty years in uniform, and I still can't read a menu without my spectacles. "
                 "My driver brought me by car. I don't speak a word of Russian, thank God. "
                 "At nine I was in the Garden, enjoying a cigar away from all of you.",
    },
    {
        "id": "margit", "name": "Dr. Margit Kessler", "title": "Physicist",
        "room": "Library", "smoker": False, "russian": True, "car": False, "glasses": True,
        "intro": "I worked beside Nightingale for six years, and I am as worried as anyone. "
                 "I came on the evening train from Salzburg. I never smoke, I wear glasses, "
                 "and I read Russian journals for my work. At nine I was in the Library.",
    },
    {
        "id": "teodor", "name": "Teodor Brandt", "title": "Journalist",
        "room": "Ballroom", "smoker": True, "russian": True, "car": False, "glasses": False,
        "intro": "I write about this city's secrets, so naturally nobody tells me any. "
                 "I took the train, I smoke like a chimney, and I learned Russian in Prague. "
                 "At nine I was in the Ballroom, listening to the band and to everyone else.",
    },
    {
        "id": "celia", "name": "Lady Celia Moreau", "title": "Socialite",
        "room": "Garden", "smoker": False, "russian": False, "car": False, "glasses": False,
        "intro": "Darling, I go to every party in Vienna, and this one was meant to be dull. "
                 "I came by train, because trains are romantic. I don't smoke, I don't wear glasses, "
                 "and I don't speak Russian. At nine I was in the Garden, looking at the stars.",
    },
    {
        "id": "viktor", "name": "Viktor Hale", "title": "Banker",
        "room": "Ballroom", "smoker": False, "russian": True, "car": True, "glasses": True,
        "intro": "I keep other people's money safe, and their secrets safer. "
                 "My car is parked outside. I don't smoke, I wear reading glasses, "
                 "and Russian is useful in my line of work. At nine I was in the Ballroom.",
    },
]
CHAR = {c["id"]: c for c in CHARACTERS}
CHAR_IDS = [c["id"] for c in CHARACTERS]
PAIRS = [tuple(sorted(p)) for p in combinations(CHAR_IDS, 2)]

MICROFILM_SPOTS = [
    "Inside the grandfather clock in the hall",
    "Under the false bottom of the cigar humidor",
    "Rolled inside the curtain rod in the Library",
    "Beneath the music stand of the piano",
    "In the hollow heel of the Ambassador's riding boot",
    "Behind the portrait of Empress Maria Theresa",
]

SOURCES = [
    "Cable from London", "Informant report", "The doorman", "Intercepted radio",
    "The Ambassador's driver", "The coat-check attendant", "A waiter", "Surveillance log",
]

# Which kinds of evidence each Wi-Fi network's informants report.
NETWORK_CATEGORIES = {"alpha": ["room", "smoker"], "bravo": ["russian", "car", "glasses"]}
NETWORK_LABEL = {"alpha": "STATION ALPHA", "bravo": "STATION BRAVO"}

ATTR_TEXT = {
    "smoker": ["Both moles are smokers.", "Neither mole smokes.", "Exactly one mole smokes.",
               "At least one mole smokes.", "At least one mole does not smoke."],
    "russian": ["Both moles speak Russian.", "Neither mole speaks Russian.",
                "Exactly one mole speaks Russian.", "At least one mole speaks Russian.",
                "At least one mole does not speak Russian."],
    "car": ["Both moles arrived by car.", "Both moles arrived by train.",
            "One mole came by car, the other by train.", "At least one mole arrived by car.",
            "At least one mole arrived by train."],
    "glasses": ["Both moles wear glasses.", "Neither mole wears glasses.",
                "Exactly one mole wears glasses.", "At least one mole wears glasses.",
                "At least one mole does not wear glasses."],
}


def _build_statements():
    out = {}
    for r in ROOMS:
        def cnt(p, r=r):
            return sum(CHAR[x]["room"] == r for x in p)
        out[f"room_both_{r}"] = ("room", f"Both moles were in the {r} at nine o'clock.", lambda p, c=cnt: c(p) == 2)
        out[f"room_none_{r}"] = ("room", f"Neither mole was in the {r} at nine o'clock.", lambda p, c=cnt: c(p) == 0)
        out[f"room_one_{r}"] = ("room", f"Exactly one mole was in the {r} at nine o'clock.", lambda p, c=cnt: c(p) == 1)
        out[f"room_some_{r}"] = ("room", f"At least one mole was in the {r} at nine o'clock.", lambda p, c=cnt: c(p) >= 1)
    for a, texts in ATTR_TEXT.items():
        def cnt(p, a=a):
            return sum(bool(CHAR[x][a]) for x in p)
        tests = [lambda n: n == 2, lambda n: n == 0, lambda n: n == 1, lambda n: n >= 1, lambda n: n <= 1]
        for i, (t, test) in enumerate(zip(texts, tests)):
            out[f"{a}_{i}"] = (a, t, lambda p, c=cnt, test=test: test(c(p)))
    stmts = {}
    for sid, (cat, text, fn) in out.items():
        elim = sum(not fn(p) for p in PAIRS)
        if 0 < elim < len(PAIRS):
            stmts[sid] = {"id": sid, "cat": cat, "text": text, "fn": fn, "elim": elim}
    return stmts


STATEMENTS = _build_statements()


def _mask(fn):
    return sum(1 << i for i, p in enumerate(PAIRS) if fn(p))


for _s in STATEMENTS.values():
    _s["mask"] = _mask(_s["fn"])
ALL_MASK = (1 << len(PAIRS)) - 1


def count(ids):
    m = ALL_MASK
    for i in ids:
        m &= STATEMENTS[i]["mask"]
    return bin(m).count("1")


def candidates(ids):
    m = ALL_MASK
    for i in ids:
        m &= STATEMENTS[i]["mask"]
    return [p for k, p in enumerate(PAIRS) if m >> k & 1]


def generate(mole_chars, players, rounds, rng=random):
    """players: list of dicts {token, net, role}. Returns the secret evidence plan.

    Each network bulletin per round = one main clue + one weak 'filler' clue.
    A mole's forged cable replaces a filler, so the real trail always survives.
    """
    M = tuple(sorted(mole_chars))
    true_ids = [s for s, v in STATEMENTS.items() if v["fn"](M)]
    false_ids = [s for s in STATEMENTS if s not in true_ids]
    by_net = {n: [s for s in true_ids if STATEMENTS[s]["cat"] in cats] for n, cats in NETWORK_CATEGORIES.items()}
    weak = {n: [s for s in by_net[n] if STATEMENTS[s]["elim"] <= 3] or by_net[n] for n in by_net}
    final = rounds + 1
    caps = {1: 4, 2: 7, 3: 9}
    priv_rounds = [r for r in (1, 2, 3) if r <= rounds]
    loyal = [p for p in players if p["role"] == "loyal"]

    for _ in range(200000):
        main, filler = {}, {}
        for n, pool in by_net.items():
            main[n], filler[n] = {}, {}
            used, used_f = set(), set()
            for r in range(1, final + 1):
                cap = caps.get(r, 14)
                choices = [s for s in pool if STATEMENTS[s]["elim"] <= cap and s not in used] or pool
                main[n][r] = rng.choice(choices)
                used.add(main[n][r])
                fill = [s for s in weak[n] if s != main[n][r] and s not in used_f] or \
                       [s for s in weak[n] if s != main[n][r]] or weak[n]
                filler[n][r] = rng.choice(fill)
                used_f.add(filler[n][r])
        private = {}
        for p in players:
            private[p["token"]] = {}
            for r in priv_rounds:
                cap = 4 if p["role"] == "mole" else caps.get(r, 9)
                private[p["token"]][r] = rng.choice([s for s in true_ids if STATEMENTS[s]["elim"] <= cap])

        def info(upto, loyal_only=False, fillers=True):
            ids = [main[n][r] for n in main for r in range(1, upto + 1)]
            if fillers:
                ids += [filler[n][r] for n in filler for r in range(1, upto + 1)]
            for p in players:
                if loyal_only and p["role"] == "mole":
                    continue
                ids += [s for r, s in private[p["token"]].items() if r <= upto]
            return ids

        if count(info(1)) < 6:
            continue
        if rounds >= 2 and count(info(2)) < 3:
            continue
        if rounds >= 3 and count(info(3)) < 2:
            continue
        if count(info(final, loyal_only=True, fillers=False)) != 1:
            continue
        if any(count(list(main[n].values()) + list(filler[n].values())) < 2 for n in main):
            continue
        break
    else:
        raise RuntimeError("could not generate evidence")

    spot = rng.randrange(len(MICROFILM_SPOTS))
    others = [i for i in range(len(MICROFILM_SPOTS)) if i != spot]
    rng.shuffle(others)
    film = {p["token"]: {} for p in loyal}
    film_rounds = [r for r in (2, 4) if r <= rounds] or [1]
    order = [p["token"] for p in loyal]
    rng.shuffle(order)
    k = 0
    for r in film_rounds:
        for tok in order:
            if k < len(others):
                film[tok].setdefault(r, []).append(others[k])
                k += 1
    while k < len(others):
        film[order[k % len(order)]].setdefault(film_rounds[-1], []).append(others[k])
        k += 1

    forge = {}
    for n, cats in NETWORK_CATEGORIES.items():
        opts = [s for s in false_ids if STATEMENTS[s]["cat"] in cats and STATEMENTS[s]["elim"] <= 11]
        rng.shuffle(opts)
        forge[n] = opts[:8]

    def clue(s, kind):
        return {"id": s, "source": rng.choice(SOURCES), "text": STATEMENTS[s]["text"], "kind": kind}

    bulletins = {}
    for n in main:
        bulletins[n] = {}
        for r in main[n]:
            items = [clue(main[n][r], "main"), clue(filler[n][r], "filler")]
            rng.shuffle(items)
            bulletins[n][str(r)] = items
    return {
        "bulletins": bulletins,
        "private": {t: {str(r): clue(s, "private") for r, s in rs.items()} for t, rs in private.items()},
        "film": {t: {str(r): v for r, v in rs.items()} for t, rs in film.items()},
        "microfilm": spot,
        "forge_options": {n: [clue(s, "forged") for s in v] for n, v in forge.items()},
    }
