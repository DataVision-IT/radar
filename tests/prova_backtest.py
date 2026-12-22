"""Test sullo storico: non si ferma sui titoli senza scambi, riconosce una regola buona e una inutile, non guarda il futuro."""
import sys, os, random, math, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scanner'))
import scan, backtest as B, pandas as pd
ok = True
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and bool(c)
D = [d.strftime('%Y-%m-%d') for d in pd.bdate_range('2023-01-02', periods=560)]; rnd = random.Random(5)
def mk(mu, sg=.015, v=10**7):
    c = [100.0]
    for _ in D[1:]: c.append(c[-1] * math.exp(rnd.gauss(mu, sg)))
    return {'c': c, 'h': [x * 1.01 for x in c], 'l': [x * .99 for x in c], 'v': [v] * len(c), 'd': D}
def world(k): return {'SPY': mk(.0004), **{'T%03d' % i: mk(k * (i - 75) / 75) for i in range(150)}}
z = mk(0); z['v'][300:360] = [0] * 60
chk(math.isfinite(scan.metrics({k: z[k][:340] for k in 'chlv'})['volRatio']), 'titolo senza scambi: nessuna divisione per zero')
t0 = time.time(); W = world(.0015); W['Z'] = z; S = B.states_summary(B.states(W)); r = S['rules']
chk(r['sopra200']['20']['avg'] > .5 and r['evita']['20']['avg'] < -.5 and r['mom10']['20']['beat'] > 60, 'trend che continuano: li riconosce (sopra %+.2f, evita %+.2f)' % (r['sopra200']['20']['avg'], r['evita']['20']['avg']))
S0 = B.states_summary(B.states(world(0))); r0 = S0['rules']
chk(abs(r0['sopra200']['20']['avg']) < .5 and 46 < r0['sopra200']['20']['beat'] < 54, 'prezzi a caso: circa 50%%, nessun merito inventato (%s%%)' % r0['sopra200']['20']['beat'])
A = B.states(W); X = {t: {k: list(v) for k, v in s.items()} for t, s in W.items()}
for t in X:
    for k in 'chl': X[t][k][450:] = [x * 3 for x in X[t][k][450:]]
a = {(w[0], w[2]): {g: v[0] for g, v in w[5].items()} for w in A if D.index(w[0]) < 380}; b = {(w[0], w[2]): {g: v[0] for g, v in w[5].items()} for w in B.states(X) if D.index(w[0]) < 380}
chk(a and a == b, 'cambiando il futuro gli stati del passato non cambiano: non bara')
chk(S['half'] in D and r['evita']['20']['h1'] and r['evita']['20']['h2'], 'prima e seconda metà separate')
print('tempo %.0f s' % (time.time() - t0)); print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
