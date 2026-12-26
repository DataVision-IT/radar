"""Candele giornaliere: riconoscimento delle figure, contesto e statistiche storiche.

Le stesse regole sono scritte anche in index.html (funzione candPat): un test confronta le due versioni.
Una figura da sola dice poco: qui si misura quante volte, nei dati veri, è stata seguita da un rialzo
rispetto a una seduta qualunque. Non è una previsione e non è un consiglio."""
import math, random
from datetime import datetime, timezone

# id, nome, direzione attesa dalla teoria (1 rialzo, -1 ribasso, 0 indecisione)
PATTERNS = {
    "ham":  ("Martello", 1),
    "star": ("Stella cadente", -1),
    "doji": ("Doji", 0),
    "beng": ("Inglobante rialzista", 1),
    "seng": ("Inglobante ribassista", -1),
    "maru": ("Candela di forza", 0),
}
HORIZON = 5        # sedute dopo la figura su cui si misura com'è andata
MIN_BARS = 30      # sedute minime per riconoscere figura e contesto


def nome_corto(n, lim=36):
    """Nome tagliato a una parola intera, senza parentesi lasciate aperte."""
    n = " ".join(str(n or "").split())
    if len(n) > lim: n = n[:lim + 1].rsplit(" ", 1)[0] if " " in n[:lim + 1] else n[:lim]
    if n.count("(") > n.count(")"): n = n[:n.rfind("(")]
    return n.rstrip(" ,(-&/")


def pattern_at(o, h, l, c, i):
    """Figura della candela i (ultima chiusa) oppure None. Una sola figura per candela, in ordine di priorità."""
    if i < 1:
        return None
    r = h[i] - l[i]
    if not (r > 0):
        return None
    body = abs(c[i] - o[i]); top = max(o[i], c[i]); bot = min(o[i], c[i])
    uw, lw = h[i] - top, bot - l[i]
    pb = abs(c[i - 1] - o[i - 1])
    # una seduta minuscola (ETF poco scambiati) disegna qualsiasi figura per caso: sotto 0,6 volte l'oscillazione media valgono solo le candele neutre
    vera = i < 14 or r >= 0.6 * sum(max(h[k] - l[k], abs(h[k] - c[k - 1]), abs(l[k] - c[k - 1])) for k in range(i - 13, i + 1)) / 14
    # martello e stella cadente esistono solo dopo un movimento contrario: altrove la stessa forma ha un altro nome e un altro senso
    prima = c[i - 1] - c[i - 6] if i >= 6 else 0
    if vera and c[i - 1] < o[i - 1] and c[i] > o[i] and o[i] <= c[i - 1] and c[i] >= o[i - 1] and body > pb:
        return "beng"
    if vera and c[i - 1] > o[i - 1] and c[i] < o[i] and o[i] >= c[i - 1] and c[i] <= o[i - 1] and body > pb:
        return "seng"
    if vera and prima < 0 and lw >= 0.6 * r and body <= 0.3 * r and uw <= 0.1 * r:
        return "ham"
    if vera and prima > 0 and uw >= 0.6 * r and body <= 0.3 * r and lw <= 0.1 * r:
        return "star"
    if body <= 0.1 * r:
        return "doji"
    if body >= 0.9 * r and i >= 14:
        atr = sum(max(h[k] - l[k], abs(h[k] - c[k - 1]), abs(l[k] - c[k - 1])) for k in range(i - 13, i + 1)) / 14
        if r >= 1.2 * atr:
            return "maru"
    return None


def context_at(o, h, l, c, v, i, direction):
    """Punti di contesto (0-3) a favore della figura: 1) movimento precedente nella direzione opposta,
    2) vicino ai minimi (o massimi) di 20 sedute, 3) volume sopra la media. Per le figure neutre non c'è."""
    if direction == 0 or i < 20:
        return 0, []
    pts = []
    if direction > 0:
        if c[i - 1] < c[i - 6]: pts.append("dopo 5 sedute di ribasso")
        if l[i] <= min(l[i - 19:i + 1]) * 1.01: pts.append("vicino ai minimi di 20 sedute")
    else:
        if c[i - 1] > c[i - 6]: pts.append("dopo 5 sedute di rialzo")
        if h[i] >= max(h[i - 19:i + 1]) * 0.99: pts.append("vicino ai massimi di 20 sedute")
    avg = sum(v[i - 20:i]) / 20 if v else 0
    if avg > 0 and v[i] >= 1.3 * avg:
        pts.append("volume sopra la media")
    return len(pts), pts


def scan_series(s):
    """Tutte le figure di una serie: [(indice, id)]."""
    o = s.get("o")
    if not o or len(o) != len(s["c"]):
        return []
    out = []
    for i in range(MIN_BARS - 1, len(o)):
        p = pattern_at(o, s["h"], s["l"], s["c"], i)
        if p: out.append((i, p))
    return out


def build_stats(series_list):
    """Statistiche su tutte le serie: per ogni figura, quante volte la chiusura dopo HORIZON sedute era più alta."""
    base = [0, 0, 0.0]; acc = {}
    for s in series_list:
        o = s.get("o")
        if not o or len(o) != len(s["c"]) or len(o) < MIN_BARS + HORIZON + 1:
            continue
        c, h, l, v = s["c"], s["h"], s["l"], s.get("v") or []
        hits = dict(scan_series(s))
        for i in range(MIN_BARS - 1, len(c) - HORIZON):
            if c[i] <= 0: continue
            ret = (c[i + HORIZON] / c[i] - 1) * 100
            base[0] += 1; base[1] += ret > 0; base[2] += ret
            p = hits.get(i)
            if not p: continue
            d = PATTERNS[p][1]
            n, _ = context_at(o, h, l, c, v, i, d) if v else (0, [])
            for key in ([p] + ([p + "+"] if n >= 2 else [])):
                a = acc.setdefault(key, [0, 0, 0.0]); a[0] += 1; a[1] += ret > 0; a[2] += ret
    def pack(a):
        return {"n": a[0], "up": round(100 * a[1] / a[0], 1), "avg": round(a[2] / a[0], 2)} if a[0] else {"n": 0, "up": 0, "avg": 0}
    return {"h": HORIZON, "base": pack(base), "p": {k: pack(a) for k, a in sorted(acc.items())}}


def hits_today(rows, keep_pred=None, limit=70):
    """Figure sull'ultima candela di ogni titolo analizzato. keep_pred(riga) decide quali includere."""
    out = []
    for t, r in rows.items():
        s = r["ser"]; o = s.get("o")
        if not o or len(o) != len(s["c"]) or len(o) < MIN_BARS: continue
        i = len(o) - 1
        p = pattern_at(o, s["h"], s["l"], s["c"], i)
        if not p: continue
        d = PATTERNS[p][1]
        n, why = context_at(o, s["h"], s["l"], s["c"], s.get("v") or [], i, d)
        out.append({"t": t, "n": nome_corto(r["n"]), "s": r["s"], "p": p, "x": n, "w": why, "d": s["d"][-1],
                    "chg": round(r["m"].get("chg1d", 0), 2), "sc": round(r["sc"]["total"]),
                    "keep": bool(keep_pred and keep_pred(r))})
    # prima i titoli che ti riguardano, poi quelli con più contesto e punteggio
    out.sort(key=lambda e: (not e["keep"], -e["x"], -e["sc"]))
    return out[:limit]


def bars_of(s, n=60):
    o = s["o"][-n:]; h = s["h"][-n:]; l = s["l"][-n:]; c = s["c"][-n:]; d = s["d"][-n:]
    v = (s.get("v") or [])[-n:]
    return {"d": d, "o": o, "h": h, "l": l, "c": c, "v": v}


def quiz_cases(series_map, day, count=40, before=40, rng_seed=None):
    """Casi per l'allenamento: una finestra di candele passate, fermata prima della mossa.
    Metà dei casi parte da una figura riconosciuta, metà da un punto qualunque. Cambiano ogni giorno."""
    rnd = random.Random(rng_seed if rng_seed is not None else day)
    tks = [t for t, s in series_map.items() if s.get("o") and len(s["o"]) == len(s["c"]) and len(s["c"]) >= before + HORIZON + 40]
    tks.sort(); rnd.shuffle(tks)
    cases = []; want_pat = count // 2
    for t in tks:
        if len(cases) >= count: break
        s = series_map[t]; n = len(s["c"])
        lo, hi = before + 20, n - HORIZON - 1
        if hi <= lo: continue
        pats = [(i, p) for i, p in scan_series(s) if lo <= i <= hi]
        np_ = sum(1 for k in cases if k["p"])
        if pats and np_ < want_pat:
            i, p = rnd.choice(pats)
        else:
            i, p = rnd.randint(lo, hi), None
            if pattern_at(s["o"], s["h"], s["l"], s["c"], i): p = pattern_at(s["o"], s["h"], s["l"], s["c"], i)
        c = s["c"]
        ret = (c[i + HORIZON] / c[i] - 1) * 100
        atr = sum(max(s["h"][k] - s["l"][k], abs(s["h"][k] - c[k - 1]), abs(s["l"][k] - c[k - 1])) for k in range(i - 13, i + 1)) / 14
        th = round(max(0.3, 0.6 * (atr / c[i]) * 100 * math.sqrt(HORIZON)), 1)    # sotto questa soglia la mossa conta come "laterale"
        a, b = i - before + 1, i + 1
        win = lambda k: [round(x, 4) for x in s[k][a:b]]
        cases.append({"t": t, "d": s["d"][i], "o": win("o"), "h": win("h"), "l": win("l"), "c": win("c"),
                      "f": [round(x, 4) for x in c[i + 1:i + 1 + HORIZON]], "fo": [round(x, 4) for x in s["o"][i + 1:i + 1 + HORIZON]],
                      "fh": [round(x, 4) for x in s["h"][i + 1:i + 1 + HORIZON]], "fl": [round(x, 4) for x in s["l"][i + 1:i + 1 + HORIZON]],
                      "r": round(ret, 2), "th": th, "p": p})
    rnd.shuffle(cases)
    return cases
