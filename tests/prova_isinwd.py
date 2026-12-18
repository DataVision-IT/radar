import sys, json, io
sys.path.insert(0, "scanner")
import isinwd
ok = True
def chk(c, m):
    global ok; print(("ok   " if c else "FALLITO ") + m); ok = ok and c
def b(t, v): return {"t": {"value": t}, "isin": {"value": v}}
R = {"results": {"bindings": [b("AAPL", "US0378331005"), b("MSFT", "US5949181045"), b("DUP", "US0378331005"), b("DUP", "US5949181045"),
                              b("BAD", "US0378331006"), b("FOR", "IE00B4L5Y983"), b("ZZZ", "US0378331005")]}}
r = isinwd.parse(R, {"AAPL", "MSFT", "DUP", "BAD", "FOR"})
chk(r == {"AAPL": "US0378331005", "MSFT": "US5949181045"}, "solo risultati unici, validi e americani (ambigui, cifra errata, non-US, non richiesti scartati)")
chk(isinwd.parse({"x": 1}, {"A"}) == {} and isinwd.parse(None, {"A"}) == {}, "risposte malformate ignorate")
chk("FILTER NOT EXISTS" in isinwd.query(["AAPL"]) and '"AAPL"' in isinwd.query(["AAPL"]), "la query esclude le quotazioni terminate")
class Resp(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): pass
calls = []
def fake(req, timeout=0):
    calls.append(req.full_url); return Resp(json.dumps(R).encode())
out = isinwd.isin_us(["AAPL", "MSFT", "BRK-B", "evil\"}", "GOOGLEXX", "A"], aprire=fake, pausa=0)
chk(out.get("AAPL") and len(calls) == 1, "chiamata unica, ticker non validi (trattino, virgolette, troppo lunghi) non inviati")
def boom(req, timeout=0): raise OSError("rete")
chk(isinwd.isin_us(["AAPL"], aprire=boom, pausa=0) == {}, "errore di rete: nessuna eccezione")
big = [chr(65+i)+chr(65+j)+chr(65+k) for i in range(4) for j in range(5) for k in range(10)]
calls.clear(); isinwd.isin_us(big, aprire=fake, pausa=0)
chk(len(calls) == 3, "200 ticker in blocchi da 80 (3 chiamate)")
print("TUTTO OK" if ok else "ERRORI"); sys.exit(0 if ok else 1)
