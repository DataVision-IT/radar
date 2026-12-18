"""Controllo incrociato dei prezzi: confronta l'ultima chiusura completa di Yahoo con quella di una seconda fonte (Twelve Data, piano gratuito).

Perché: Yahoo è gratuito ma non ufficiale. Un secondo prezzo indipendente scopre dati sbagliati, in ritardo o non rettificati.
Limiti del piano gratuito (verificati sul sito del fornitore): solo mercati USA, 8 crediti al minuto, 800 al giorno, uso personale.
Quindi: solo titoli americani, pochi per volta, e mai bloccante. Senza chiave (TWELVEDATA_API_KEY) non fa niente.
La chiave sta solo nei segreti di GitHub e viene usata solo da questo script: l'app sul telefono non la vede mai.
"""
import json, re, time, urllib.parse, urllib.request
from datetime import datetime, timezone

API = "https://api.twelvedata.com/time_series"
BATCH = 8            # un credito per simbolo, limite 8 al minuto
PAUSA = 62           # secondi tra un gruppo e l'altro
MAX_TITOLI = 24      # per scansione: 3 gruppi, circa 2 minuti di attesa
OK_PCT = 0.5         # scarto accettabile
LIEVE_PCT = 2.0      # fino a qui può essere un dividendo staccato dopo quella seduta (Yahoo ricalcola i prezzi passati)

TK_US = re.compile(r"^[A-Z]{1,5}(-[A-Z])?$")


def us_ticker(t):
    """Titoli americani nella forma che Twelve Data capisce. Esclude Milano, Europa, indici, cambi e cripto."""
    t = str(t or "").upper()
    if not TK_US.match(t): return None
    return t.replace("-", ".")   # BRK-B -> BRK.B


def seduta_completa(ser, oggi_et):
    """Indice dell'ultima chiusura sicuramente completa: se l'ultima barra è di oggi (può essere parziale) si usa la precedente."""
    d = ser.get("d") or []
    if len(d) < 2: return None
    i = len(d) - 1
    if d[i][:10] >= oggi_et: i -= 1
    return i if i >= 0 else None


def esito(pct):
    a = abs(pct)
    return "ok" if a <= OK_PCT else ("lieve" if a <= LIEVE_PCT else "diverso")


def confronta(yahoo_close, td_close):
    try:
        y, t = float(yahoo_close), float(td_close)
    except (TypeError, ValueError):
        return None
    if not (y > 0 and t > 0): return None
    return round((y - t) / t * 100, 2)


def _estrai(blocco):
    """Dal blocco di un simbolo: {data: chiusura}. Vuoto se errore."""
    if not isinstance(blocco, dict) or blocco.get("status") == "error": return {}
    out = {}
    for v in blocco.get("values") or []:
        try: out[str(v["datetime"])[:10]] = float(v["close"])
        except (KeyError, TypeError, ValueError): continue
    return out


def interpreta(data, simboli):
    """Risposta di Twelve Data -> {simbolo: {data: chiusura}}. Con un solo simbolo la risposta non ha il livello del nome."""
    if not isinstance(data, dict): return {}
    if "values" in data or data.get("status") == "error":
        return {simboli[0]: _estrai(data)} if len(simboli) == 1 else {}
    return {s: _estrai(data.get(s)) for s in simboli}


def scarica(simboli, key, aprire=None):
    q = urllib.parse.urlencode({"symbol": ",".join(simboli), "interval": "1day", "outputsize": 5, "apikey": key})
    req = urllib.request.Request(f"{API}?{q}", headers={"User-Agent": "TradingRadar-verifica"})
    with (aprire or urllib.request.urlopen)(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def verifica(rows, priorita, key, oggi_et, prec=None, aprire=None, pausa=PAUSA, max_titoli=MAX_TITOLI):
    """rows: {ticker: riga con 'ser'}; priorita: ticker in ordine di importanza; prec: {ticker: vf} della scansione precedente.
    Ritorna {ticker: {"p": scarto %, "d": data, "e": esito}}. Mai solleva: in caso di problemi restituisce quello che ha."""
    out, prec = {}, prec or {}
    if not key: return out
    da_fare = []
    for t in priorita:
        r = rows.get(t); s = us_ticker(t)
        if not r or not s: continue
        i = seduta_completa(r["ser"], oggi_et)
        if i is None: continue
        d = r["ser"]["d"][i][:10]
        v = prec.get(t)
        if isinstance(v, dict) and v.get("d") == d and v.get("e") in ("ok", "lieve", "diverso"):
            out[t] = v; continue            # già controllata per quella seduta: niente chiamata, niente crediti
        da_fare.append((t, s, d, r["ser"]["c"][i]))
        if len(da_fare) >= max_titoli: break
    for k in range(0, len(da_fare), BATCH):
        gruppo = da_fare[k:k + BATCH]
        if k and pausa: time.sleep(pausa)
        try:
            ris = interpreta(scarica([s for _, s, _, _ in gruppo], key, aprire), [s for _, s, _, _ in gruppo])
        except Exception as e:      # rete, limite superato, risposta strana: si salta il gruppo
            print(f"[verifica] gruppo saltato: {type(e).__name__}", flush=True)
            continue
        for t, s, d, y in gruppo:
            p = confronta(y, ris.get(s, {}).get(d))
            if p is not None: out[t] = {"p": p, "d": d, "e": esito(p)}
    return out
