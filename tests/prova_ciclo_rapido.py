"""Il ciclo rapido ripete il controllo, si ferma dopo la chiusura USA, nel fine settimana e allo scadere del tempo, e un giro fallito non lo ferma."""
import sys, os, datetime as dt
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scanner'))
import scan
ok = True
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and c
U = lambda d, h, mi=0: dt.datetime(2026, 12, d, h, mi, tzinfo=dt.timezone.utc)
def run(start, fail_on=(), max_min=55, every=120):
    t = {'now': start, 'clk': 0.0, 'calls': 0, 'sleeps': []}
    def qm():
        t['calls'] += 1
        if t['calls'] in fail_on: raise RuntimeError('rete')
    def sl(s): t['sleeps'].append(s); t['now'] += dt.timedelta(seconds=s); t['clk'] += s
    scan.quick_main, orig = qm, scan.quick_main
    try: scan.quick_loop(max_min=max_min, every=every, now_fn=lambda: t['now'], sleep_fn=sl, clock=lambda: t['clk'])
    finally: scan.quick_main = orig
    return t
t = run(U(21, 14, 30))
chk(t['calls'] == 28, 'lunedi 14:30 UTC, 55 minuti ogni 2: 28 giri (%d)' % t['calls'])
chk(all(s == 120 for s in t['sleeps']), 'pausa di 2 minuti tra i giri')
t = run(U(21, 20, 50))
chk(t['calls'] >= 8 and t['now'].hour * 60 + t['now'].minute >= 21 * 60 + 5 and t['calls'] < 11, 'si ferma dopo le 21:05 UTC (%d giri, fine %s)' % (t['calls'], t['now'].strftime('%H:%M')))
t = run(U(19, 15))
chk(t['calls'] == 1 and not t['sleeps'], 'sabato: un solo giro, nessuna attesa')
t = run(U(21, 3))
chk(t['calls'] == 1, 'di notte: un solo giro')
t = run(U(21, 15), fail_on=(1, 2, 3))
chk(t['calls'] > 3, 'giri falliti: il ciclo continua (%d giri)' % t['calls'])
t = run(U(21, 15), max_min=1, every=120)
chk(t['calls'] == 1, 'tempo massimo troppo breve per un secondo giro: uno solo')
scan.cloud_get = lambda c, d: {"paper": [{"t": "aapl"}, {"t": "US03703U1079"}], "recent": ["NVDA", "AAPL", "ENI.MI", "<x>", 5, "US03703U1079"]} if (c, d) == ("settings", "plan") else None
pt = scan.paper_tickers()
chk(pt == ["AAPL", "NVDA", "ENI.MI"], 'ticker seguiti: portafoglio di prova + aperti di recente, senza doppioni, ISIN o testo ostile (%s)' % pt)
src = open(os.path.join(os.path.dirname(__file__), '..', '.github', 'workflows', 'quick.yml')).read()
chk('--quick-loop' in src and 'timeout-minutes: 58' in src and 'cancel-in-progress: false' in src, 'workflow: ciclo, tempo limite 58 minuti, un solo lavoro alla volta')
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
