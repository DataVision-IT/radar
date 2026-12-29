"""Mercati: indici, materie prime e valute, solo da guardare (niente CFD, niente segnali). Finisce in data/mercati.json: dati pubblici, nessun titolo dell'utente."""
import re, sys
from datetime import datetime, timezone

# sigla della fonte, gruppo, nome, unità, strumenti dell'app che lo seguono
LISTA = (("^GSPC", "ind", "S&P 500", "USA, 500 grandi società", "VUAA.MI"), ("^NDX", "ind", "Nasdaq-100", "USA, soprattutto tecnologia", "CSNDX.MI"),
         ("FTSEMIB.MI", "ind", "FTSE MIB", "Italia, 40 società", "FMI.MI"), ("^STOXX50E", "ind", "Euro Stoxx 50", "Zona euro, 50 società", "MEUD.MI"),
         ("^GDAXI", "ind", "DAX", "Germania, 40 società", ""), ("^N225", "ind", "Nikkei 225", "Giappone", "VJPN.MI"),
         ("GC=F", "mat", "Oro", "dollari l'oncia", "SGLN.MI"), ("SI=F", "mat", "Argento", "dollari l'oncia", ""), ("BZ=F", "mat", "Petrolio Brent", "dollari al barile", ""),
         ("NG=F", "mat", "Gas naturale USA", "dollari per milione di BTU", ""), ("HG=F", "mat", "Rame", "dollari la libbra", ""),
         ("EURUSD=X", "val", "Euro / Dollaro", "dollari per 1 €", ""), ("EURGBP=X", "val", "Euro / Sterlina", "sterline per 1 €", ""),
         ("EURCHF=X", "val", "Euro / Franco", "franchi per 1 €", ""), ("EURJPY=X", "val", "Euro / Yen", "yen per 1 €", ""))

ORA = {"FTSEMIB.MI": "Europe/Rome", "^GDAXI": "Europe/Berlin", "^STOXX50E": "Europe/Berlin", "^N225": "Asia/Tokyo", "^GSPC": "America/New_York", "^NDX": "America/New_York"}

def cifre(v): return float(f"{v:.6g}")

def riga(s, g, n, u, a, D, C, contratto=None):
    """D date, C chiusure. Le materie prime si misurano sullo stesso contratto (D, C del contratto di oggi): la serie continua salta da una scadenza all'altra
    e il 28/12/2026 dava il petrolio a -3% invece di -0,3%, e il rame in salita invece che in calo. Senza il contratto la variazione non si mostra."""
    k = [(d, float(c)) for d, c in zip(D, C) if c == c and c > 0]
    if len(k) < 60: return None
    D, C = [x[0] for x in k], [x[1] for x in k]
    ch = C[-1] / C[-2] - 1; r = {"n": n, "g": g, "u": u, "a": a, "d": D[-1], "p": cifre(C[-1]), "ch": round(ch * 100, 2), "s": [cifre(x) for x in C[-60:]], "m1": round((C[-1] / C[-min(22, len(C))] - 1) * 100, 1), "lo": cifre(min(C[-252:])), "hi": cifre(max(C[-252:]))}
    if len(C) >= 240: r["y1"] = round((C[-1] / C[-min(253, len(C))] - 1) * 100, 1)
    if s.endswith("=F"):
        r["ch"] = r["m1"] = None; r["rol"] = 1
        T = [(d, float(c)) for d, c in zip(*contratto) if c == c and c > 0] if contratto else []
        if T and T[-1][0] < D[-1] and abs(C[-1] / T[-1][1] - 1) < .15: T.append((D[-1], C[-1]))      # seduta appena aperta: il contratto non ha ancora la barra di oggi, ma l'ultimo prezzo è il suo
        if len(T) >= 2 and T[-1][0] == D[-1] and abs(T[-1][1] / C[-1] - 1) < .02:      # stesso giorno e stesso prezzo: è davvero lui
            r["ch"] = round((T[-1][1] / T[-2][1] - 1) * 100, 2); del r["rol"]
            if len(T) >= 22: r["m1"] = round((T[-1][1] / T[-22][1] - 1) * 100, 1)
    return r

CONTRATTO = re.compile(r"[A-Z]{1,3}[FGHJKMNQUVXZ]\d{2}\.[A-Z]{3}")

def leggi(noti=None):
    """noti: i contratti dell'ultima volta, se oggi la fonte non li dice. Un contratto sbagliato non passa il controllo del prezzo in riga()."""
    import yfinance as yf
    S = [x[0] for x in LISTA]; df = yf.download(S, period="14mo", interval="1d", auto_adjust=True, group_by="ticker", threads=True, progress=False); K = {}
    for s in S:
        try: c = df[s]["Close"].dropna(); K[s] = ([d.strftime("%Y-%m-%d") for d in c.index], [float(x) for x in c])
        except Exception: pass
    for s in [x for x in S if not K.get(x) or len(K[x][0]) < 60]:      # scaricandole insieme ogni tanto una si perde: si richiede da sola
        try: c = yf.Ticker(s).history(period="14mo")["Close"].dropna(); K[s] = ([d.strftime("%Y-%m-%d") for d in c.index], [float(x) for x in c])
        except Exception as e: K.pop(s, None); print(f"[mercati] una fonte non letta: {type(e).__name__}", file=sys.stderr)
    for s in [x for x in K if x.endswith("=F")]:
        try:
            try: c = str(yf.Ticker(s).info.get("underlyingSymbol") or "")
            except Exception: c = ""
            c = c if CONTRATTO.fullmatch(c) else str((noti or {}).get(s) or "")
            if CONTRATTO.fullmatch(c): h = yf.Ticker(c).history(period="3mo")["Close"].dropna(); K[s] = (*K[s], ([d.strftime("%Y-%m-%d") for d in h.index], [float(x) for x in h]), c)
        except Exception as e: print(f"[mercati] contratto non letto: {type(e).__name__}", file=sys.stderr)
    ult = max((k[0][-1] for k in K.values() if k[0]), default=""); vecchi = [s for s, k in K.items() if k[0] and k[0][-1] < ult and not s.endswith(("=F", "=X"))]
    if vecchi:      # la fonte a volte salta la chiusura di oggi: si prende l'ultimo prezzo dalle barre orarie
        try:
            h = yf.download(vecchi, period="5d", interval="60m", auto_adjust=True, group_by="ticker", threads=True, progress=False)
            for s in vecchi:
                c = h[s]["Close"].dropna(); c = c.tz_convert(ORA[s]) if getattr(c.index, "tz", None) is not None else c      # scaricate insieme arrivano tutte con il fuso della prima
                g = c.index[-1].strftime("%Y-%m-%d") if len(c) else ""
                if g > K[s][0][-1] and .8 < float(c.iloc[-1]) / K[s][1][-1] < 1.25: K[s][0].append(g); K[s][1].append(float(c.iloc[-1]))
        except Exception as e: print(f"[mercati] barre orarie: {type(e).__name__}", file=sys.stderr)
    return K

def aggiorna(prima, lettore=None, now=None):
    now = now or datetime.now(timezone.utc)
    noti = {k: v for k, v in ((prima or {}).get("k") or {}).items()} if isinstance(prima, dict) and isinstance((prima or {}).get("k"), dict) else {}
    try: K = lettore() if lettore else leggi(noti)
    except Exception as e: print(f"[mercati] non letti: {type(e).__name__}", file=sys.stderr); return prima
    L = [r for x in LISTA if x[0] in K for r in [riga(*x, *K[x[0]][:3])] if r]
    print(f"[mercati] {len(L)} su {len(LISTA)}, senza variazione {sum(r['ch'] is None for r in L)}", file=sys.stderr)
    return {"updated": now.isoformat(), "l": L, "k": {**noti, **{s: v[3] for s, v in K.items() if len(v) > 3}}} if len(L) >= 8 else prima
