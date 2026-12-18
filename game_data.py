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
    {
        "id": "ingrid", "name": "Ingrid Lund", "title": "Swedish cultural attaché",
        "room": "Library", "smoker": False, "russian": False, "car": True, "glasses": False,
        "intro": "Officially, I arrange concerts and exhibitions. Unofficially, I arrange introductions. "
                 "My embassy's car brought me tonight. I don't smoke, my eyes are perfect, and my Russian "
                 "stops at 'thank you'. At nine o'clock I was in the Library, finding a quiet corner.",
    },
    {
        "id": "marco", "name": "Marco Bellini", "title": "Opera tenor",
        "room": "Ballroom", "smoker": True, "russian": False, "car": False, "glasses": True,
        "intro": "I sang Rodolfo at the Staatsoper last night, and tonight I sing for my supper. "
                 "I came by train from Milan, I wear glasses off stage, and yes, a tenor who smokes. "
                 "I speak five languages, but not Russian. At nine I was in the Ballroom, naturally.",
    },
]
CHAR = {c["id"]: c for c in CHARACTERS}
CHAR_IDS = [c["id"] for c in CHARACTERS]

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

MIN_GUESTS, MAX_GUESTS = 4, len(CHARACTERS)


def default_moles(n_players):
    return 1 if n_players <= 5 else 2


# Statement wording, keyed by how many moles there are.
# Each entry: (test on how many moles have the trait, text)
ATTR = {
    "smoker": ("smokes", "smoke", "does not smoke", "are smokers"),
    "russian": ("speaks Russian", "speak Russian", "does not speak Russian", "speak Russian"),
    "glasses": ("wears glasses", "wear glasses", "does not wear glasses", "wear glasses"),
}


def _texts(k):
    """Return {category: [(sid, test(count), text), ...]} for k moles."""
    out = {"room": [], "smoker": [], "russian": [], "car": [], "glasses": []}
    for r in ROOMS:
        if k == 1:
            out["room"] += [(f"room_in_{r}", lambda n: n == 1, f"The mole was in the {r} at nine o'clock."),
                            (f"room_out_{r}", lambda n: n == 0, f"The mole was not in the {r} at nine o'clock.")]
        else:
            out["room"] += [(f"room_both_{r}", lambda n: n == 2, f"Both moles were in the {r} at nine o'clock."),
                            (f"room_none_{r}", lambda n: n == 0, f"Neither mole was in the {r} at nine o'clock."),
                            (f"room_one_{r}", lambda n: n == 1, f"Exactly one mole was in the {r} at nine o'clock."),
                            (f"room_some_{r}", lambda n: n >= 1, f"At least one mole was in the {r} at nine o'clock.")]
    for a, (yes1, yes2, no1, both) in ATTR.items():
        if k == 1:
            out[a] += [(f"{a}_y", lambda n: n == 1, f"The mole {yes1}."),
                       (f"{a}_n", lambda n: n == 0, f"The mole {no1}.")]
        else:
            neither = {"smoker": "Neither mole smokes.", "russian": "Neither mole speaks Russian.",
                       "glasses": "Neither mole wears glasses."}[a]
            out[a] += [(f"{a}_2", lambda n: n == 2, f"Both moles {both}."),
                       (f"{a}_0", lambda n: n == 0, neither),
                       (f"{a}_1", lambda n: n == 1, f"Exactly one mole {yes1}."),
                       (f"{a}_some", lambda n: n >= 1, f"At least one mole {yes1}."),
                       (f"{a}_notall", lambda n: n <= 1, f"At least one mole {no1}.")]
    if k == 1:
        out["car"] += [("car_y", lambda n: n == 1, "The mole arrived by car."),
                       ("car_n", lambda n: n == 0, "The mole arrived by train.")]
    else:
        out["car"] += [("car_2", lambda n: n == 2, "Both moles arrived by car."),
                       ("car_0", lambda n: n == 0, "Both moles arrived by train."),
                       ("car_1", lambda n: n == 1, "One mole came by car, the other by train."),
                       ("car_some", lambda n: n >= 1, "At least one mole arrived by car."),
                       ("car_notall", lambda n: n <= 1, "At least one mole arrived by train.")]
    return out


def _count(group, cat):
    if cat == "room":
        raise ValueError
    return sum(bool(CHAR[x][cat]) for x in group)


class Deck:
    """All statements for a given set of characters in play and number of moles."""

    def __init__(self, char_ids, k):
        self.k = k
        self.cands = [tuple(sorted(g)) for g in combinations(sorted(char_ids), k)]
        self.n = len(self.cands)
        self.stmts = {}
        for cat, items in _texts(k).items():
            for sid, test, text in items:
                if cat == "room":
                    room = sid.rsplit("_", 1)[1]
                    fn = (lambda g, room=room, test=test: test(sum(CHAR[x]["room"] == room for x in g)))
                else:
                    fn = (lambda g, cat=cat, test=test: test(_count(g, cat)))
                mask = sum(1 << i for i, g in enumerate(self.cands) if fn(g))
                elim = self.n - bin(mask).count("1")
                if 0 < elim < self.n:
                    self.stmts[sid] = {"id": sid, "cat": cat, "text": text, "fn": fn, "mask": mask, "elim": elim}
        self.all_mask = (1 << self.n) - 1

    def count(self, ids):
        m = self.all_mask
        for i in ids:
            m &= self.stmts[i]["mask"]
        return bin(m).count("1")

    def candidates(self, ids):
        m = self.all_mask
        for i in ids:
            m &= self.stmts[i]["mask"]
        return [g for j, g in enumerate(self.cands) if m >> j & 1]


def generate(mole_chars, players, rounds, char_ids, rng=random):
    """Plan every clue for one game.

    players: list of {token, net, role}. char_ids: the characters in play.
    Each network bulletin per round = one main clue + one weak 'filler' clue;
    a mole's forged cable replaces a filler, so the real trail always survives.
    """
    k = len(mole_chars)
    D = Deck(char_ids, k)
    S = D.stmts
    M = tuple(sorted(mole_chars))
    true_ids = [s for s, v in S.items() if v["fn"](M)]
    false_ids = [s for s in S if s not in true_ids]
    by_net = {n: [s for s in true_ids if S[s]["cat"] in cats] for n, cats in NETWORK_CATEGORIES.items()}

    def scaled(frac, lo=1):
        return max(lo, round(D.n * frac))
    weak_cap = scaled(0.2)
    caps = {1: scaled(0.27), 2: scaled(0.47), 3: scaled(0.6)}
    mole_cap = scaled(0.27)
    targets = {1: scaled(0.4, 2), 2: scaled(0.2, 2), 3: 2}
    weak = {n: [s for s in by_net[n] if S[s]["elim"] <= weak_cap] or by_net[n] for n in by_net}
    final = rounds + 1
    priv_rounds = [r for r in (1, 2, 3) if r <= rounds]
    loyal = [p for p in players if p["role"] == "loyal"]
    loyal_nets = {p["net"] for p in loyal}

    true_i = D.cands.index(M)
    false_i = [i for i in range(D.n) if i != true_i]
    remain = [D.n] + [min(D.n, targets.get(r, 2)) for r in range(1, rounds + 1)] + [1]
    for r in range(1, len(remain)):  # never more suspects left than the round before
        remain[r] = min(remain[r], remain[r - 1])

    def fits(s, must):
        return S[s]["mask"] & must == must

    for _ in range(4000):
        order = false_i[:]
        rng.shuffle(order)
        must = [(1 << true_i) | sum(1 << i for i in order[:remain[r] - 1]) for r in range(len(remain))]
        main, filler, private = {n: {} for n in by_net}, {n: {} for n in by_net}, {}
        ok = True
        for n, pool in by_net.items():
            used = set()
            for r in range(1, final + 1):
                cands = [s for s in pool if fits(s, must[r])]
                if not cands:
                    ok = False
                    break
                fresh = [s for s in cands if s not in used] or cands
                if r == final:  # the last cable should close the case
                    fresh = [s for s in fresh if S[s]["mask"] & must[r - 1] != must[r - 1]] or fresh
                main[n][r] = rng.choice(fresh)
                used.add(main[n][r])
                wk = [s for s in cands if s != main[n][r] and S[s]["elim"] <= weak_cap] or \
                     [s for s in cands if s != main[n][r]] or cands
                filler[n][r] = rng.choice(wk)
            if not ok:
                break
        if not ok:
            continue
        for p in players:
            private[p["token"]] = {}
            for r in priv_rounds:
                cands = [s for s in true_ids if fits(s, must[r])]
                if p["role"] == "mole":
                    cands = [s for s in cands if S[s]["elim"] <= mole_cap] or cands
                if not cands:
                    ok = False
                    break
                private[p["token"]][r] = rng.choice(cands)
        if not ok:
            continue

        def info(upto, loyal_only=False, fillers=True):
            nets = [n for n in main if (n in loyal_nets or not loyal_only)]
            ids = [main[n][r] for n in nets for r in range(1, upto + 1)]
            if fillers:
                ids += [filler[n][r] for n in nets for r in range(1, upto + 1)]
            for p in players:
                if loyal_only and p["role"] == "mole":
                    continue
                ids += [s for r, s in private[p["token"]].items() if r <= upto]
            return ids

        if D.count(info(final, loyal_only=True, fillers=False)) != 1:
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
    kk = 0
    for r in film_rounds:
        for tok in order:
            if kk < len(others):
                film[tok].setdefault(r, []).append(others[kk])
                kk += 1
    while kk < len(others):
        film[order[kk % len(order)]].setdefault(film_rounds[-1], []).append(others[kk])
        kk += 1

    forge = {}
    for n, cats in NETWORK_CATEGORIES.items():
        opts = [s for s in false_ids if S[s]["cat"] in cats and S[s]["elim"] <= scaled(0.73)]
        rng.shuffle(opts)
        forge[n] = opts[:8]

    def clue(s, kind):
        return {"id": s, "source": rng.choice(SOURCES), "text": S[s]["text"], "kind": kind}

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
