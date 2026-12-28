"""Fin dove può arrivare un prezzo: la fascia più probabile fra 5 e 21 sedute, e la pagella che controlla se ci abbiamo preso.
Non dice se un titolo salirà: dice quanto può muoversi. Studio di dicembre 2026 su 857 titoli ed ETF dal 2010, regola imparata fino al 2018 e provata dal 2019 (vedi GUIDA).
La tabella TAB è uguale in index.html (FA_TAB): un test le confronta."""
import math
from datetime import date, timedelta

H = (5, 21)                                    # sedute: una settimana, un mese
BIN = (.004, .008, .013, .02, .03)             # oscillazione di una seduta: dai fondi monetari ai titoli più agitati
# per ogni fascia di oscillazione i quantili 5, 25, 50, 75 e 95 del movimento, in volte l'oscillazione attesa
TAB = {5: [[-1.576, -.442, .104, .706, 1.632], [-1.781, -.513, .128, .736, 1.652], [-1.736, -.517, .12, .715, 1.67], [-1.668, -.529, .067, .657, 1.633], [-1.616, -.524, .051, .632, 1.614], [-1.553, -.559, -.006, .514, 1.616]],
       21: [[-1.884, -.444, .219, .875, 2.039], [-1.795, -.468, .223, .85, 1.786], [-1.743, -.472, .2, .824, 1.769], [-1.688, -.515, .125, .734, 1.672], [-1.596, -.496, .1, .7, 1.626], [-1.625, -.589, -.024, .531, 1.594]]}
MIN_SEDUTE = 200; SCADE = 60                   # giorni dopo cui una previsione mai misurata (titolo uscito) si conta a parte
VERSIONE = 1

def oscillazione(c):
    """Quanto si muove il titolo in una seduta, dalle sole chiusure definitive (al massimo le ultime 251). Conta di più il periodo recente; i salti da conti sono smussati."""
    c = [float(x) for x in c[-251:]]
    if len(c) < MIN_SEDUTE or min(c) <= 0: return None
    q = [math.log(b / a) ** 2 for a, b in zip(c, c[1:])]; m = sum(q) / len(q)
    if not m > 1e-9: return None
    q = [min(x, 12.25 * m) for x in q]
    def ew(a):
        w, s, n = 1., 0., 0.
        for x in reversed(q): s += w * x; n += w; w *= 1 - a
        return s / n
    return math.sqrt(.4 * ew(.06) + .3 * ew(.03) + .3 * sum(q) / len(q))

def quantili(v, h): return TAB[h][sum(v >= b for b in BIN)]
def fascia(p, v, h):
    """I prezzi ai cinque gradini: 5, 25, 50, 75, 95 su 100."""
    k = v * math.sqrt(h); return [p * math.exp(q * k) for q in quantili(v, h)]

def aggiorna(doc, pubblici, serie, completa, oggi):
    """La pagella. Ogni giorno scrive la previsione di ogni titolo pubblico (basta l'oscillazione: la fascia ne segue) e, quando le sedute sono passate, guarda se il prezzo ci è rimasto dentro.
    serie(t) dà {c, d}; completa(t, giorno) dice se quella barra è definitiva. Una previsione scritta non si tocca più e si misura una volta sola."""
    if not isinstance(doc, dict) or doc.get("v") != VERSIONE: doc = {"v": VERSIONE, "dal": "", "log": {}, "tot": {}, "persi": 0}
    log, tot, persi = doc["log"], doc["tot"], int(doc.get("persi") or 0)
    def buone(t):
        s = serie(t)
        if not s or not s.get("d"): return None
        n = len(s["d"]) - (0 if completa(t, s["d"][-1]) else 1); return s["d"][:n], s["c"][:n]
    B = {}
    for h in H:
        L = log.setdefault(str(h), {}); T = tot.setdefault(str(h), {"n": 0, "a": 0, "m": 0, "s": 0, "g": {}})
        for d in sorted(L):
            for t in list(L[d]):
                if t not in B: B[t] = buone(t)
                if B[t] and d in B[t][0]:
                    D, C = B[t]; i = D.index(d)
                    if i + h < len(C) and C[i] > 0:
                        v = L[d].pop(t) / 1e5; z = math.log(C[i + h] / C[i]) / (v * math.sqrt(h)); q = quantili(v, h); g = T["g"].setdefault(d, [0, 0])
                        T["n"] += 1; T["a"] += q[0] <= z <= q[4]; T["m"] += q[1] <= z <= q[3]; T["s"] += z < q[0]; g[0] += 1; g[1] += q[0] <= z <= q[4]
            if L[d] and d < (oggi - timedelta(days=SCADE)).isoformat(): persi += len(L[d]); L[d] = {}
            if not L[d]: del L[d]
    for t in pubblici:
        if t.endswith("-USD"): continue
        if t not in B: B[t] = buone(t)
        if not B[t] or not B[t][0]: continue
        D, C = B[t]; d = D[-1]
        if d < (oggi - timedelta(days=6)).isoformat(): continue
        v = oscillazione(C)
        if not v: continue
        for h in H:
            g = tot[str(h)]["g"].get(d); L = log[str(h)]
            if t not in L.get(d, {}) and not g: L.setdefault(d, {})[t] = max(1, round(v * 1e5))
        doc["dal"] = doc.get("dal") or d
    doc["persi"] = persi; return doc

def pagella(doc, quando):
    """Il riassunto piccolo che scarica l'app."""
    out = {"updated": quando, "dal": doc.get("dal") or "", "persi": doc.get("persi") or 0}
    for h in H:
        T = doc["tot"][str(h)]; out[str(h)] = {"n": T["n"], "a": T["a"], "m": T["m"], "s": T["s"], "g": len(T["g"]), "att": sum(len(x) for x in doc["log"][str(h)].values())}
    return out
