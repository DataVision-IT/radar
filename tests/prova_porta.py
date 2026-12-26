#!/usr/bin/env python3
"""La copia personale non mostra segnali a chi non ha il collegamento; bilanci e date dei conti letti per primi, e se mancano l'app lo dice."""
import functools, http.server, os, sys, threading
from datetime import date, datetime, timedelta, timezone
from playwright.sync_api import sync_playwright
QUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(QUI, 'scanner'))
import aziende as A, scan as S
bad = 0
def chk(ok, t):
    global bad; bad += not ok; print(('ok   ' if ok else 'FAIL ') + t)
# --- lettura a inizio analisi
g = date(2026, 12, 26); I = {'revenueGrowth': .1, 'grossMargins': .5, 'totalCash': 5, 'totalDebt': 1, 'longName': 'Prova SpA'}
r = A.pulisci(I, {'Earnings Date': [date(2027, 1, 20)], 'Ex-Dividend Date': date(2026, 5, 1)}, g); chk(r == {'fund': {'rev': 10.0, 'gm': 50.0, 'cash': True, 'src': 'yahoo'}, 'n': 'Prova SpA', 'cal': True, 'er': '2027-01-20'}, 'bilanci, nome e conti; dividendo passato ignorato %s' % r)
r = A.pulisci({'grossMargins': float('nan'), 'revenueGrowth': .1}, {}, g); chk(r == {}, 'dati mancanti: niente inventato, calendario non letto')
now = datetime(2026, 12, 26, 15, tzinfo=timezone.utc); P = {'A': {'s': 'Tech'}, 'E': {'s': 'ETF'}, 'B': {'s': 'Tech', 'cal': (now - timedelta(hours=2)).isoformat()}, 'C': {'s': 'Tech', 'cal': (now - timedelta(hours=30)).isoformat()}}; V = []
o = A.prepara(P, ['A', 'MIO'], now, lambda t: V.append(t) or {'cal': True}); chk(V == ['A', 'C', 'MIO'] and o['MIO']['priv'] and not o['A']['priv'], 'prima i pubblici non letti da 20 ore, poi i tuoi, segnati a parte')
V = []
def ko(t): V.append(t); raise RuntimeError
o = A.prepara({str(i): {'s': 'x'} for i in range(50)}, [], now, ko); chk(o == {} and len(V) == 6, 'fonte chiusa: si ferma dopo 6 rifiuti')
import pandas as pd
D = [pd.Timestamp(x) for x in ('2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30')]
T = pd.DataFrame({d: {'Total Revenue': v, 'Gross Profit': v * .4} for d, v in zip(D, (120, 110, 105, 100, 100))}); B = pd.DataFrame({D[0]: {'Total Debt': 50, 'Cash Cash Equivalents And Short Term Investments': 80}})
chk(A.da_prospetti(T, None, B) == {'rev': 20.0, 'gm': 40.0, 'cash': True, 'src': 'yahoo'}, 'ripiego dai prospetti: trimestre su stesso trimestre')
Y = pd.DataFrame({pd.Timestamp('2025-12-31'): {'Total Revenue': 90, 'Gross Profit': 45}, pd.Timestamp('2024-12-31'): {'Total Revenue': 100, 'Gross Profit': 40}}); chk(A.da_prospetti(None, Y, None) == {'rev': -10.0, 'gm': 50.0, 'cash': False, 'src': 'yahoo'} and A.da_prospetti(None, None, None) is None, 'senza trimestri: anno su anno; senza niente: niente')
# --- punteggio
M = dict(price=100, sma50=99, sma200=80, rsi=45, high20=105, volRatio=1, atr=2); s0, s1, e = S.score({'s': 'Tech'}, M), S.score({'s': 'Tech', 'fund': {'rev': 30, 'gm': 70, 'cash': True}}, M), S.score({'s': 'ETF'}, M)
chk(s0['total'] == 80 and s0['signal'] == 'WATCH' and s1['total'] == 100 and s1['signal'] == 'ENTRA' and e['total'] == 100, 'senza bilanci al massimo 80, mai segnale %s' % [s0, s1['total'], e['total']])
x = {'t': 'Q', 's': 'Tech', 'm': M, 'x': {}}; f = {'rev': 30, 'gm': 70, 'cash': True}
chk('SETUP' not in S.digest([{**x, 'fund': f}], [{**x, 'fund': None}], [], None, None) and 'SETUP' in S.digest([{**x, 'fund': f}], [{**x, 'fund': f, 'm': {**M, 'rsi': 60}}], [], None, None), 'bilanci appena arrivati: non è una novità; il ritorno sulla media sì')
# --- app
H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=QUI); H.func.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8981), H); threading.Thread(target=srv.serve_forever, daemon=True).start(); U = 'http://127.0.0.1:8981/index.html?nointro'
with sync_playwright() as p:
    b = p.chromium.launch(); er, rq = [], []
    cx = b.new_context(viewport={'width': 360, 'height': 780}, device_scale_factor=2, service_workers='block'); cx.add_init_script("window.PROVA_HOST='x.github.io'"); pg = cx.new_page(); pg.on('pageerror', lambda e: er.append(str(e))); pg.on('request', lambda r: rq.append(r.url)); pg.goto(U); pg.wait_for_timeout(1500)
    chk(pg.is_visible('#porta') and not [u for u in rq if '/data/' in u] and pg.evaluate("state.items.length") == 0, 'telefono sconosciuto: porta chiusa, nessun dato scaricato')
    if len(sys.argv) > 1: pg.screenshot(path=sys.argv[1])
    chk(pg.get_attribute('#porta a', 'href') == 'prova/', 'manda alla versione di prova'); pg.click('#portaMia'); chk(pg.is_visible('#cfgUrl') and not pg.is_visible('#porta'), 'il proprietario può ricollegarla')
    pg.evaluate("localStorage.setItem('ar_cloud',JSON.stringify({url:'https://abcdefgh.supabase.co',key:'k'.repeat(30),room:'r'.repeat(30)}))"); pg.reload(); pg.wait_for_timeout(1500); chk(not pg.is_visible('#porta') and pg.evaluate("state.items.length") > 5, 'telefono collegato: si apre come sempre')
    c2 = b.new_context(viewport={'width': 360, 'height': 780}); pg = c2.new_page(); pg.on('pageerror', lambda e: er.append(str(e))); pg.goto(U); pg.wait_for_timeout(1500); ev = pg.evaluate
    t = ev("(()=>{state.data={source:'yahoo',updated:new Date().toISOString(),items:[],salute:{tot:5000,miss:0,an:480,bm:460,cm:470}};const x=state.items.find(i=>i.s!=='ETF');x.x={};x.cal='';window.__x=x;return[dataHealth().join('|'),moveRisk(x).R.map(a=>a[1]).join('|'),moveRisk(x).lv]})()"); chk('Bilanci mancanti per 460' in t[0] and 'Date dei conti non lette per 470' in t[0] and 'non letta' in t[1], 'se la fonte si chiude l\'app lo dice, non tace')
    chk('non letta' not in ev("(()=>{__x.cal='2026-12-26T10:00:00+00:00';return moveRisk(__x).R.map(a=>a[1]).join('|')})()"), 'calendario letto e niente in vista: nessun avviso')
    chk(not er, 'nessun errore %s' % er[:2]); b.close()
print('TUTTO OK' if not bad else f'{bad} FAIL'); sys.exit(bool(bad))
