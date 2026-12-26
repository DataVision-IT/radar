"""Riepilogo del mattino per Telegram: costruisce solo il testo, senza rete (la lettura dei dati sta in scan.py).
Una stanza = un messaggio: regime di mercato, eventi vicini, posizioni aperte, livelli della watchlist, nuovi segnali, BTP."""
from datetime import date

GIORNI = ["lun", "mar", "mer", "gio", "ven", "sab", "dom"]
MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"]
NEAR_PCT = 3.0      # una watchlist è "vicina" se il livello dista meno di così dal prezzo
MAX_ROWS = 6


def n(x, d=2):
    s = f"{x:,.{d}f}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".")

def pct(x, d=1):
    return ("+" if x > 0 else "−" if x < 0 else "") + n(abs(x), d) + "%"

def fl(x):
    try:
        v = float(x)
        return v if v == v and abs(v) != float("inf") else 0.0
    except (TypeError, ValueError):
        return 0.0

def chg(a, b):
    return (a / b - 1) * 100 if a and b and b > 0 else None

def clip(s, k):
    s = " ".join(str(s or "").split())
    return s if len(s) <= k else s[:k - 1].rstrip() + "…"


def build(today, regime, events, new_sigs, journal, watch, quotes, exits, btp_lines, prices_at="", calendar=None):
    """today: date. events: [{d,k,t,n}]. new_sigs: [(ticker, punteggio)]. journal: posizioni aperte. watch: watchlist.
    quotes: {ticker: {p}}. exits: {id: {reasons:[{lv,t}]}}. btp_lines: [str]. prices_at: testo con l'ora dei prezzi."""
    L = ["TradingRadar · buongiorno", f"{GIORNI[today.weekday()]} {today.day} {MESI[today.month - 1]}"]
    if regime:
        L += ["", f"Mercato: regime {clip(regime, 20).lower()}."]
    urgent = 0

    ev = []
    for e in events or []:
        try: d = (date.fromisoformat(str(e["d"])[:10]) - today).days
        except (ValueError, KeyError, TypeError): continue
        if 0 <= d <= 3: ev.append((d, e))
    ev.sort(key=lambda x: x[0])
    if ev:
        L += ["", "EVENTI"]
        for d, e in ev[:3]:
            quando = "OGGI" if d == 0 else "domani" if d == 1 else f"tra {d} giorni"
            L.append(f"- {quando}: {clip(e.get('t'), 80)}")
            if e.get("n"): L.append(f"  {clip(e['n'], 140)}")

    cal = []
    for t, kind, d in calendar or []:
        try: k = (date.fromisoformat(str(d)[:10]) - today).days
        except ValueError: continue
        if 0 <= k <= 1: cal.append((k, f"- {clip(t, 14)}: {kind} {'oggi' if k == 0 else 'domani'}"))
    if cal:
        L += ["", "SUI TUOI TITOLI"] + [x[1] for x in sorted(cal, key=lambda x: x[0])[:MAX_ROWS]]
        L.append("  I conti possono muovere il prezzo con un gap: valuta prima, non dopo.")

    rows = []
    for j in journal or []:
        t = str(j.get("t") or "").upper()
        if not t: continue
        q = (quotes or {}).get(t) or {}; p = fl(q.get("p")); en, st, tg = fl(j.get("entry")), fl(j.get("stop")), fl(j.get("target"))
        reasons = [r for r in ((exits or {}).get(str(j.get("id", t))) or {}).get("reasons", []) if isinstance(r, dict) and r.get("lv") in ("alta", "media")]
        if not p:
            rows.append(f"- {t}: prezzo non disponibile"); continue
        flag = ""
        if st > 0 and p <= st: flag = " · STOP raggiunto"; urgent += 1
        elif tg > 0 and p >= tg: flag = " · TARGET raggiunto"; urgent += 1
        elif reasons: urgent += 1
        parts = [n(p)]
        c = chg(p, en)
        if c is not None: parts.append(f"{pct(c)} dall'ingresso")
        if st > 0: parts.append(f"stop {pct(chg(st, p))}")
        if tg > 0: parts.append(f"target {pct(chg(tg, p))}")
        rows.append(f"- {t}: " + ", ".join(parts) + flag)
        if reasons and not flag: rows.append("  Da rivalutare: " + clip(reasons[0].get("t"), 110) + ".")
    if rows:
        L += ["", "LE TUE POSIZIONI"] + rows[:MAX_ROWS * 2]

    wl = []
    for w in watch or []:
        t = str(w.get("t") or "").upper(); tg = fl(w.get("target")); p = fl(((quotes or {}).get(t) or {}).get("p"))
        if not (t and tg > 0 and p): continue
        dn = w.get("dir") == "down"; hit = p <= tg if dn else p >= tg; d = chg(tg, p)
        if hit:
            urgent += 1; wl.append((0, f"- {t}: {'sceso al' if dn else 'salito al'} livello {n(tg)} (ora {n(p)})"))
        elif d is not None and abs(d) <= NEAR_PCT:
            wl.append((1, f"- {t}: {n(p)}, il livello {n(tg)} è a {pct(d)}"))
    if wl:
        L += ["", "WATCHLIST"] + [x[1] for x in sorted(wl, key=lambda x: x[0])[:MAX_ROWS]]

    if len(new_sigs) > 20:   # tanti insieme: non è una novità sul singolo titolo
        L += ["", f"Titoli che passano il primo filtro: {len(new_sigs)}, tanti tutti insieme. Vuol dire «da guardare», non «da comprare»."]
    elif new_sigs:
        L += ["", "NUOVI SEGNALI D'INGRESSO (ultima giornata)"]
        L += [f"- {t}: punteggio {sc}" for t, sc in new_sigs[:5]]
        if len(new_sigs) > 5: L.append(f"- … e altri {len(new_sigs) - 5}")

    if btp_lines:
        L += ["", "BTP"] + [f"- {x}" for x in btp_lines[:3]]

    L.append("")
    if urgent: L.append(f"{urgent} {'cosa' if urgent == 1 else 'cose'} da guardare. Sono segnali per rivalutare: la decisione resta tua.")
    elif not ev and not cal: L.append("Niente di urgente oggi.")
    if prices_at: L.append(f"Prezzi: {prices_at}.")
    return "\n".join(L)
