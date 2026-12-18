"""Controllo incrociato: logica di confronto, risposte di Twelve Data (singolo e a gruppi), limiti, cache, nessuna chiave."""
import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scanner'))
import verifica as v
ok = True
def chk(c, m):
    global ok
    print(('ok   ' if c else 'FAIL ') + m); ok = ok and c

chk(v.us_ticker('AAPL') == 'AAPL' and v.us_ticker('BRK-B') == 'BRK.B', 'ticker americani riconosciuti')
chk(all(v.us_ticker(x) is None for x in ['ENI.MI', 'VWCE.MI', '^VIX', 'EURUSD=X', 'BTC-USD', '', None, 'TOOLONGX']), 'Milano, indici, cambi e cripto esclusi')
chk([v.esito(x) for x in (0.1, -0.5, 1.2, -1.9, 2.5, -9)] == ['ok', 'ok', 'lieve', 'lieve', 'diverso', 'diverso'], 'soglie di scarto')
chk(v.confronta(100, 100.2) == -0.2 and v.confronta(0, 5) is None and v.confronta('x', 5) is None, 'confronto e dati non validi')
ser = {'d': ['2026-12-15', '2026-12-16', '2026-12-17'], 'c': [10, 11, 12]}
chk(v.seduta_completa(ser, '2026-12-17') == 1 and v.seduta_completa(ser, '2026-12-18') == 2 and v.seduta_completa({'d': ['2026-12-17']}, '2026-12-18') is None, 'sceglie una seduta completa')

def blocco(close, d='2026-12-17'): return {"meta": {}, "values": [{"datetime": d, "close": str(close)}, {"datetime": "2026-12-16", "close": "1"}], "status": "ok"}
chk(v.interpreta(blocco(5), ['AAPL']) == {'AAPL': {'2026-12-17': 5.0, '2026-12-16': 1.0}}, 'risposta con un solo simbolo')
chk(v.interpreta({'AAPL': blocco(5), 'MSFT': {'status': 'error', 'code': 400}}, ['AAPL', 'MSFT'])['MSFT'] == {}, 'risposta a gruppi con un errore')
chk(v.interpreta({'code': 429, 'status': 'error', 'message': 'limite'}, ['AAPL', 'MSFT']) == {}, 'limite superato: nessun dato')
chk(v.interpreta('boh', ['A']) == {} and v.interpreta(None, ['A']) == {}, 'risposta strana')

class Fin:
    def __init__(s, d): s.d = json.dumps(d).encode()
    def read(s): return s.d
    def __enter__(s): return s
    def __exit__(s, *a): pass
chiamate = []
def finto(req, timeout=0):
    chiamate.append(req.full_url)
    sim = req.full_url.split('symbol=')[1].split('&')[0].replace('%2C', ',').split(',')
    return Fin({s: blocco({'AAPL': 100.1, 'MSFT': 400, 'NVDA': 150}.get(s, 1)) for s in sim})
def riga(c): return {'ser': {'d': ['2026-12-16', '2026-12-17', '2026-12-18'], 'c': [c, c, c]}}
rows = {'AAPL': riga(100), 'MSFT': riga(405), 'NVDA': riga(147), 'ENI.MI': riga(15)}
r = v.verifica(rows, ['AAPL', 'MSFT', 'NVDA', 'ENI.MI'], 'chiave', '2026-12-18', aprire=finto, pausa=0)
chk(set(r) == {'AAPL', 'MSFT', 'NVDA'} and r['AAPL']['e'] == 'ok' and r['MSFT']['e'] == 'lieve' and r['NVDA']['e'] == 'lieve', 'esiti per titolo: ' + str({k: x['e'] for k, x in r.items()}))
chk(r['MSFT']['d'] == '2026-12-17' and len(chiamate) == 1 and 'ENI' not in chiamate[0], 'una sola chiamata, senza titoli europei, data della seduta completa')
chiamate.clear()
r2 = v.verifica(rows, ['AAPL', 'MSFT'], 'chiave', '2026-12-18', prec=r, aprire=finto, pausa=0)
chk(not chiamate and r2['AAPL'] == r['AAPL'], 'già controllati per quella seduta: nessun credito speso')
chiamate.clear()
r3 = v.verifica(rows, ['AAPL'], '', '2026-12-18', aprire=finto, pausa=0)
chk(r3 == {} and not chiamate, 'senza chiave non fa nulla')
many = {f'T{chr(65+i)}': riga(10) for i in range(20)}; many.update({f'U{chr(65+i)}': riga(10) for i in range(20)})
chiamate.clear()
v.verifica(many, list(many), 'k', '2026-12-18', aprire=finto, pausa=0)
chk(len(chiamate) == 3, f'massimo 24 titoli a scansione in 3 gruppi da 8 (chiamate: {len(chiamate)})')
def rotto(req, timeout=0): raise OSError('rete')
chk(v.verifica(rows, ['AAPL'], 'k', '2026-12-18', aprire=rotto, pausa=0) == {}, 'errore di rete: non solleva')
chk('chiave' not in json.dumps(r), 'la chiave non finisce nei risultati')
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
