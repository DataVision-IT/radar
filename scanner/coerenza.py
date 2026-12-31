"""Controllo di coerenza, ogni notte: i numeri dell'app stanno insieme tra loro?
Rifà i conti dai dati grezzi con formule scritte a parte e li confronta con quelli pubblicati. Non cerca pagine rotte (lo fa il giro a caso): cerca
numeri che si contraddicono, misure diverse per la stessa cosa, dati fermi e salti improvvisi. Scrive /tmp/coerenza.txt e /tmp/coerenza.json.
I registri sono pubblici: qui si stampano solo dati di mercato, mai la lista o gli importi dell'utente."""
import json, os, sys, time, urllib.request
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
import scan
SITO = os.getenv("SITO", "https://datavision-it.github.io/radar/")
def ok(v): return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) != float("inf")
def eta(s, now):
    try: return (now - datetime.fromisoformat(str(s).replace("Z", "+00:00"))).total_seconds() / 3600
    except (TypeError, ValueError): return 1e9
def limite(now):
    """Ore concesse dall'ultimo aggiornamento: di notte tra martedì e sabato 14, dopo il fine settimana di più."""
    return {6: 40, 0: 64}.get(now.weekday(), 16)

def mercato(M, now, prima=None):
    o = []; I = M.get("items") or []; az = [x for x in I if x.get("s") != "ETF"]
    if eta(M.get("updated"), now) > limite(now): o.append("prezzi fermi da %d ore" % min(9999, eta(M.get("updated"), now)))
    dop = [t for t, n in Counter(x.get("t") for x in I).items() if n > 1]
    if dop: o.append("titoli doppi: " + ", ".join(map(str, dop[:5])))
    male = []; gruppi = defaultdict(list); ent = 0
    for x in I:
        m = x.get("m") or {}; p, c = m.get("price"), x.get("c") or []
        if not ok(p) or p <= 0: male.append(x["t"]); continue
        if (c and ok(c[-1]) and abs(c[-1] / p - 1) > .005) or not 0 <= m.get("rsi", 50) <= 100 or (ok(m.get("high52")) and p > m["high52"] * 1.005): male.append(x["t"])
        s = scan.score(x, m); ent += s["signal"] == "ENTRA" and x.get("s") != "ETF" and x["t"] not in scan.CALCIO
        if s["signal"] == "ENTRA" and not (p > m["sma200"] and m["sma50"] > m["sma200"]): male.append(x["t"])
        if x.get("asof") and not x["t"].endswith("-USD"): gruppi[x["t"].rsplit(".", 1)[1] if "." in x["t"] else "US"].append((x["asof"], x["t"]))
    if male: o.append("prezzo e grafico non coincidono: %d (%s)" % (len(male), ", ".join(male[:4])))
    vecchi = [t for g in gruppi.values() for d, t in g if (date.fromisoformat(max(a for a, _ in g)) - date.fromisoformat(d)).days > 4]
    if len(vecchi) > max(3, len(I) * .02): o.append("prezzi rimasti indietro rispetto alla loro Borsa: %d (%s)" % (len(vecchi), ", ".join(vecchi[:4])))
    sb = sum(not x.get("fund") for x in az); sc = sum(not x.get("cal") for x in az)
    if az and sb > len(az) * .2: o.append("bilanci mancanti su %d azioni di %d" % (sb, len(az)))
    if az and sc > len(az) * .4: o.append("data dei conti non letta su %d azioni di %d" % (sc, len(az)))
    v = (prima or {}).get("entra")
    if ok(v) and max(v, ent) >= 20 and max(v, ent) > 3 * max(1, min(v, ent)): o.append("i DA VALUTARE sono passati da %d a %d in un giorno: da capire perché" % (v, ent))
    return o, {"entra": ent, "azioni": len(az), "senza_bilanci": sb, "senza_conti": sc}

def segnali(G, now):
    o = []; L = [e for e in G.get("log") or [] if isinstance(e, dict)]
    if not L: return ["registro dei segnali vuoto"]
    if eta(G.get("updated"), now) > limite(now): o.append("prova dal vivo ferma da %d ore" % min(9999, eta(G.get("updated"), now)))
    if G.get("total") != len(L): o.append("segnali: scritti %s, contati %d" % (G.get("total"), len(L)))
    for h in ("5", "20", "60"):
        v = [e["res"][h] for e in L if h in (e.get("res") or {})]; s = (G.get("summary") or {}).get(h)
        if bool(v) != bool(s): o.append("dopo %s sedute: tabella e registro non coincidono" % h); continue
        if not v: continue
        r = [a[0] for a in v]; x = [a[1] for a in v if a[1] is not None]
        conti = {"n": len(v), "pos": 100 * sum(a > 0 for a in r) / len(r), "avg": sum(r) / len(r)}
        if x: conti["exa"] = sum(x) / len(x)
        for k, a in conti.items():
            if ok(s.get(k)) and abs(s[k] - a) > (.51 if k == "pos" else .011): o.append("dopo %s sedute: %s vale %s, rifacendo il conto %.2f" % (h, k, s[k], a))
        if len(x) < len(v) * .9: o.append("dopo %s sedute: %d risultati senza confronto con l'indice" % (h, len(v) - len(x)))
        # stesso giorno, stessa Borsa, stesse sedute: l'indice deve aver fatto lo stesso per tutti
        idx = defaultdict(list)
        for e in L:
            a = (e.get("res") or {}).get(h)
            if a and a[1] is not None and "." not in e["t"] and "-" not in e["t"]: idx[e["d"]].append(a[0] - a[1])
        sf = [d for d, w in idx.items() if max(w) - min(w) > .1]
        if sf: o.append("dopo %s sedute: per i segnali del %s l'indice cambia da titolo a titolo" % (h, sf[0]))
        strani = [e["t"] for e in L if h in (e.get("res") or {}) and abs(e["res"][h][0]) > {"5": 60, "20": 100, "60": 200}[h]]
        if strani: o.append("dopo %s sedute: risultati troppo grandi, forse un frazionamento (%s)" % (h, ", ".join(strani[:4])))
    fermi = [e["t"] for e in L if not e.get("res") and (now.date() - date.fromisoformat(e["d"])).days > 14]
    if len(fermi) > max(2, len(L) * .03): o.append("segnali vecchi mai misurati: %d (%s)" % (len(fermi), ", ".join(fermi[:4])))
    ult = {}; rip = set()
    for e in sorted(L, key=lambda e: e["d"]):
        if e["t"] in ult and (date.fromisoformat(e["d"]) - date.fromisoformat(ult[e["t"]])).days < scan.SIG_PAUSE_DAYS: rip.add(e["t"])
        ult[e["t"]] = e["d"]
    if rip: o.append("segnali ripetuti prima della pausa: " + ", ".join(sorted(rip)[:4]))
    return o

def storico(B, now):
    o = []; S = (B or {}).get("setups") or {}; A = (S.get("all") or {}).get("tot") or {}
    if not A: return ["storico dei segnali non letto"]
    if eta(B.get("updated"), now) > 24 * 9: o.append("storico fermo da %d giorni" % min(999, eta(B.get("updated"), now) / 24))
    for k, s in S.items():
        t = s.get("tot") or {}; q = t.get("q") or []
        if t.get("n", 0) > A.get("n", 0): o.append("storico: %s ha più casi del totale" % k)
        if not ok(t.get("avgR")): continue
        if q and not min(q) <= t["avgR"] <= max(q): o.append("storico: la media di %s è fuori dai suoi stessi valori" % k)
        if sum((r or {}).get("n", 0) for r in (s.get("reg") or {}).values()) > t["n"]: o.append("storico: le fasi di %s superano il totale" % k)
        w = [(r["n"], r["avgR"]) for r in (s.get("reg") or {}).values() if ok((r or {}).get("avgR"))]
        if w and sum(n for n, _ in w) == t["n"] and abs(sum(n * r for n, r in w) / t["n"] - t["avgR"]) > .02: o.append("storico: le fasi di %s non danno la media totale" % k)
        # una media per operazione lontana più di 2 punti dall'indice, con R quasi zero, vuol dire misure diverse (è successo il 26/12/2026)
        if ok(t.get("excess")) and abs(t["excess"]) > 2 and abs(t["avgR"]) < .3: o.append("storico: %s, R %.2f ma %.2f punti dall'indice: misure non confrontabili" % (k, t["avgR"], t["excess"]))
    return o

TASSE_VISTE = date(2026, 12, 29)      # ultima volta che le aliquote di TOB in index.html sono state confrontate con le fonti
def tasse(now, viste=None):
    g = (now.date() - (viste or TASSE_VISTE)).days
    return ["tasse sugli acquisti di azioni (Italia, Francia, Spagna, Regno Unito, Irlanda) non ricontrollate da %d giorni" % g] if g > 180 and now.weekday() == 0 else []

def main():
    now = datetime.now(timezone.utc); J = lambda f: json.load(urllib.request.urlopen(urllib.request.Request(SITO + f + "?v=%d" % time.time(), headers={"User-Agent": "Mozilla/5.0"}), timeout=60))
    guai = []; app = {}; nuovo = {}
    nuvola = scan.cloud_ready() and scan.rooms(); memo = (scan.cloud_get("extras", "coerenza") or {}) if nuvola else {}
    prove = 0
    def prova(nome, f):
        nonlocal prove; prove += 1
        try: r = f(); guai.extend(r); print("[coerenza]", nome, "ok" if not r else "%d problemi" % len(r))
        except Exception as e: guai.append("%s: il controllo non è riuscito (%s)" % (nome, type(e).__name__)); print("[coerenza]", nome, type(e).__name__, str(e)[:120])
    def m():
        M = J("data/market.json"); r, n = mercato(M, now, memo); nuovo.update(n)
        app["sig"] = {x["t"]: [(s := scan.score(x, x["m"]))["signal"], s["total"]] for x in M["items"] if x.get("m") and x["t"] not in scan.CALCIO}; print("[coerenza]", M.get("updated"), n); return r
    prova("mercato", m); prova("segnali", lambda: segnali(J("data/signals.json"), now))
    def pg():
        P = J("data/pagella.json"); o = ["pagella delle previsioni ferma"] if eta(P.get("updated"), now) > 80 else []
        for h in ("5", "21"):
            q = P.get(h) or {}; n = q.get("n", 0)
            if not 0 <= q.get("s", 0) <= n or not 0 <= q.get("m", 0) <= q.get("a", 0) <= n: o.append("pagella a %s sedute: conti che non tornano" % h)
            elif q.get("g", 0) >= 20 and not 80 <= 100 * q["a"] / n <= 97: o.append("pagella a %s sedute: promesso 90 su 100, riuscito %.0f" % (h, 100 * q["a"] / n))
        return o
    prova("pagella", pg)
    def me():
        P = J("data/mercati.json"); C = P.get("chk") or {}; N = {r.get("id"): r.get("n") for r in P.get("l") or []}; o = ["mercati fermi"] if eta(P.get("updated"), now) > 80 else []
        o += ["mercati: %s non torna con il suo confronto (%s)" % (N.get(s, s), c.get("d")) for s, c in C.items() if not c.get("ok")]
        vecchi = [N.get(s, s) for s in N if (now.date() > date(2027, 1, 5) if not C.get(s) else (now.date() - date.fromisoformat(C[s]["d"])).days > 7)]
        if vecchi: o.append("mercati senza confronto da una settimana: " + ", ".join(vecchi[:5]))
        manca = [r["n"] for r in P.get("l") or [] if r.get("ch") is None]
        if manca: o.append("mercati senza variazione del giorno: " + ", ".join(manca))
        return o
    prova("mercati", me)
    # le tasse sugli acquisti le cambia la legge: nessun dato le aggiorna da solo, quindi due volte l'anno si riguardano. Un avviso a settimana, non ogni notte
    prova("tasse sugli acquisti", lambda: tasse(now))
    if nuvola:
        def b(): B = scan.cloud_get("backtest", "latest"); app["bt"] = B; return storico(B, now)
        prova("storico", b)
        def l(): T = (scan.cloud_get("extras", "lungo-_idx") or {}).get("t") or {}; return [] if T and min(eta(v, now) for v in T.values()) < 24 * 8 else ["gli anni passati dei grafici non si stanno salvando"]
        prova("anni passati", l)
        def sc():
            D = scan.cloud_get("extras", "scelti")
            if not D: return ["le scelte del Radar non si stanno salvando"] if now.date() > date(2026, 12, 31) else []
            T = D.get("tot") or {}; o = ["le scelte del Radar sono ferme"] if eta(D.get("updated"), now) > 80 else []
            if len(D.get("aperte") or []) > 3 or not 0 <= T.get("su", 0) <= T.get("n", 0) or not 0 <= T.get("bat", 0) <= T.get("n", 0): o.append("scelte del Radar: conti che non tornano")
            o += ["scelte del Radar: una scelta è oltre le 21 sedute" for p in D.get("aperte") or [] if p.get("g", 0) > 21 or (now.date() - date.fromisoformat(p["d"])).days > 45]
            Z = D.get("lon") or {}; o += ["titoli rischiosi: conti che non tornano"] if len(Z.get("l") or []) > 5 or any(not 0 <= z[1] <= z[0] for z in (Z.get("tot") or {}).values()) or len(Z.get("att") or []) > 40 else []
            o += [f"rischio: dicevo {z[2] / z[0]:.0f} su 100, è successo {z[1] / z[0] * 100:.0f}" for z in (Z.get("tot") or {}).values() if len(z) > 2 and z[0] >= 800 and abs(z[2] / z[0] - z[1] / z[0] * 100) > 20]
            W = D.get("sett") or {}; o += ["scelte della settimana: una è oltre le 5 sedute" for p in W.get("aperte") or [] if p.get("g", 0) > 5 or (now.date() - date.fromisoformat(p["d"])).days > 20]
            return o
        prova("scelte", sc)
        if nuovo: scan.cloud_put("extras", "coerenza", {**nuovo, "updated": now.isoformat(), "guai": len(guai)})
    json.dump(app, open("/tmp/coerenza.json", "w"))
    for g in guai: print("GUAIO", g)
    open("/tmp/coerenza.txt", "w").write("TradingRadar: numeri da controllare\n\n" + "\n".join("- " + g for g in guai[:12]) + "\n\nManda questo messaggio a Claude." if guai else "")
    print("%d controlli, %d problemi" % (prove, len(guai))); return 1 if guai else 0
if __name__ == "__main__": sys.exit(main())
