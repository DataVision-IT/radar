"""Mercati: indici, materie prime e valute, solo da guardare (niente CFD, niente segnali). Finisce in data/mercati.json: dati pubblici, nessun titolo dell'utente."""
import sys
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

def riga(s, g, n, u, a, D, C):
    """D date, C chiusure. Niente variazione del giorno quando il salto viene dal cambio di contratto (materie prime)."""
    k = [(d, float(c)) for d, c in zip(D, C) if c == c and c > 0]
    if len(k) < 60: return None
    D, C = [x[0] for x in k], [x[1] for x in k]; m = sorted(abs(b / a - 1) for a, b in zip(C[-120:-1], C[-119:]))[len(C[-120:-1]) // 2]
    ch = C[-1] / C[-2] - 1; r = {"n": n, "g": g, "u": u, "a": a, "d": D[-1], "p": cifre(C[-1]), "ch": round(ch * 100, 2), "s": [cifre(x) for x in C[-60:]], "m1": round((C[-1] / C[-min(22, len(C))] - 1) * 100, 1), "lo": cifre(min(C[-252:])), "hi": cifre(max(C[-252:]))}
    if len(C) >= 240: r["y1"] = round((C[-1] / C[-min(253, len(C))] - 1) * 100, 1)
    if s.endswith("=F") and abs(ch) > max(.08, 6 * m): r["rol"] = 1; r["ch"] = None
    return r

def leggi():
    import yfinance as yf
    S = [x[0] for x in LISTA]; df = yf.download(S, period="14mo", interval="1d", auto_adjust=True, group_by="ticker", threads=True, progress=False); K = {}
    for s in S:
        try: c = df[s]["Close"].dropna(); K[s] = ([d.strftime("%Y-%m-%d") for d in c.index], [float(x) for x in c])
        except Exception: pass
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
    try: K = (lettore or leggi)()
    except Exception as e: print(f"[mercati] non letti: {type(e).__name__}", file=sys.stderr); return prima
    L = [r for x in LISTA if x[0] in K for r in [riga(*x, *K[x[0]])] if r]
    print(f"[mercati] {len(L)} su {len(LISTA)}", file=sys.stderr)
    return {"updated": now.isoformat(), "l": L} if len(L) >= 8 else prima
