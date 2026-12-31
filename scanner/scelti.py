"""Le scelte del Radar: al massimo tre titoli alla volta, in prova. Ogni scelta resta 21 sedute, poi si chiude e si dice com'è andata, anche quando è andata male.
Regola (studio del 30/12/2026, 822 azioni americane ed europee dal 2010, 416 mila casi): fra i titoli che si muovono in media fra l'1% e il 3% al giorno, quelli saliti di più nell'ultimo anno
in rapporto a quanto ballano; si salta l'ultimo mese e non si sceglie niente se il mercato è in discesa. I primi tre in 21 sedute hanno reso +2,0/+2,0/+2,2% contro +0,8/+1,1/+0,8% della media
(2010-15, 2016-20, 2021-26), battendo il titolo di mezzo 53-56 volte su 100. Una macchina addestrata sugli stessi dati non ha fatto meglio. Limiti: titoli ancora quotati oggi, costi esclusi.
I controlli (conti, bilanci, analisti, notizie, voci) NON sono provati sul passato: per questo anche gli scartati si seguono, così si vede se scartarli è servito.
Dati privati: extras/scelti. Nei registri solo numeri."""
import math, re, statistics, sys
from datetime import date, datetime, timedelta, timezone

VERSIONE = 2; QUANTE = 3; DURATA = 21; PAUSA = 63; GUARDA = 30        # titoli insieme, sedute, giorni prima di riscegliere lo stesso, candidati esaminati al massimo
V_MIN, V_MAX, V21_MIN = .01, .03, .006
BORSE = re.compile(r"^[A-Z]{1,5}(-[A-Z])?$|\.(MI|DE|PA|AS|BR|MC|HE|SW|ST|CO|L|OL|VI|LS|IR)$")      # le stesse dello studio
NEG = re.compile(r"""indagin|inchiest|\bfrod|class action|causa (legale|contro|collettiva)|denunci|\bmult[ae]\b|sanzion|profit warning|tagli[ao] (le |la |il )?(stim|guidance|prevision|target|dividend)|abbass|al ribasso|downgrade|declass|bocci|sotto le attese
|\bdelud|\bcroll|scandal|dimission|si dimett|hacker|attacco informatic|richiam[oai]|falliment|\bdefault\b|in perdita|perdita (netta|record)|licenzia|short seller|vendite allo scoperto|\baccus|\blawsuit|\bsued\b|\bprobe\b|investigat|\bfraud|cuts? (its |the )?(guidance|outlook|forecast|dividend)|\bmisses\b|plunge|tumbles|\brecalls?\b|bankrupt|resigns?\b|steps down""".replace("\n", ""), re.I)
NEG_NO = re.compile(r"archiviat|assolt|immunit|evita (una |la )?(sanzion|multa)|prosciolt|cade l.accusa|dismissed|cleared", re.I)
POS = re.compile(r"sopra le attese|super(a|ano) le (attese|stime)|batte le (attese|stime)|(alza|alzano|aumenta|migliora) (la |le |il |i )?(guidance|stim|prevision|target|dividend|obiettiv)|promuov|upgrade|contratt[oi]\b|commess[ae]\b|via libera|approvazion|\bapprova\b|\baccordo\b|partnership|buyback|riacquisto|utile (in crescita|record)|\bbeats\b|raises (guidance|outlook|forecast|target)|wins", re.I)

def _n(v):
    try: v = float(v)
    except (TypeError, ValueError): return None
    return v if math.isfinite(v) else None

def tono(h):
    """-1 notizia cattiva, 1 buona, 0 non si capisce. Vale la parola nel titolo: può sbagliare."""
    if NEG.search(h) and not NEG_NO.search(h): return -1
    return 1 if POS.search(h) else 0

def misura(c):
    """Dalle chiusure definitive: salita dell'ultimo anno senza l'ultimo mese, quanto balla in un giorno, rapporto fra i due. None se la storia non basta."""
    if len(c) < 253 or min(c[-253:]) <= 0: return None
    r = [b / a - 1 for a, b in zip(c[-64:], c[-63:])]
    if any(abs(b / a - 1) > .6 for a, b in zip(c[-253:], c[-252:])): return None      # salti così sono quasi sempre dati sbagliati o frazionamenti
    v, v21 = statistics.stdev(r), statistics.stdev(r[-21:]); m = c[-22] / c[-253] - 1
    return {"m": m, "v": v, "v21": v21, "k": m / v if v > 0 else 0, "hi": c[-1] / max(c[-252:]) - 1}

def chiuse(t, s, completa):
    n = len(s["d"]) - (0 if completa(t, s["d"][-1]) else 1); return [x[:10] for x in s["d"][:n]], s["c"][:n]

def candidati(rows, completa, esclusi=(), oggi=None):
    """In ordine, i titoli che passano la regola provata."""
    out = []
    for t, r in rows.items():
        if r.get("s") == "ETF" or t in esclusi or t.endswith("-USD") or not BORSE.search(t) or r.get("short"): continue
        d, c = chiuse(t, r["ser"], completa)
        if not d or oggi and (oggi - date.fromisoformat(d[-1])).days > 6: continue
        q = misura(c)
        if q and q["m"] > 0 and V_MIN <= q["v"] <= V_MAX and q["v21"] >= V21_MIN: out.append({"t": t, "n": r.get("n") or t, "s": r.get("s"), "d": d[-1], **q})
    return sorted(out, key=lambda x: -x["k"])

SETT = {"durata": 5, "pausa": 0, "guarda": 15}
def candidati_sett(rows, completa, esclusi=(), oggi=None):
    """Il trio della settimana: fra il quinto più forte dell'anno, in salita, chi è sceso di più negli ultimi 5 giorni rispetto a quanto balla di solito.
    Esame (30/12/2026, 13 metodi a confronto): in 5 sedute +0,33/+0,43/+0,64% contro +0,16/+0,30/+0,17% (2010-15, 2016-20, 2021-26), meglio del titolo di mezzo 51-54 volte su 100. Su 500 euro i 2 euro di ordini ne mangiano quasi tutto il vantaggio."""
    L = []
    for t, r in rows.items():
        if r.get("s") == "ETF" or t.endswith("-USD") or not BORSE.search(t) or r.get("short"): continue
        d, c = chiuse(t, r["ser"], completa)
        if not d or oggi and (oggi - date.fromisoformat(d[-1])).days > 6: continue
        q = misura(c)
        if q and .002 < q["v"] < .06: L.append((q["k"], t, d[-1], c, q))
    L.sort(key=lambda x: x[0]); out = []
    for k, t, d, c, q in L[int(len(L) * .8):]:
        s50, s200 = sum(c[-50:]) / 50, sum(c[-200:]) / 200; r5 = c[-1] / c[-6] - 1
        if t in esclusi or not (V_MIN <= q["v"] <= V_MAX and q["v21"] >= V21_MIN and c[-1] > s200 and s50 > s200 and r5 < 0): continue
        out.append({"t": t, "n": rows[t].get("n") or t, "s": rows[t].get("s"), "d": d, **q, "r5": r5, "k": -r5 / q["v"]})
    return sorted(out, key=lambda x: -x["k"])

def _rend(c, n): return [b / a - 1 for a, b in zip(c[-n - 1:], c[-n:])]
def somiglia(a, b, n=120):
    """Si muovono insieme? Correlazione dei movimenti giornalieri: sopra 0,75 è come comprare due volte la stessa cosa."""
    x, y = _rend(a, n), _rend(b, n)
    if len(x) != len(y) or len(x) < 60: return 0.
    try: return statistics.correlation(x, y)
    except statistics.StatisticsError: return 0.

def controlla(x, row, info, news, prezzo, oggi, su_trade=True):
    """(motivi per scartarlo, cose da dire). info = analisti e conti, news = [{h, s, u, at, voce}] o None se non lette."""
    no, si = [], {}; f = row.get("fund") or {}
    if info is None: si["ni"] = 1
    info = info or {}
    if not su_trade: no.append("trade")
    if (row["ser"].get("dq") or []): no.append("dati")
    er = info.get("er") or (row.get("x") or {}).get("er")
    if er:
        g = (date.fromisoformat(er[:10]) - oggi).days
        if 0 <= g <= 7: no.append("conti")
        if g >= 0: si["er"] = er[:10]
    if not f: si["nf"] = 1      # banche e assicurazioni hanno bilanci fatti in modo diverso: non è un motivo per scartarle, ma si dice
    else:      # "cash" qui vuol dire più contanti che debiti: averne meno è normale, quindi non conta
        if (_n(f.get("gm")) or 0) < 0: no.append("perdita")
        if (_n(f.get("rev")) or 0) < -5: no.append("ricavi")
        si["rev"] = _n(f.get("rev"))
    m, b, h, s = _n(info.get("m")), info.get("b"), info.get("h"), info.get("s")
    if m and prezzo and m < prezzo * .97: no.append("analisti")
    if m and prezzo: si["ob"] = round((m / prezzo - 1) * 100, 1)
    if b is not None and s is not None and (h or 0) + b + s >= 3:
        si["gi"] = [b, h or 0, s]
        if s > b and "analisti" not in no: no.append("analisti")
    if news is None: si["nn"] = 1
    else:
        cat = [a for a in news if tono(a["h"]) < 0]; buo = [a for a in news if tono(a["h"]) > 0]
        if any(not a.get("voce") for a in cat): no.append("notizia")
        elif cat: no.append("voce")
        z = lambda a: {k: a[k] for k in ("h", "s", "u", "at") if a.get(k)} | ({"voce": 1} if a.get("voce") else {})
        si["pos"] = [z(a) for a in buo[:2]]; si["neg"] = [z(a) for a in cat[:2]]; si["nq"] = len(news)
    return no, si

def mediano(rows, completa, da, sedute=None):
    """Il titolo di mezzo fra tutte le azioni analizzate, dalla chiusura del giorno da: per tot sedute o fino a oggi."""
    A = []
    for t, r in rows.items():
        if r.get("s") == "ETF" or t.endswith("-USD"): continue
        d, c = chiuse(t, r["ser"], completa)
        if da not in d: continue
        i = d.index(da); j = min(len(c) - 1, i + sedute) if sedute else len(c) - 1
        if c[i] > 0: A.append(c[j] / c[i] - 1)
    return statistics.median(A) if len(A) >= 30 else None

def causa(r, m, d, c, er=""):
    """Perché è andata male, coi soli fatti misurabili: tutto il mercato, un giorno solo (con o senza conti), oppure una discesa lenta."""
    g = [(b / a - 1, k) for a, b, k in zip(c, c[1:], d[1:])]; peggio, quando = min(g) if g else (0, "")
    o = {"pg": round(peggio * 100, 2), "pd": quando}
    if m is not None and m < 0 and m <= r * .5: o["c"] = "mercato"
    elif r < 0 and peggio <= r * .6: o["c"] = "conti" if er and quando and abs((date.fromisoformat(quando) - date.fromisoformat(er)).days) <= 1 else "giorno"
    else: o["c"] = "lento"
    return o

def segui(p, rows, completa, durata=DURATA):
    """Aggiorna una scelta. True se le sedute sono finite. Il prezzo di partenza si rilegge ogni volta dalla storia: così frazionamenti e dividendi non falsano il conto."""
    r = rows.get(p["t"])
    if not r: return False
    d, c = chiuse(p["t"], r["ser"], completa)
    if p["d"] not in d: return False
    i = d.index(p["d"]); j = min(len(c) - 1, i + durata); m = mediano(rows, completa, p["d"], durata)
    p.update(p0=round(c[i], 4), p1=round(c[j], 4), r=round((c[j] / c[i] - 1) * 100, 2), m=None if m is None else round(m * 100, 2), g=j - i, min=round((min(c[i:j + 1]) / c[i] - 1) * 100, 2), max=round((max(c[i:j + 1]) / c[i] - 1) * 100, 2), al=d[j])
    p["cau"] = causa(p["r"] / 100, m, d[i:j + 1], c[i:j + 1], (p.get("si") or {}).get("er", ""))
    return j - i >= durata

# ---------- dietro le quinte: la gara fra metodi ----------
# Ogni sera ogni metodo indica i suoi primi venti; dopo 1, 5 e 21 sedute si guarda se hanno fatto meglio del titolo di mezzo. Circa 160 casi al giorno invece di tre.
# Un giorno solo è quasi tutto caso: nessun metodo prende il posto della regola in uso prima di 60 giorni misurati, un vantaggio netto e l'esame sul passato. Il cambio lo decide una persona.
GARA = {"regolari": "Sale da un anno, con regolarità", "forti": "Chi è salito di più in un anno", "pausa": "Regolari che si riposano", "punteggio": "Il punteggio del Radar", "massimi": "Vicini al massimo dell'anno", "calmi": "I più tranquilli fra chi sale", "caduti": "In salita da un anno, caduti questa settimana", "sconto": "Il metodo della settimana", "caso": "Titoli a caso", "stime": "Stime degli analisti alzate", "stime_giu": "Stime degli analisti tagliate"}
GARA_H = (1, 5, 21); GARA_MIN = 60; GARA_N = 20

ST_N, ST_MIN = 400, 150
def leggi_stime(doc, lettore, now, tempo=100):
    """Una volta al giorno: quanto utile prevedono gli analisti per l'anno prossimo, oggi e 60 giorni fa, per i titoli più scambiati (lista del giro prima).
    Il passato non si trova gratis: si raccoglie da qui in avanti. Primo indizio (un mese solo, 2.630 aziende): stime tagliate, 40 volte su 100 meglio della media; alzate, 55."""
    import time
    if not isinstance(doc, dict) or not doc.get("lst") or (doc.get("st") or {}).get("d") == now.date().isoformat(): return 0
    V, t0, err = {}, time.time(), 0
    for t in doc["lst"]:
        if time.time() - t0 > tempo or err > 60: break
        try:
            x = lettore(t)
            if x: V[t] = x
        except Exception: err += 1
    if len(V) >= ST_MIN: doc["st"] = {"d": now.date().isoformat(), "v": V}
    return len(V)

def leggi_eps(t):
    import yfinance as yf
    d = yf.Ticker(t).eps_trend; r = d.loc["+1y"] if d is not None and "+1y" in d.index else None
    if r is None: return None
    a, b = _n(r["current"]), _n(r["60daysAgo"]); return None if a is None or b is None or a == b == 0 else [round(a, 4), round(b, 4)]

def gara_scelte(rows, completa, oggi, giorno, st=None):
    import random
    C = candidati(rows, completa, (), oggi); T = [t for t, r in rows.items() if r.get("s") != "ETF" and BORSE.search(t) and not r.get("short") and not t.endswith("-USD")]
    M = []
    for t in T:
        q = misura(chiuse(t, rows[t]["ser"], completa)[1])
        if q and q["v"] < .06: c = chiuse(t, rows[t]["ser"], completa)[1]; M.append((q["m"], t, q, c[-1] / c[-6] - 1))
    P = [x for x in C if x["hi"] > -.2 and (rows[x["t"]].get("m") or {}).get("rsi", 50) < 50]
    pt = sorted((r for t, r in rows.items() if t in set(T) and (r.get("sc") or {}).get("signal") == "ENTRA"), key=lambda r: -r["sc"]["total"])
    S = [z for z in M if z[0] > .1 and V21_MIN <= z[2]["v21"]]; pr = lambda L, k: [z[1] for z in sorted(L, key=k)[:GARA_N]]
    return {"regolari": [x["t"] for x in C[:GARA_N]], "forti": pr(M, lambda z: -z[0]), "pausa": [x["t"] for x in P[:GARA_N]], "punteggio": [r["t"] for r in pt[:GARA_N]], "massimi": pr(S, lambda z: (-z[2]["hi"], -z[0])),
            "calmi": pr(S, lambda z: z[2]["v"]), "caduti": pr(S, lambda z: z[3]), "sconto": [x["t"] for x in candidati_sett(rows, completa, (), oggi)[:GARA_N]], "caso": random.Random(giorno).sample(sorted(T), min(GARA_N, len(T))), **stime_scelte(rows, completa, oggi, st)}

def stime_scelte(rows, completa, oggi, st):
    """I venti con le stime più alzate e i venti con le più tagliate, in rapporto al prezzo (vale anche con utili negativi)."""
    if not st or (oggi - date.fromisoformat(st["d"])).days > 3: return {}
    L = []
    for t, (a, b) in st["v"].items():
        if t not in rows: continue
        p = chiuse(t, rows[t]["ser"], completa)[1][-1] / (100 if t.endswith(".L") else 1); q = (a - b) / p if p > 0 else 0
        if q and abs(q) < .2: L.append((q, t))
    if len(L) < ST_MIN: return {}
    L.sort(); return {"stime": [t for _, t in L[::-1][:GARA_N]], "stime_giu": [t for _, t in L[:GARA_N]]}

def gara(doc, rows, completa, oggi, ref):
    G = doc.setdefault("gara", {}); att = doc.setdefault("gatt", []); resta = []
    for a in att:
        for h in GARA_H:
            if h in a["f"]: continue
            spy = rows.get("SPY"); d = chiuse("SPY", spy["ser"], completa)[0]
            if a["d"] not in d or d.index(a["d"]) + h >= len(d): continue
            m = mediano(rows, completa, a["d"], h)
            if m is None: continue
            for k, L in a["l"].items():
                R = []
                for t in L:
                    if t not in rows: continue
                    e, c = chiuse(t, rows[t]["ser"], completa)
                    if a["d"] in e and e.index(a["d"]) + 1 < len(e): i = e.index(a["d"]); R.append(c[min(len(c) - 1, i + h)] / c[i] - 1)
                if len(R) < 5: continue
                x = (sum(R) / len(R) - m) * 100; z = G.setdefault(k, {}).setdefault(str(h), {"n": 0, "s": 0., "q": 0., "b": 0}); z["n"] += 1; z["s"] = round(z["s"] + x, 4); z["q"] = round(z["q"] + x * x, 4); z["b"] += x > 0
            a["f"].append(h)
        if len(a["f"]) < len(GARA_H) and (oggi - date.fromisoformat(a["d"])).days < 45: resta.append(a)
    if not any(a["d"] == ref for a in resta) and doc.get("gd", "") < ref: resta.append({"d": ref, "l": gara_scelte(rows, completa, oggi, ref, doc.get("st")), "f": []}); doc["gd"] = ref
    doc["gatt"] = resta

# ---------- da cui stare lontani: dove un calo forte è più probabile ----------
# Esame del 31/12/2026 (831 azioni dal 2009). Fra i titoli più scambiati, il 2% che balla di più ha toccato -10% entro 21 sedute 41, 40 e 53 volte su 100 (2010-15, 2016-20, 2021-26),
# il titolo qualunque 13, 13 e 16, i venti più tranquilli 3, 5 e 6. Il rendimento medio invece è simile: dice quanto si rischia, non che scenderanno.
CAMBIO = {"L": .013, "ST": .1, "CO": .15, "OL": .1}; LON_N, LON_G, LON_SOGLIA = 500, 20, -.10
# Rischio di vedere almeno una chiusura a -10% nelle 21 sedute dopo, da quanto il titolo si è mosso nell'ultimo mese, in tre mesi e in un anno.
# Studio del 31/12/2026: 423 mila casi, 831 azioni. Imparando fino a un anno e misurando sull'anno dopo (2013-2026): detto 5/8/12/17/24/34/44/59, successo 5/8/13/19/27/36/45/55 volte su 100.
RIS_W = (4.9791, .4993, .5498, .6312)
def rischio(c):
    """Volte su 100, o None se la storia non basta. Solo azioni: gli ETF hanno la loro tabella."""
    if len(c) < 253 or min(c[-253:]) <= 0: return None
    g = _rend(c, 252); s = [statistics.stdev(g[-n:]) for n in (21, 63, 252)]
    if min(s) < .001: return None
    z = RIS_W[0] + RIS_W[1] * math.log(s[1]) + RIS_W[2] * math.log(s[0]) + RIS_W[3] * math.log(s[2])
    return max(1, min(90, round(100 / (1 + math.exp(-z)))))

def scambiati(rows, completa, oggi=None):
    """[(controvalore di mezzo delle ultime 60 sedute in dollari circa, titolo, quanto balla in 63 sedute)]: solo le borse dello studio."""
    L = []
    for t, r in rows.items():
        if r.get("s") == "ETF" or t.endswith("-USD") or not BORSE.search(t) or r.get("short"): continue
        d, c = chiuse(t, r["ser"], completa); vo = (r["ser"].get("v") or [])[:len(c)]
        if len(c) < 130 or len(vo) != len(c) or min(c[-64:]) <= 0 or oggi and (oggi - date.fromisoformat(d[-1])).days > 6: continue
        g = _rend(c, 63)
        if max(map(abs, g)) > .6: continue
        L.append((statistics.median(a * b for a, b in zip(c[-60:], vo[-60:])) * CAMBIO.get(t.rsplit(".", 1)[1] if "." in t else "US", 1.1 if "." in t else 1), t, statistics.stdev(g)))
    return sorted(L, reverse=True)

def turbolenti(rows, completa, oggi=None):
    """I titoli più scambiati, da quello più rischioso a quello più tranquillo: [(titolo, quanto balla, rischio)]."""
    L = [(t, v, rischio(chiuse(t, rows[t]["ser"], completa)[1])) for _, t, v in scambiati(rows, completa, oggi)[:LON_N] if v > .003]
    return sorted([x for x in L if x[2] is not None], key=lambda x: (-x[2], -x[1], x[0]))

def allerta(doc, rows, completa, oggi, ref, trade=None):
    """Ogni sera: i cinque più turbolenti da mostrare, e la verifica di un mese dopo. Quanti sono davvero scesi del 10%, fra i venti turbolenti, venti a caso e i venti tranquilli?"""
    import random
    Z = doc.setdefault("lon", {"l": [], "att": [], "tot": {}, "d": ""}); d = chiuse("SPY", rows["SPY"]["ser"], completa)[0]; resta = []
    for a in Z["att"]:
        if not a.get("p"): continue
        if a["d"] in d and d.index(a["d"]) + DURATA < len(d):
            for k in ("r", "m", "c"):
                z = Z["tot"].setdefault(k, [0, 0, 0])
                for t in a[k]:
                    if t not in rows: continue
                    e, c = chiuse(t, rows[t]["ser"], completa)
                    if a["d"] in e and len(c) - e.index(a["d"]) >= 15: i = e.index(a["d"]); z[0] += 1; z[1] += min(c[i + 1:i + 1 + DURATA]) / c[i] - 1 <= LON_SOGLIA; z[2] = round(z[2] + a["p"].get(t, 0), 1)
        elif (oggi - date.fromisoformat(a["d"])).days < 45: resta.append(a)
    Z["att"] = resta
    if Z["d"] >= ref and Z["att"]: return
    T = turbolenti(rows, completa, oggi)
    if len(T) < 3 * LON_G: return
    v = []
    for t, q, rk in T[:LON_G]:
        if trade and not trade(t) or len(v) >= 5: continue
        c = chiuse(t, rows[t]["ser"], completa)[1]
        v.append({"t": t, "n": str(rows[t].get("n") or t)[:60], "v": round(q * 100, 1), "rk": rk, "p0": round(c[-1], 4), "y1": round((c[-1] / c[-253] - 1) * 100, 1) if len(c) > 252 else None, "giu": round((c[-1] / max(c[-252:]) - 1) * 100, 1)})
    n = [x[0] for x in T]; a = {"d": ref, "r": n[:LON_G], "c": n[-LON_G:], "m": random.Random(ref).sample(sorted(n), LON_G)}; k = {x[0]: x[2] for x in T}
    Z.update(l=v, d=ref); Z["att"].append({**a, "p": {t: k[t] for t in dict.fromkeys(a["r"] + a["c"] + a["m"])}})

def sfidante(G):
    """Il metodo che merita l'esame per prendere il posto di quello in uso: 60 giorni misurati e un vantaggio che il caso darebbe a uno di sette metodi meno di una volta su 20. Se no None."""
    best = None
    for k, z in (G or {}).items():
        z = z.get("1") or {}; n = z.get("n", 0)
        if k in ("caso", "regolari", "stime_giu") or n < GARA_MIN: continue
        mu = z["s"] / n; sd = math.sqrt(max(1e-9, z["q"] / n - mu * mu)); t = mu / (sd / math.sqrt(n)); r = (G.get("regolari") or {}).get("1") or {}
        if t > 2.5 and mu > (r.get("s", 0) / r["n"] if r.get("n") else 0) and (best is None or t > best[1]): best = (k, t)
    return best and best[0]

def giornata(doc, rows, completa, ref, leggi_news=None):
    """Il diario della sera: com'è andata oggi ogni scelta, contro il titolo di mezzo, e perché."""
    if doc.get("dd", "") >= ref or not doc["aperte"]: return
    A = []
    for t, r in rows.items():
        if r.get("s") == "ETF" or t.endswith("-USD"): continue
        c = chiuse(t, r["ser"], completa)[1]
        if len(c) > 1 and c[-2] > 0: A.append(c[-1] / c[-2] - 1)
    if len(A) < 30: return
    m = statistics.median(A); L = []
    for p in doc["aperte"]:
        if p["t"] not in rows or p["d"] >= ref: continue
        d, c = chiuse(p["t"], rows[p["t"]]["ser"], completa)
        if len(c) < 2 or d[-1] <= p["d"]: continue
        x = c[-1] / c[-2] - 1; k = "ok" if x >= m else "mercato" if m < 0 and m <= x * .5 else "suo"; o = {"t": p["t"], "x": round(x * 100, 2), "k": k}
        if x < -2 * p["vol"] / 100 and leggi_news:      # caduta fuori dal normale: si cerca il motivo
            try: cat = [a for a in leggi_news(p["t"], p["n"]) or [] if tono(a["h"]) < 0]
            except Exception: cat = []
            o["k"] = "forte"
            if cat: o["h"] = cat[0]["h"][:140]
        L.append(o)
    if L: doc["diario"] = ([{"d": ref, "m": round(m * 100, 2), "l": L}] + (doc.get("diario") or []))[:60]
    doc["dd"] = ref

def prepara(doc, leggi, bilancio=None, now=None, ogni=20, quanti=GUARDA):
    """A inizio giro, prima che la fonte si stanchi: analisti, conti e bilanci dei prossimi candidati. {ticker: dati} da passare ad aggiorna."""
    now = now or datetime.now(timezone.utc); D = doc if isinstance(doc, dict) else {}; I = {t: v for t, v in (D.get("info") or {}).items() if (now - datetime.fromisoformat(v["r"])).total_seconds() < 5 * 86400}
    if len(D.get("aperte") or []) < QUANTE:
        for t in (D.get("pross") or [])[:quanti]:
            if t in I and (now - datetime.fromisoformat(I[t]["r"])).total_seconds() < ogni * 3600: continue
            try: v = leggi(t)
            except Exception as e: print("[scelte] candidati: lettura ferma:", type(e).__name__, file=sys.stderr); break
            I[t] = {**v, "r": now.isoformat()}
            if bilancio:
                try: I[t]["fund"] = bilancio(t) or None
                except Exception: pass
    return I

def aggiorna(doc, rows, completa, now=None, regime=None, leggi_info=None, leggi_news=None, prendi_bilancio=None, trade=None, regola=None, durata=DURATA, pausa=PAUSA, guarda=GUARDA, studio=True, esclusi=(), insieme=False):
    """Un giro. leggi_info(t) -> analisti e conti, leggi_news(t, nome) -> lista o None, prendi_bilancio(t) -> bilanci mancanti, trade(t) -> si compra su Trade Republic?"""
    now = now or datetime.now(timezone.utc); oggi = now.date()
    if not isinstance(doc, dict) or doc.get("v") != VERSIONE: doc = {"v": VERSIONE, "dal": oggi.isoformat(), "giorno": "", "aperte": [], "chiuse": [], "ombra": [], "tot": {"n": 0, "su": 0, "bat": 0, "r": 0., "m": 0., "cau": {}}, "omb": {}, "scarti": []}
    A = []
    for p in doc["aperte"]:
        if segui(p, rows, completa, durata) or p["t"] not in rows and (oggi - date.fromisoformat(p["d"])).days > 45:
            T = doc["tot"]; T["n"] += 1; T["su"] += (p.get("r") or 0) > 0; T["bat"] += p.get("m") is not None and p["r"] > p["m"]; T["r"] = round(T["r"] + (p.get("r") or 0), 2); T["m"] = round(T["m"] + (p.get("m") or 0), 2)
            if (p.get("r") or 0) < 0: k = p["cau"]["c"]; T["cau"][k] = T["cau"].get(k, 0) + 1
            doc["chiuse"] = ([p] + doc["chiuse"])[:60]
        else: A.append(p)
    doc["aperte"] = A; O = []
    for p in doc["ombra"]:      # gli scartati: scartarli è servito?
        if segui(p, rows, completa, durata):
            if p.get("m") is not None: z = doc["omb"].setdefault(p["no"], {"n": 0, "e": 0.}); z["n"] += 1; z["e"] = round(z["e"] + p["r"] - p["m"], 2)
        elif (oggi - date.fromisoformat(p["d"])).days <= 45: O.append(p)
    doc["ombra"] = O; doc["reg"] = regime; doc["updated"] = now.isoformat()
    spy = rows.get("SPY"); ref = chiuse("SPY", spy["ser"], completa)[0][-1] if spy else ""
    if ref:
        for f in (lambda: giornata(doc, rows, completa, ref, leggi_news), (lambda: gara(doc, rows, completa, oggi, ref)) if studio else (lambda: None), (lambda: allerta(doc, rows, completa, oggi, ref, trade)) if studio else (lambda: None)):
            try: f()
            except Exception as e: print("[scelte] studio non riuscito:", type(e).__name__, str(e)[:80], file=sys.stderr)
        if studio: doc["sf"] = sfidante(doc.get("gara")); doc["lst"] = [t for _, t, _ in scambiati(rows, completa, oggi)[:ST_N]]
    if not ref or doc["giorno"] >= ref: return doc
    if regime == "ribassista" or len(A) >= QUANTE or insieme and A and not doc.get("rinvii"): doc.update(giorno=ref, scarti=[]); return doc
    recenti = {p["t"] for p in doc["chiuse"] if (oggi - date.fromisoformat(p["d"])).days < pausa} | {p["t"] for p in A} | set(esclusi)
    serie = lambda t: chiuse(t, rows[t]["ser"], completa)[1]; C = (regola or candidati)(rows, completa, recenti, oggi); doc["cand"] = len(C); doc["pross"] = [x["t"] for x in C[:guarda]]; sc = []
    for x in C[:guarda]:
        if len(doc["aperte"]) >= QUANTE: break
        t = x["t"]; row = rows[t]
        if any(p["t"] in rows and (somiglia(serie(t), serie(p["t"])) > .75 or p["n"].split()[0].lower() == x["n"].split()[0].lower()) for p in doc["aperte"]): sc.append({"t": t, "n": x["n"], "no": "doppio"}); continue
        if not row.get("fund") and prendi_bilancio:
            try: row["fund"] = prendi_bilancio(t) or None
            except Exception: pass
        try: info = leggi_info(t) if leggi_info else {}
        except Exception: info = None
        try: news = leggi_news(t, x["n"]) if leggi_news else []
        except Exception: news = None
        if (info is None or news is None) and doc.get("rinvii", 0) < 6: doc["rinvii"] = doc.get("rinvii", 0) + 1; doc["att"] = "analisti" if info is None else "notizie"; return doc      # manca un controllo: non si sceglie al buio, si riprova al giro dopo (al massimo per mezza giornata)
        no, si = controlla(x, row, info, news, serie(t)[-1], oggi, trade(t) if trade else True)
        b = {"t": t, "n": x["n"][:60], "d": x["d"], "mom": round(x["m"] * 100, 1), "vol": round(x["v"] * 100, 2), "hi": round(x["hi"] * 100, 1), "y1": round((serie(t)[-1] / serie(t)[-253] - 1) * 100, 1), "k": round(x["k"], 3), **({"r5": round(x["r5"] * 100, 1)} if "r5" in x else {})}
        if no:
            sc.append({"t": t, "n": x["n"][:60], "no": no[0], **({"h": si["neg"][0]["h"][:140]} if no[0] in ("notizia", "voce") and si.get("neg") else {})})
            if no[0] not in ("trade", "dati") and not any(p["t"] == t for p in doc["ombra"]): doc["ombra"] = (doc["ombra"] + [{**b, "no": no[0]}])[-80:]
        else: p = {**b, "si": si, "q": now.isoformat(timespec="minutes")}; segui(p, rows, completa, durata); doc["aperte"].append(p)
    n = {}
    for z in sc: n[z["no"]] = n.get(z["no"], 0) + 1
    doc.update(giorno=ref, scarti=sc[:12], perche=n, rinvii=0, att=0); return doc
