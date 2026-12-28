#!/usr/bin/env python3
"""I registri di GitHub sono pubblici: chi legge i titoli seguiti non deve mai scriverne nome, sigla o ISIN. E la tessera in euro non si chiede per i titoli di Milano."""
import contextlib, io, os, re, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); sys.path.insert(0, os.path.join(ROOT, 'scanner')); bad = 0
import anni, analisti, btp, dentro, gem, notizie, scan
def chk(c, m):
    global bad; bad += not c; print(('ok   ' if c else 'FAIL ') + m)
def rotto(*a, **k): raise RuntimeError("errore su IT0003132476 ENI.MI")
O = io.StringIO()
with contextlib.redirect_stdout(O), contextlib.redirect_stderr(O):
    gem.quote("IT0003132476", rotto); gem.milano("ENI.MI", "IT0003132476", False, rotto); btp.update({}, ["IT0005240350"], rotto, 0)
    anni.FERMO["fino"] = dentro.FERMO["fino"] = 0; anni.update({}, ["ENI.MI"], lettore=rotto); dentro.update({}, ["ENI.MI"], lettore=rotto)
    r = scan.gem_targets({"recent": ["ENI.MI", "NVDA"], "recentIsin": {"ENI.MI": "IT0003132476", "NVDA": "US67066G1040"}})
t = O.getvalue(); chk(t.count('\n') >= 5 and not re.search(r"ENI|NVDA|\b[A-Z]{2}[A-Z0-9]{9}\d\b", t), 'errori scritti senza dire il titolo %r' % t[:200])
chk(r == [("NVDA", "US67066G1040")], 'scheda in euro solo per i titoli esteri')
# nel giro rapido nessuna riga stampa sigle o ISIN
s = open(os.path.join(ROOT, 'scanner', 'scan.py'), encoding='utf-8').read(); i = s.index('def gem_targets'); q = s[i:]
L = [l.strip()[:110] for l in q.split('\n') if 'print(' in l and re.search(r"\{(t|i|isin|tickers|watch|journal|tk)[}\[!:]", l)]; chk(not L, 'giro rapido: nessun titolo nelle stampe %s' % L[:3])
for f in ('anni', 'analisti', 'dentro', 'lungo', 'gem', 'notizie', 'btp', 'notifiche'):
    s = open(os.path.join(ROOT, 'scanner', f + '.py'), encoding='utf-8').read().split('__main__')[0]; L = [l.strip()[:110] for l in s.split('\n') if 'print(' in l and re.search(r"\{(t|i|isin|e|ticker)[}!:]", l)]; chk(not L, f'{f}: nessun titolo nelle stampe {L[:2]}')
# l'archivio accetta solo le raccolte scritte in setup.sql: una nuova verrebbe rifiutata in silenzio (è successo il 28/12/2026)
amm = set(re.findall(r"'(\w+)'", re.search(r"col in \(([^)]*)\)", open(os.path.join(ROOT, 'supabase', 'setup.sql'), encoding='utf-8').read()).group(1))); usate = set()
for f in [x for x in os.listdir(os.path.join(ROOT, 'scanner')) if x.endswith('.py')]: usate |= set(re.findall(r"cloud_(?:put|get|del)\(\s*[\"'](\w+)", open(os.path.join(ROOT, 'scanner', f), encoding='utf-8').read()))
app = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read(); usate |= set(re.findall(r"col=eq\.(\w+)", app)) | set(re.findall(r"\bcol:'(\w+)'", app))
chk(len(amm) == 7 and len(usate) >= 5 and usate <= amm, f'solo raccolte ammesse {sorted(usate - amm)}')
O = io.StringIO(); os.environ.update(SUPABASE_URL='http://127.0.0.1:9', SUPABASE_KEY='x', SUPABASE_ANON_KEY='x', ROOM_CODE='x' * 24); vero = scan.cloud_ready; scan.cloud_ready = lambda: True
with contextlib.redirect_stderr(O): scan.cloud_put('extras', 'lungo-ENI.MI', {}); scan.cloud_get('extras', 'lungo-NVDA')
scan.cloud_ready = vero; t = O.getvalue(); chk('extras/lungo non scritto' in t and 'extras/lungo non letto' in t and not re.search('ENI|NVDA', t), 'salvataggio fallito: nessuna sigla nei registri %r' % t[:90])
print('TUTTO OK' if not bad else f'{bad} ERRORI'); sys.exit(bool(bad))
