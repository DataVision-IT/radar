"""ISIN dei titoli americani da Wikidata (dati aperti, licenza CC0).
Yahoo non restituisce quasi mai l'ISIN, quindi si chiede a Wikidata: serve solo a velocizzare la ricerca nell'app del broker,
che resta il posto dove controllare nome e codice. Per non mostrare un codice sbagliato si accetta il risultato solo se:
 - il ticker corrisponde a un'unica azienda (nessuna ambiguità);
 - la quotazione non ha una data di fine (titolo ancora quotato);
 - l'ISIN ha formato e cifra di controllo validi e inizia con US."""
import json, re, time, urllib.parse, urllib.request

URL = "https://query.wikidata.org/sparql"
UA = "TradingRadar/1.0 (https://github.com/DataVision-IT/radar; uso personale)"
TICKER_RE = re.compile(r"^[A-Z]{1,5}$")
CHUNK = 80


def isin_ok(x):
    if not isinstance(x, str) or not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]", x): return False
    tot = 0
    for i, ch in enumerate(reversed("".join(str(int(c, 36)) for c in x))):
        d = int(ch) * (2 if i % 2 else 1); tot += d - 9 if d > 9 else d
    return tot % 10 == 0


def query(tickers):
    vals = " ".join('"%s"' % t for t in tickers)
    return ("SELECT ?t ?isin WHERE { VALUES ?t { %s } ?c p:P414 ?s . ?s pq:P249 ?t . "
            "FILTER NOT EXISTS { ?s pq:P582 ?fine } ?c wdt:P946 ?isin . }" % vals)


def parse(data, richiesti):
    """Dal JSON di Wikidata: {ticker: isin} solo dove il risultato è unico e valido."""
    per = {}
    try:
        for b in data["results"]["bindings"]:
            t = b["t"]["value"]; v = b["isin"]["value"]
            if t in richiesti: per.setdefault(t, set()).add(v)
    except (KeyError, TypeError):
        return {}
    return {t: next(iter(v)) for t, v in per.items() if len(v) == 1 and isin_ok(next(iter(v))) and next(iter(v)).startswith("US")}


def scarica(tickers, aprire=urllib.request.urlopen, timeout=40):
    body = urllib.parse.urlencode({"query": query(tickers), "format": "json"}).encode()
    req = urllib.request.Request(URL, data=body, headers={"User-Agent": UA, "Accept": "application/sparql-results+json",
                                                          "Content-Type": "application/x-www-form-urlencoded"})
    with aprire(req, timeout=timeout) as r:
        return json.loads(r.read(2_000_000).decode("utf-8"))


def isin_us(tickers, aprire=urllib.request.urlopen, max_s=90, pausa=2.0):
    """{ticker: isin} per i ticker americani semplici; non solleva mai errori."""
    ok = sorted({t for t in tickers if isinstance(t, str) and TICKER_RE.match(t)})
    out, t0 = {}, time.time()
    for i in range(0, len(ok), CHUNK):
        if time.time() - t0 > max_s: break
        blocco = ok[i:i + CHUNK]
        try:
            out.update(parse(scarica(blocco, aprire), set(blocco)))
        except Exception as e:
            dettaglio = ""
            if hasattr(e, "code"):
                try: dettaglio = f" {e.code} {str(e.read(300).decode('utf-8', 'replace'))[:200]!r}"
                except Exception: dettaglio = f" {e.code}"
            print(f"[isin] Wikidata non raggiungibile: {type(e).__name__}{dettaglio}", flush=True)
            break
        if pausa and i + CHUNK < len(ok): time.sleep(pausa)
    return out
