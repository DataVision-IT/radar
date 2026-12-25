import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scanner'))
import scan
ok = True
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and c
tab = lambda head, rows: '<table><tr>' + ''.join('<th>%s</th>' % h for h in head) + '</tr>' + ''.join('<tr>' + ''.join('<td>%s</td>' % c for c in r) + '</tr>' for r in rows) + '</table>'
norm = {n: f for n, u, f in scan.EU_INDEX_NORM}
scan.http_text = lambda u, *a, **k: tab(['Company', 'Ticker', 'ISIN'], [('A', t, 'x') for t in ['III', 'BT.A', 'BP'] + ['T%d' % i for i in range(20)]])
r = scan.wiki_table('x', min_rows=15, norm=norm['FTSE 100'])
chk([x[0] for x in r[:3]] == ['III.L', 'BT-A.L', 'BP.L'], 'FTSE 100: simboli Yahoo con .L e trattino (BT-A.L)')
scan.http_text = lambda u, *a, **k: tab(['Company', 'Ticker symbol'], [('C', 'Euronext Brussels: ' + t) for t in ['ABI', 'ACKB'] + ['X%d' % i for i in range(20)]])
r = scan.wiki_table('x', min_rows=15, norm=norm['BEL 20'])
chk([x[0] for x in r[:2]] == ['ABI.BR', 'ACKB.BR'], 'BEL 20: tolto il prefisso della borsa, aggiunto .BR')
scan.http_text = lambda u, *a, **k: tab(['Ticker', 'Company'], [(t, 'C') for t in ['ABB.ST', 'ADDT-B.ST'] + ['X%d.ST' % i for i in range(20)]])
chk([x[0] for x in scan.wiki_table('x', min_rows=15, suffix='.ST')[:2]] == ['ABB.ST', 'ADDT-B.ST'], 'Stoccolma: simboli gia completi restano com\'erano')
scan.http_text = lambda u, *a, **k: tab(['Company', 'Ticker', 'ISIN'], [('C', t, 'x') for t in ['ACE', 'ARN'] + ['Y%d' % i for i in range(20)]])
chk([x[0] for x in scan.wiki_table('x', min_rows=15, suffix='.MI')[:2]] == ['ACE.MI', 'ARN.MI'], 'FTSE Italia Mid Cap: aggiunto .MI')
names = [n for n, u, s in scan.EU_INDEX]
chk(all(n in names for n in ('FTSE Italia Mid Cap', 'OMX Stockholm 30', 'OMX Helsinki 25')), 'indici nuovi presenti nell\'elenco')
chk(scan.session_rule('ABB.ST') and scan.session_rule('ELISA.HE') and scan.session_rule('ABI.BR') and scan.session_rule('BP.L'), 'orari di borsa noti anche per le nuove piazze')
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
