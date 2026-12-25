"""Titoli acquistabili su Trade Republic (Italia): dall'elenco ufficiale in PDF al codice di borsa usato dall'app.
Elenco: https://assets.traderepublic.com/assets/files/IT/Instrument_Universe_IT_en.pdf (ISIN e nome). ISIN -> codice: OpenFIGI, servizio aperto.
Il risultato è un documento privato su Supabase (extras/trade): righe [isin, nome, tipo A azione / E altro, codice Yahoo o "", scambi medi al giorno in milioni di dollari].
Gira una volta alla settimana e traduce solo gli ISIN nuovi. Prima volta: circa un'ora."""
import io, json, re, sys, time, urllib.request, urllib.error
from datetime import datetime, timezone

URL = "https://assets.traderepublic.com/assets/files/IT/Instrument_Universe_IT_en.pdf"
FIGI = "https://api.openfigi.com/v3/mapping"
RIGA = re.compile(r"\s*([A-Z]{2}[A-Z0-9]{9}\d)\s+(.+)")
VERSIONE = 1
USA = ("UN", "UW", "UQ", "UR", "UA", "UF", "UP")          # borse vere: "US" da solo può essere un mercato secondario (OTC)
SUFF = {"IM": ".MI", "GY": ".DE", "FP": ".PA", "NA": ".AS", "BB": ".BR", "SM": ".MC", "LN": ".L", "SW": ".SW", "SE": ".SW", "DC": ".CO", "SS": ".ST", "FH": ".HE",
        "NO": ".OL", "AV": ".VI", "PL": ".LS", "ID": ".IR", "JT": ".T", "AT": ".AX", "CT": ".TO", "CV": ".V", "HK": ".HK", "PW": ".WA", "GA": ".AT", "SP": ".SI", "SJ": ".JO", "IT": ".TA", "MM": ".MX"}
CASA = {"IT": ["IM"], "DE": ["GY"], "FR": ["FP"], "NL": ["NA", "IM", "FP", "BB"], "BE": ["BB"], "ES": ["SM"], "GB": ["LN", "IM"], "CH": ["SW", "SE"], "DK": ["DC"], "SE": ["SS"], "FI": ["FH"], "NO": ["NO"],
        "AT": ["AV"], "PT": ["PL"], "IE": ["ID", "LN"], "JP": ["JT"], "AU": ["AT"], "CA": ["CT", "CV"], "HK": ["HK"], "CN": ["HK"], "PL": ["PW"], "GR": ["GA"], "SG": ["SP"], "ZA": ["SJ"], "IL": ["IT"], "MX": ["MM"],
        "LU": ["IM", "FP", "NA", "GY", "PW", "SS"], "JE": ["LN", "SS"], "GG": ["LN"], "IM": ["LN"], "KY": ["HK"], "BM": ["HK", "NO", "LN"], "VG": ["LN", "HK"]}
CAMBIO = {".T": .0064, ".HK": .128, ".L": .0127, ".AX": .66, ".TO": .72, ".V": .72, ".ST": .1, ".OL": .095, ".CO": .15, ".WA": .27, ".SI": .77, ".JO": .00055, ".TA": .0027, ".MX": .055, ".SW": 1.2}   # verso il dollaro, ordine di grandezza: serve solo a escludere i titoli poco scambiati

def leggi_pdf(dati):
    """[(isin, nome, tipo)]: le pagine 'Stocks' sono azioni, tutto il resto (ETF, ETC...) è E."""
    import pypdf
    return righe([p.extract_text() or "" for p in pypdf.PdfReader(io.BytesIO(dati)).pages])

def righe(pagine):
    out, visti, tipo = [], set(), "A"
    for t in pagine:
        m = re.search(r"TRADING UNIVERSE -\s*\n(.*)", t)
        if m: tipo = "A" if m.group(1).strip().lower().startswith("stock") else "E"
        for r in t.split("\n"):
            m = RIGA.match(r)
            if m and m.group(1) not in visti: visti.add(m.group(1)); out.append((m.group(1), m.group(2).strip()[:60], tipo))
    return out

def yahoo(cod, tk):
    """Dal codice OpenFIGI ai possibili codici Yahoo, il più probabile per primo."""
    tk = tk.strip().upper()
    if cod in USA:
        tk = tk.replace("/", "-"); return [tk] if re.fullmatch(r"[A-Z]{1,5}(-[A-Z])?", tk) else []
    s = SUFF.get(cod)
    if not s: return []
    if s == ".HK": return [tk.zfill(4) + s] if tk.isdigit() else []
    if s == ".T": return [tk + s] if re.fullmatch(r"\d{3}[0-9A-Z]", tk) else []
    if s == ".MX": tk = tk.replace("*", "").replace("/", "-")
    if s == ".L":
        tk = tk.rstrip("/")
        if re.fullmatch(r"0[A-Z0-9]{3}", tk): return []   # listino internazionale di Londra: copie di titoli esteri, quasi senza scambi
    tk = tk.replace("/", "-").replace(" ", "-")
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9\-]{0,11}", tk): return []
    if s in (".ST", ".CO") and "-" not in tk and len(tk) > 2 and tk[-1] in "ABCD": return [tk[:-1] + "-" + tk[-1] + s, tk + s]
    if s == ".TO" and tk.endswith("-U"): tk = tk[:-1] + "UN"
    return [tk + s]

def candidati(isin, tipo, quot, nostri=()):
    """quot: ["UN:NVDA", ...]. Prima i codici che l'app usa già, poi la borsa di casa, poi New York, poi le altre."""
    per = {}
    for q in quot:
        c, _, t = q.partition(":"); per.setdefault(c, t)
    ord_ = ["IM", "GY", "NA", "FP", "SW", "SE", "LN"] if tipo == "E" else (CASA.get(isin[:2], []) if isin[:2] not in ("US", "CA") else []) + list(USA) + CASA.get(isin[:2], []) + ["LN", "HK", "GY", "FP", "NA", "SS", "NO", "PW", "CT", "AT", "SP"]
    out = []
    for c in dict.fromkeys(ord_):
        if c in per:
            for y in yahoo(c, per[c]):
                if y not in out: out.append(y)
    tutti = [y for c, t in per.items() for y in yahoo(c, t)]
    return list(dict.fromkeys([y for y in tutti if y in nostri] + out))[:4]

def figi(isin, aprire=urllib.request.urlopen, max_s=5400, salva=None):
    """{isin: ["UN:NVDA", ...]}; 10 ISIN per richiesta, rispettando i limiti dichiarati dal servizio."""
    out, t0 = {}, time.time(); buone = set(USA) | set(SUFF)
    for i in range(0, len(isin), 10):
        if time.time() - t0 > max_s: break
        b = isin[i:i + 10]; D, attesa = None, .4
        for _ in range(5):
            try:
                with aprire(urllib.request.Request(FIGI, data=json.dumps([{"idType": "ID_ISIN", "idValue": x} for x in b]).encode(), headers={"Content-Type": "application/json"}), timeout=60) as r:
                    D = json.loads(r.read()); attesa = float(r.headers.get("ratelimit-reset") or 3) + .3 if int(r.headers.get("ratelimit-remaining") or 1) <= 0 else .4
                break
            except urllib.error.HTTPError as e: time.sleep(float(e.headers.get("ratelimit-reset") or 15) + 1)
            except Exception: time.sleep(10)
        if D is None: continue
        for x, d in zip(b, D): out[x] = sorted({f"{f['exchCode']}:{f['ticker']}" for f in d.get("data") or [] if f.get("exchCode") in buone and f.get("ticker")})
        if salva and i % 2000 == 1990: salva(out)
        time.sleep(attesa)
    return out

def scambi(tick, scarica):
    """{codice: milioni di dollari scambiati al giorno}, solo per i codici che rispondono con prezzi recenti."""
    out = {}
    for i in range(0, len(tick), 120):
        b = tick[i:i + 120]
        try: df = scarica(b)
        except Exception as e: print(f"[trade] prezzi saltati: {type(e).__name__}", file=sys.stderr); time.sleep(20); continue
        for t in b:
            try: c = df["Close"][t].dropna(); v = df["Volume"][t].reindex(c.index).fillna(0)
            except (KeyError, TypeError): continue
            if len(c) < 5 or (datetime.now(timezone.utc).date() - c.index[-1].date()).days > 10: continue
            k = CAMBIO.get("." + t.rsplit(".", 1)[1], 1.1) if "." in t else 1
            out[t] = round(float((c * v).tail(20).mean()) * k / 1e6, 2)
        time.sleep(1)
    return out

def scegli(cand, vol):
    ok = [c for c in cand if c in vol]
    if not ok: return "", 0
    m = max(vol[c] for c in ok); return next(((c, vol[c]) for c in ok if vol[c] >= m * .1 or vol[c] >= 5), (ok[0], vol[ok[0]]))   # la borsa di casa, se lì si scambia davvero

def main():
    import scan as S, yfinance as yf
    if not S.cloud_ready(): print("[trade] Supabase non configurato", file=sys.stderr); return
    with urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"}), timeout=90) as r: L = leggi_pdf(r.read(20_000_000))
    if len(L) < 5000: print(f"[trade] elenco sospetto: {len(L)} righe, tengo quello vecchio", file=sys.stderr); sys.exit(1)
    orig = S.os.environ.get("ROOM_CODE", ""); S.os.environ["ROOM_CODE"] = S.rooms()[0]
    try: Q = (S.cloud_get("extras", "trade_figi") or {}); Q = Q.get("q") or {} if Q.get("v") == VERSIONE else {}
    finally: S.os.environ["ROOM_CODE"] = orig
    def salva(nuovi):
        S.os.environ["ROOM_CODE"] = S.rooms()[0]
        try: S.cloud_put("extras", "trade_figi", {"v": VERSIONE, "q": {**Q, **nuovi}})
        finally: S.os.environ["ROOM_CODE"] = orig
    vivi = {x[0] for x in L}; Q = {k: v for k, v in Q.items() if k in vivi}; mancano = [x[0] for x in L if x[0] not in Q]
    print(f"[trade] elenco: {len(L)} strumenti, {len(mancano)} ISIN da tradurre", file=sys.stderr)
    Q.update(figi(mancano, salva=salva)); salva({})
    nostri = {t for t, _, _ in S.build_universe([])}; cand = {x[0]: candidati(x[0], x[2], Q.get(x[0], []), nostri) for x in L}
    tutti = list(dict.fromkeys(t for c in cand.values() for t in c)); vol = scambi(tutti, lambda b: yf.download(b, period="2mo", progress=False, auto_adjust=True, group_by="column", threads=True))
    if len(vol) < 2000: print(f"[trade] solo {len(vol)} prezzi letti: tengo l'elenco vecchio", file=sys.stderr); sys.exit(1)
    meta = {m["isin"]: t for t, m in S.ETF_META.items() if m.get("isin")}; R = []
    for i, n, k in L:
        t, v = (meta[i], vol.get(meta[i], 0)) if i in meta else scegli(cand[i], vol); R.append([i, n, k, t, v])
    doc = {"at": datetime.now(timezone.utc).isoformat(), "n": len(R), "i": R}
    esiti = S.each_room(lambda: S.cloud_put("extras", "trade", doc))
    print(f"[trade] {len(R)} strumenti, {sum(1 for r in R if r[3])} con un codice di borsa; già nell'app {sum(1 for r in R if r[3] in nostri)}; salvato {esiti}", file=sys.stderr)
    from collections import Counter
    print("[trade] per borsa:", Counter((r[2], r[3].rsplit('.', 1)[1] if '.' in r[3] else 'USA' if r[3] else 'nessuna') for r in R).most_common(45), file=sys.stderr)
    su = {r[3] for r in R}; print("[trade] nostri non trovati su Trade:", len(nostri - su), sorted(t for t in S.PINNED | S.NOTI | S.MIB if t not in su), file=sys.stderr)

if __name__ == "__main__": main()
