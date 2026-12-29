"""Da tenere d'occhio: il termometro della paura e i cinque temi che più spesso muovono i mercati, con le notizie e le voci di questi giorni.
Il termometro ha passato l'esame (S&P 500 dal 1998): calo oltre il 3% nella settimana dopo 4 volte su 100 a mercato calmo, 14 nervoso, 27 agitato. I temi dicono cosa è successo, non cosa succederà.
Dati pubblici, uguali per tutti: data/temi.json. Nessun titolo dell'utente."""
import html, math, re, sys, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import fascia, notizie

# id, ricerca, parole che il titolo deve contenere, fondo che misura il tema, verso cattivo (-1 scende, +1 sale)
TEMI = (("ai", 'borse intelligenza artificiale chip Nvidia', r"intelligenza artificiale|\bai\b|\bia\b|nvidia|chip|semicondutt|openai|anthropic|data ?center|broadcom|\btsmc\b|\bamd\b", "SMH", -1),
        ("tassi", 'tassi Fed BCE mercati', r"\btass[io]\b|inflazion|\bfed\b|\bbce\b|warsh|lagarde|rendiment|treasury|\bbtp\b", "TLT", -1),
        ("guerre", 'petrolio Brent mercati guerra', r"guerr|attacc|raid|missil|petrol|brent|\bgas\b|iran|cuba|russia|ucraina|israele|hormuz|opec|tregua|\bpace\b", "BNO", 1),
        ("cina", 'dazi Cina chip export', r"\bdazi\b|\bcina\b|cines|pechino|terre rare|export|taiwan|trump", "MCHI", -1),
        ("credito", 'banche debito timori borsa', r"banc|debit|default|fallimen|spread|\bcredito\b|private credit|liquidit", "KBE", -1))
VOCE = re.compile(r"indiscrezion|\brumou?rs?\b|\bvoci (di|su|sull)|secondo (fonti|alcune fonti|la stampa|indiscrezioni|quanto riport)|\bfonti\b|\bsarebber?o?\b|\bavrebber?o?\b|\bstarebber?o?\b|allo studio|\bipotesi\b|trattativ|\bpotrebber?o?\b|possibile (indagine|accordo|vendita|offerta|attacco)", re.I)

GUIDE = re.compile(r"cos.?è\b|come funziona|guida (completa|a)\b|tutto quello che c|quiz|come investire", re.I)      # articoli di spiegazione, non notizie

def voce(h): return bool(VOCE.search(h))

def leggi_notizie(q):
    r = urllib.request.Request(notizie.URL.format(urllib.parse.quote(q + " when:2d")), headers={"User-Agent": "Mozilla/5.0 (TradingRadar, uso personale)", "Accept-Language": "it"})
    with urllib.request.urlopen(r, timeout=20) as f: return f.read(1_500_000)

def titoli(raw, parole, now, n=5):
    """Al massimo n, senza doppioni: il titolo deve parlare del tema e di affari. Prima le fonti finanziarie, poi le più recenti; le voci restano, segnate come tali (al massimo due)."""
    if b"<!DOCTYPE" in raw[:2000] or b"<!ENTITY" in raw: return []
    w = re.compile(parole, re.I); L = []
    for it in ET.fromstring(raw).findall(".//item"):
        src = (it.findtext("source") or "").strip()[:40]; h = html.unescape(it.findtext("title") or "").strip().lstrip("* "); u = (it.findtext("link") or "").strip()
        if src and h.endswith(" - " + src): h = h[:-len(src) - 3].strip()
        try: at = parsedate_to_datetime(it.findtext("pubDate") or "").astimezone(timezone.utc)
        except (TypeError, ValueError): continue
        if len(h) < 20 or not u.startswith("https://") or not -600 <= (now - at).total_seconds() <= 2.2 * 86400: continue
        if not w.search(h) or notizie.RUMORE.search(h) or notizie.CRIPTO.search(h) or GUIDE.search(h) or not (notizie.FONTI.search(src) or notizie.AFFARI.search(h)): continue
        L.append((not notizie.FONTI.search(src), -at.timestamp(), h, src, u, at))
    out, visti, voci = [], [], 0
    for _, _, h, src, u, at in sorted(L):
        k = set(re.findall(r"\w{4,}", h.lower())); v = voce(h)
        if any(len(k & z) >= .5 * max(1, min(len(k), len(z))) for z in visti) or v and voci >= 2: continue
        visti.append(k); voci += v; out.append({"h": h[:180], "s": src, "u": u[:700], "at": at.strftime("%Y-%m-%dT%H:%M:%SZ"), **({"v": 1} if v else {})})
        if len(out) >= n: break
    return sorted(out, key=lambda a: a["at"], reverse=True)

def mossa(C, verso):
    """Quanto si è mosso in 5 sedute, rispetto al suo normale. st: 0 tranquillo, 1 si muove, 2 si muove forte nel verso cattivo, -1 forte nel verso buono."""
    if len(C) < fascia.MIN_SEDUTE + 6: return None
    v = fascia.oscillazione(C[:-5]); r = math.log(C[-1] / C[-6])
    if not v: return None
    z = r / (v * math.sqrt(5)) * verso; return {"r5": round((C[-1] / C[-6] - 1) * 100, 1), "st": 2 if z >= 1.65 else -1 if z <= -1.65 else 1 if abs(z) >= 1 else 0}

def prezzi():
    import yfinance as yf
    out = {}
    for t in [x[3] for x in TEMI]:
        try: c = yf.Ticker(t).history(period="14mo")["Close"].dropna(); out[t] = ([d.strftime("%Y-%m-%d") for d in c.index], [float(x) for x in c])
        except Exception as e: print(f"[temi] prezzo non letto: {type(e).__name__}", file=sys.stderr)
    return out

def aggiorna(prima, vix=None, now=None, leggi_n=None, leggi_p=None, pausa=2):
    now = now or datetime.now(timezone.utc); V = {x.get("id"): x for x in (prima or {}).get("t") or [] if isinstance(x, dict)} if isinstance(prima, dict) else {}; P = (leggi_p or prezzi)(); L = []; letti = 0; fermo = False
    for k, q, w, t, verso in sorted(TEMI, key=lambda x: str((V.get(x[0]) or {}).get("na") or "")):      # prima il tema letto da più tempo: se Google si ferma a metà, non restano indietro sempre gli stessi
        r = {"id": k, "n": (V.get(k) or {}).get("n") or [], "na": (V.get(k) or {}).get("na") or ""}; m = mossa(P[t][1], verso) if t in P else None
        if m: r.update(m, d=P[t][0][-1])
        try:
            if not fermo: r["n"] = titoli((leggi_n or leggi_notizie)(q), w, now); r["na"] = now.isoformat(); letti += 1
        except Exception as e: fermo = getattr(e, "code", 0) in (403, 429, 503); print(f"[temi] notizie non lette: {type(e).__name__} {getattr(e, 'code', '')}", file=sys.stderr)
        lim = now.timestamp() - 3 * 86400; r["n"] = [a for a in r["n"] if datetime.fromisoformat(a["at"].replace("Z", "+00:00")).timestamp() > lim]
        L.append(r); time.sleep(pausa)
    L.sort(key=lambda r: [x[0] for x in TEMI].index(r["id"]))
    v = vix or (prima or {}).get("vix") if isinstance(prima, dict) or vix else None
    print(f"[temi] notizie {letti} su {len(TEMI)}, titoli {sum(len(r['n']) for r in L)}, voci {sum(a.get('v', 0) for r in L for a in r['n'])}, misurati {sum('st' in r for r in L)}, termometro {'sì' if v else 'no'}", file=sys.stderr)
    return {"updated": now.isoformat(), "vix": v, "t": L}

def avviso(vix, stato):
    """Un solo avviso quando il mercato diventa agitato (25). Torna a poter avvisare quando si è calmato davvero (sotto 20)."""
    if not vix or not vix.get("p"): return ""
    if vix["p"] >= 25 and stato.get("vix") != "alto":
        stato["vix"] = "alto"; return f"MERCATO AGITATO: il termometro della paura (VIX) è a {vix['p']:.0f}.\nIn passato, da qui, nella settimana dopo la borsa USA è scesa di oltre il 3% 27 volte su 100. A mercato calmo 4.\nNon vuol dire vendere: nella maggior parte dei casi poi è risalita. Guarda «Da tenere d'occhio» nell'app."
    if vix["p"] < 20: stato["vix"] = ""
    return ""
