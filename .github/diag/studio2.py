"""Studio: RSI e SuperTrend, su 20 anni di chiusure giornaliere e su un mese di cambi al minuto."""
import sys, time, warnings, numpy as np, pandas as pd
warnings.filterwarnings('ignore')
def wilder(x, n):
    return x.ewm(alpha=1/n, adjust=False, min_periods=n).mean()
def rsi(c, n=14):
    d = c.diff(); u = wilder(d.clip(lower=0), n); g = wilder((-d).clip(lower=0), n); return 100 - 100/(1 + u/g.replace(0, np.nan))
def supertrend(h, l, c, n=10, k=3.0):
    pc = c.shift(); tr = pd.DataFrame(np.maximum.reduce([(h-l).values, (h-pc).abs().values, (l-pc).abs().values]), c.index, c.columns); a = wilder(tr, n).values; m = ((h+l)/2).values; C = c.values
    U, L = m+k*a, m-k*a; T, N = C.shape; fu, fl = np.full(N, np.nan), np.full(N, np.nan); d = np.ones(N); D = np.full((T, N), np.nan)
    for t in range(1, T):
        p = C[t-1]; ok = ~np.isnan(U[t])
        nu = np.where(np.isnan(fu) | (U[t] < fu) | (p > fu), U[t], fu); nl = np.where(np.isnan(fl) | (L[t] > fl) | (p < fl), L[t], fl)
        d = np.where((d > 0) & (C[t] < nl), -1, np.where((d < 0) & (C[t] > nu), 1, d)); fu, fl = np.where(ok, nu, fu), np.where(ok, nl, fl); D[t] = np.where(ok, d, np.nan)
    return pd.DataFrame(D, c.index, c.columns)
def tstat(s, h):   # medie per giorno, una ogni h sedute: niente finestre sovrapposte
    v = s.dropna().values[::h]; return v.mean()/(v.std(ddof=1)/len(v)**.5) if len(v) > 5 else np.nan
def giornaliero(O, H, L, C, nome):
    R = rsi(C); ST = supertrend(H, L, C); S200 = C.rolling(200).mean(); print(f'\n=== {nome}: {C.shape[1]} titoli, {C.index[0].date()} - {C.index[-1].date()}')
    ent = C.shift(-1)
    F = {h: (C.shift(-1-h)/ent - 1)*100 for h in (5, 10, 20)}; X = {h: F[h].sub(F[h].mean(axis=1), axis=0) for h in F}
    meta = C.index[len(C)//2]; P1, P2 = C.index < meta, C.index >= meta
    def riga(lab, M):
        o = [f'{lab:<34} n={int(M.values.sum()):>7}']
        for h in (5, 20):
            f, x = F[h].where(M), X[h].where(M); g = x.mean(axis=1); v = f.values[~np.isnan(f.values)]
            if len(v) < 30: o.append('pochi'); continue
            z = lambda P: np.nanmean(x[P].values) if np.isfinite(x[P].values).any() else np.nan
            o.append(f'| {h}g: sale {100*(v>0).mean():.1f}% medio {v.mean():+.2f} contro mercato {np.nanmean(x.values):+.2f} (t {tstat(g,h):+.1f}; 1a meta {z(P1):+.2f}, 2a {z(P2):+.2f})')
        print(' '.join(o))
    W = R.notna() & S200.notna() & F[20].notna(); riga('TUTTI', W)
    for a in range(0, 100, 10): riga(f'RSI {a}-{a+10}', W & (R >= a) & (R < a+10))
    up = C > S200
    for t, M in (('sopra media200', up), ('sotto media200', ~up)):
        riga(f'RSI<30 {t}', W & M & (R < 30)); riga(f'RSI>70 {t}', W & M & (R > 70))
    dn, uf = (ST == -1) & (ST.shift() == 1), (ST == 1) & (ST.shift() == -1)
    riga('SuperTrend gira in RIBASSO', W & dn); riga('SuperTrend gira in RIALZO', W & uf)
    alto, basso = R.rolling(10).max() > 70, R.rolling(10).min() < 30
    riga('TRADER ribasso: RSI>70 + ST giu', W & dn & alto); riga('TRADER rialzo: RSI<30 + ST su', W & uf & basso)
    riga('RSI riscende sotto 70', W & (R < 70) & (R.shift() >= 70)); riga('RSI risale sopra 30', W & (R > 30) & (R.shift() <= 30))
    # quanto si scende nelle 20 sedute dopo, con il prezzo sopra o sotto la linea
    mnL = L.shift(-2)[::-1].rolling(20, min_periods=20).min()[::-1]; DD = (mnL/ent - 1)*100; sm50 = C.rolling(50).mean(); pc = C.shift(); tr = pd.DataFrame(np.maximum.reduce([(H-L).values, (H-pc).abs().values, (L-pc).abs().values]), C.index, C.columns); at = wilder(tr, 14)
    reg = (C.mean(axis=1)*0+1); 
    def calo(lab, M):
        v = DD.where(M).values; v = v[~np.isnan(v)]; f = F[20].where(M).values; f = f[~np.isnan(f)]; m1 = DD.where(M)[P1].stack().mean(); m2 = DD.where(M)[P2].stack().mean()
        print(f'CALO {lab:<44} n={len(v):>8} peggior calo medio {v.mean():.2f}% (1a {m1:.2f}, 2a {m2:.2f}) | calo oltre 10%: {100*(v<-10).mean():.1f}% | dopo 20g sale {100*(f>0).mean():.1f}% medio {f.mean():+.2f}')
    calo('tutti', W); calo('SOPRA la linea', W & (ST == 1)); calo('SOTTO la linea', W & (ST == -1)); calo('sopra media200', W & up); calo('sotto media200', W & ~up); calo('sopra linea e sopra media200', W & (ST == 1) & up); calo('sotto linea e sotto media200', W & (ST == -1) & ~up)
    calo('appena rotta in giu', W & dn); calo('appena rotta in su', W & uf)
    tir = W & (C - sm50 > 4*at) & (R >= 68); calo('TIRATO: >4 ATR sopra SMA50 e RSI>=68', tir); riga('TIRATO', tir); calo('RSI>70', W & (R > 70)); calo('RSI<30', W & (R < 30))
    v = (ST == 1); run = v.ne(v.shift()).cumsum(); lun = [g for c in ST.columns[:200] for g in ST[c].dropna().groupby((ST[c].dropna() != ST[c].dropna().shift()).cumsum()).size().values]; print('durata mediana di una linea', np.median(lun), 'media', np.mean(lun))
def minuto(H, L, C, nome):
    R = rsi(C); ST = supertrend(H, L, C); print(f'\n=== MINUTO {nome}: {len(C)} candele x {C.shape[1]}'); dn, uf = (ST == -1) & (ST.shift() == 1), (ST == 1) & (ST.shift() == -1); alto, basso = R.rolling(10).max() > 70, R.rolling(10).min() < 30
    ts = pd.Series(C.index, C.index)
    for lab, M, v in (('RSI>70: scende', R > 70, -1), ('RSI<30: sale', R < 30, 1), ('SuperTrend in ribasso: scende', dn, -1), ('SuperTrend in rialzo: sale', uf, 1), ('Trader ribasso', dn & alto, -1), ('Trader rialzo', uf & basso, 1)):
        o = []
        for h in (1, 3, 5, 15):
            cont = ((ts.shift(-h) - ts).dt.total_seconds() == 60*h).values[:, None]; f = (C.shift(-h) - C).where(M & cont) * v; z = f.values[~np.isnan(f.values)]; o.append(f'{h}m {100*(z>0).sum()/max(1,(z!=0).sum()):.1f}% (n={len(z)})')
        print(f'{lab:<32}', ' '.join(o))
if __name__ == '__main__':
    if len(sys.argv) > 1:   # prova con prezzi a caso: tutto deve venire vicino a zero e al 50%
        g = np.random.default_rng(1); T, N = 3000, 150; mk = g.normal(.0003, .008, (T, 1)); c = 50*np.exp(np.cumsum(mk + g.normal(0, .015, (T, N)), 0)); i = pd.bdate_range('2012-01-02', periods=T); w = abs(g.normal(0, .006, (T, N)))
        A = lambda x: pd.DataFrame(x, i); giornaliero(A(c), A(c*(1+w)), A(c*(1-w)), A(c), 'A CASO'); j = pd.date_range('2026-12-01', periods=20000, freq='min'); c = np.exp(np.cumsum(g.normal(0, 1e-4, (20000, 4)), 0)); w = abs(g.normal(0, 5e-5, c.shape)); B = lambda x: pd.DataFrame(x, j); minuto(B(c*(1+w)), B(c*(1-w)), B(c), 'A CASO'); sys.exit()
    import yfinance as yf
    def scarica(T, **k):
        parti = []
        for i in range(0, len(T), 50):
            for prova in range(3):
                try:
                    d = yf.download(T[i:i+50], auto_adjust=True, progress=False, threads=True, group_by='column', **k)
                    if len(d): parti.append(d); break
                except Exception as e: print('riprovo', type(e).__name__)
                time.sleep(20)
            time.sleep(1.5)
        d = pd.concat(parti, axis=1); d = d.loc[:, ~d.columns.duplicated()]; return [d[x].dropna(how='all', axis=1) for x in ('Open', 'High', 'Low', 'Close')]
    sp = pd.read_csv('https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv').iloc[:, 0].str.replace('.', '-').tolist()
    mi = "RACE PRY MONC REC DIA AMP LDO BAMI UCG ISP G ENEL ENI TEN BC STLAM NEXI IVG TRN SRG PST CPR IP BMED FBK A2A AZM BGN BPE HER INW IG MB SPM TIT UNI PIRC STMMI ERG BRE".split()
    for nome, T, st in (('S&P 500', sp, '2006-01-01'), ('MILANO', [x + '.MI' for x in mi], '2006-01-01'), ('ETF', 'SPY QQQ IWM EFA EEM VGK EWI EWG EWJ XLK XLF XLE XLV XLI XLP XLU XLY TLT IEF LQD GLD SLV VNQ DBC'.split(), '2006-01-01')):
        O, H, L, C = scarica(T, start=st); cols = [c for c in C.columns if C[c].notna().sum() > 600]; C = C[cols].where(C[cols] > 0); C = C[C.notna().sum(axis=1) > len(cols)*.3]
        g = C.pct_change(); C = C.where(~((g.abs() > .6) & (g.shift(-1).abs() > .35))).ffill(limit=2); H, L, O = (x[cols].reindex(C.index) for x in (H, L, O)); giornaliero(O, np.maximum(H, C), np.minimum(L, C), C, nome)
