"""Universo dei titoli: società estere quotate a New York, quotazioni recenti, nomi sempre presenti, scheda dei nuovi ETF."""
import sys, os
ROOT = os.path.join(os.path.dirname(__file__), '..'); sys.path.insert(0, os.path.join(ROOT, 'scanner')); ok = True
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and bool(c)
import pandas as pd, scan as S
H = 'Nasdaq Traded|Symbol|Security Name|Listing Exchange|Market Category|ETF|Round Lot Size|Test Issue|Financial Status|CQS Symbol|NASDAQ Symbol|NextShares\n'
R = lambda s, n, e='N', x='N': f'Y|{s}|{n}|N| |{e}|100|{x}||{s}|{s}|N\n'
u = {t: n for t, n, _ in S.parse_nasdaq_traded(H + R('SONY', 'Sony Group Corporation American Depositary Shares') + R('SKHY', 'SK hynix Inc. - American Depositary Shares') + R('VALE', 'VALE S.A.  American Depositary Shares Each Representing one common share')
     + R('ERIC', 'Ericsson - American Depositary Shares each representing 1 underlying Class B share') + R('SHEL', 'Shell PLC American Depositary Shares (each representing two (2) Ordinary Shares)') + R('BHP', 'BHP Group Limited American Depositary Shares (Each representing two Ordinary Shares)')
     + R('PSA$F', 'Public Storage Depositary Shares') + R('XYZP', 'Banca Depositary Shares, each representing 1/1000 of Preferred Stock') + R('ABCP', 'Alfa American Depositary Shares, Preferred') + R('QQQ', 'Invesco QQQ', 'Y') + R('ZWZZT', 'Test', 'N', 'Y')
     + R('AAPL', 'Apple Inc. - Common Stock') + R('ABCW', 'Beta Acquisition Corp - Warrant') + R('MUC', 'Blackrock MuniHoldings Fund, Inc.  Common Stock'))}
chk(set(u) == {'SONY', 'SKHY', 'VALE', 'BHP', 'AAPL'}, 'entrano le società estere, restano fuori doppioni, privilegiate, SPAC, fondi ed ETF: %s' % sorted(u))
chk(u['SONY'] == 'Sony Group Corporation' and u['SKHY'] == 'SK hynix Inc.' and u['VALE'] == 'VALE S.A.' and u['BHP'] == 'BHP Group Limited', 'nomi puliti %s' % u)
D = lambda n, v: pd.DataFrame({'Close': [100.] * n, 'Volume': [v] * n})
chk(S.storia_minima('SPCX', D(20, 1)) == 16 and S.storia_minima('QNT', D(60, 1e6)) == 40 and S.storia_minima('PICC', D(60, 1e4)) == 210 and S.storia_minima('BSP', D(30, 1e7)) == 210, 'quotazioni recenti: dentro se note o molto scambiate')
nuovi = 'SMH.MI DFNS.MI XAIX.MI NUCL.MI XDWH.MI MEUD.MI XDEW.MI IWMO.MI IWQU.MI AGGH.MI IBCI.MI'.split()
def isin(i):
    d = ''.join(str(int(c, 36)) for c in i); return sum(sum(divmod(int(c) * (2 if k % 2 else 1), 10)) for k, c in enumerate(reversed(d))) % 10 == 0
T = [t for t, _ in S.ETFS]; chk(len(T) == len(set(T)) and all(t in T and t in S.ETF_CLASS and isin(S.ETF_META[t]['isin']) and 0 < S.ETF_META[t]['ter'] < 1 for t in nuovi), 'nuovi ETF: classe, costo e ISIN con cifra di controllo giusta')
I = [m['isin'] for m in S.ETF_META.values() if m.get('isin')]; chk(len(I) == len(set(I)), 'nessun ISIN doppio')
S.MIB.clear(); S.MIB.add('TIT.MI')
def riga(t, tot, sett='Tech'):
    c = [100 - i * .1 for i in range(260)]; d = [x.date().isoformat() for x in pd.bdate_range(end='2026-12-23', periods=260)]
    return {'t': t, 'n': t, 's': sett, 'fund': None, 'x': {}, 'rs': 5, 'sc': {'total': tot}, 'm': {'price': 74., 'sma200': 85., 'atr': 1., 'rsi': 40., 'chg1d': 0.}, 'ser': {'c': c, 'h': [x + 1 for x in c], 'l': [x - 1 for x in c], 'v': [1e6] * 260, 'd': d}}
rows = {t: riga(t, 1) for t in ('TIT.MI', 'SPCX', 'QUALE')}; rows.update({'A%d' % i: {**riga('A%d' % i, 90 - i % 9), 'x': {'er': '2027-01-20'}} for i in range(600)})
o = {i['t']: i for i in S.pack(rows, set())}; chk('TIT.MI' in o and 'SPCX' in o and 'QUALE' not in o and 'spark' in o['SPCX'], 'nomi noti e FTSE MIB sempre in elenco, anche deboli')
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
