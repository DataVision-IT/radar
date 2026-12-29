"""Il controllo notturno deve accorgersi degli errori veri già capitati: qui li rimettiamo apposta, uno per volta."""
import copy, os, sys
from datetime import date, datetime, timedelta, timezone
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scanner'))
import coerenza as K, scan
bad = 0
def chk(c, t):
    global bad; print('ok  ' if c else 'FAIL', t); bad += not c
now = datetime(2026, 12, 23, 3, 23, tzinfo=timezone.utc); fa = lambda h: (now - timedelta(hours=h)).isoformat()
m = dict(price=100, sma50=101, sma200=90, rsi=45, high20=110, high52=120, volRatio=1, atr=2)
def it(t, **k): return dict({'t': t, 's': 'Tech', 'm': dict(m), 'c': [99, 100], 'asof': '2026-12-22', 'cal': 1, 'fund': {'rev': 20, 'gm': 60, 'cash': True}}, **k)
M = {'updated': fa(5), 'items': [it('A%d' % i) for i in range(30)]}
o, n = K.mercato(M, now, {'entra': 25}); chk(o == [] and n['entra'] == 30, 'mercato a posto: nessun avviso %s' % o)
def con(f): X = copy.deepcopy(M); f(X); return ' | '.join(K.mercato(X, now, {'entra': 25})[0])
chk('fermi' in con(lambda X: X.update(updated=fa(30))), 'prezzi fermi')
chk('bilanci mancanti' in con(lambda X: [x.pop('fund') for x in X['items'][:10]]), 'bilanci non letti (26/12/2026)')
chk('data dei conti' in con(lambda X: [x.pop('cal') for x in X['items'][:15]]), 'calendario vuoto (26/12/2026)')
chk('non coincidono' in con(lambda X: X['items'][0].update(c=[99, 90])), 'prezzo diverso dal grafico')
chk('doppi' in con(lambda X: X['items'].append(it('A1'))), 'titolo doppio')
chk('da 6 a 30' in ' '.join(K.mercato(M, now, {'entra': 6})[0]), 'salto improvviso dei DA VALUTARE')
chk('indietro' in con(lambda X: [x.update(asof='2026-12-10') for x in X['items'][:6]]), 'titoli rimasti indietro')
R = [(3, 1), (-2, -4), (5, 3), (4, 2)]; L = [{'t': 'T%d' % i, 'd': '2026-12-15', 'res': {'5': [a, b, 0]}} for i, (a, b) in enumerate(R)]
G = {'updated': fa(5), 'total': 4, 'log': L, 'summary': {'5': {'n': 4, 'pos': 75, 'med': 4, 'exc': 2, 'avg': 2.5, 'exa': .5}, '20': None, '60': None}}
chk(K.segnali(G, now) == [], 'segnali a posto: nessun avviso %s' % K.segnali(G, now))
def seg(f): X = copy.deepcopy(G); f(X); return ' | '.join(K.segnali(X, now))
chk('exa vale' in seg(lambda X: X['summary']['5'].update(exa=2)), 'mediana al posto della media')
chk('indice cambia' in seg(lambda X: X['log'][0]['res']['5'].__setitem__(1, -3)), "indice misurato su date diverse (26/12/2026)")
chk('frazionamento' in seg(lambda X: X['log'][0]['res'].update({'5': [90, 88, 0]})), 'rendimento impossibile')
chk('contati' in seg(lambda X: X.update(total=9)), 'totale sbagliato')
chk('ripetuti' in seg(lambda X: X['log'].append({'t': 'T1', 'd': '2026-12-18'})), 'segnale ripetuto troppo presto')
t = lambda n, r, x: {'n': n, 'win': 39, 'avgR': r, 'excess': x, 'q': [-1, 0, 2]}
B = {'updated': fa(50), 'setups': {'all': {'tot': t(100, .1, -.78), 'reg': {'a': t(60, .2, 0), 'b': t(40, -.05, 0)}}, 'pullback': {'tot': t(30, .11, -.58), 'reg': {}}}}
chk(K.storico(B, now) == [], 'storico a posto: nessun avviso %s' % K.storico(B, now))
def sto(f): X = copy.deepcopy(B); f(X); return ' | '.join(K.storico(X, now))
chk('non confrontabili' in sto(lambda X: X['setups']['pullback']['tot'].update(excess=-2.65)), 'R e indice misurati in modo diverso (26/12/2026)')
chk('media totale' in sto(lambda X: X['setups']['all']['tot'].update(avgR=.3)), 'fasi che non danno il totale')
chk('fermo' in sto(lambda X: X.update(updated=fa(24 * 12))), 'storico fermo'); chk(K.storico(None, now) == ['storico dei segnali non letto'], 'storico assente')
# festa a Milano e non a New York: l'indice va misurato sulle stesse date del titolo
gg = [(date(2026, 3, 2) + timedelta(days=i)).isoformat() for i in range(30) if (date(2026, 3, 2) + timedelta(days=i)).weekday() < 5]
S = lambda D, c: {'d': D, 'c': c, 'h': c, 'l': c, 'o': c, 'v': [1] * len(D)}
mi = [d for d in gg if d not in (gg[2], gg[3])]; spy = S(gg, [100 + i for i in range(len(gg))]); tit = S(mi, [10.0] * len(mi))
doc = scan.signals_update({'log': [{'t': 'ENI.MI', 'd': gg[0], 'p': 10, 'sc': 80, 'ac': 'Azioni', 'r': .1, 'v': 2, 'res': {}}]}, {'SPY': {'ser': spy, 'm': {}, 's': 'ETF'}, 'ENI.MI': {'ser': tit, 'm': {}, 's': 'Europa'}}, now=datetime(2026, 4, 20, tzinfo=timezone.utc)) if gg[0] >= '2026-01-01' else None
e = doc['log'][0]['res']['5']; giusto = -((100 + gg.index(mi[5])) / 100 - 1) * 100
chk(abs(e[1] - giusto) < .01, 'confronto con l\'indice sulle stesse date: %s, atteso %.2f' % (e, giusto))
lun = datetime(2027, 7, 5, 3, 23, tzinfo=timezone.utc); chk(not K.tasse(now) and len(K.tasse(lun)) == 1 and not K.tasse(lun + timedelta(days=1)) and not K.tasse(lun, date(2027, 6, 1)), 'le tasse sugli acquisti si riguardano ogni sei mesi, con un avviso a settimana')
print('TUTTO OK' if not bad else 'ERRORI'); sys.exit(1 if bad else 0)
