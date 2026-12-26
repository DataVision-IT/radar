"""Riconoscimento delle figure e statistiche dello scanner: casi fatti a mano e serie casuali."""
import sys,random,json,math,time
import os
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','scanner'))
import candele as C
# 1) figure fatte a mano
def mk(bars):
    o=[b[0] for b in bars];h=[b[1] for b in bars];l=[b[2] for b in bars];c=[b[3] for b in bars];return o,h,l,c
base=[(100,101,99,100)]*20
cases={
 'ham':[(100,101,99,100),(100,100.2,95,99.9)],               # ombra inferiore lunga, corpo piccolo
 'star':[(100,101,99,100),(100,105,99.95,100.1)],
 'doji':[(100,101,99,100),(100,101.5,98.5,100.1)],
 'beng':[(102,102.5,99.5,100),(99.8,103.5,99.5,103)],
 'seng':[(100,102.5,99.5,102),(102.2,102.5,98.5,99)],
}
for k,b in cases.items():
    pre=[(100-d*(20-i),101-d*(20-i),99-d*(20-i),100-d*(20-i)) for i in range(20)] if (d:={'ham':-.5,'star':.5}.get(k)) else base   # martello dopo un ribasso, stella dopo un rialzo
    o,h,l,c=mk(pre+b); got=C.pattern_at(o,h,l,c,len(o)-1)
    print(k,'->',got,'OK' if got==k else 'ERRORE')
    assert got==k
# nessuna figura su candela normale
o,h,l,c=mk(base+[(100,102,99,101.5),(101.5,103,101,102.5)]);assert C.pattern_at(o,h,l,c,len(o)-1) is None
# range zero
o,h,l,c=mk(base+[(100,100,100,100),(100,100,100,100)]);assert C.pattern_at(o,h,l,c,len(o)-1) is None
# 2) serie casuali realistiche
rnd=random.Random(7)
def series(n=260):
    p=100;o=[];h=[];l=[];c=[];v=[];d=[]
    import datetime
    for i in range(n):
        op=p*(1+rnd.gauss(0,.004));cl=op*(1+rnd.gauss(0.0003,.014))
        hi=max(op,cl)*(1+abs(rnd.gauss(0,.006)));lo=min(op,cl)*(1-abs(rnd.gauss(0,.006)))
        o.append(round(op,2));c.append(round(cl,2));h.append(round(hi,2));l.append(round(lo,2));v.append(int(rnd.uniform(.5,2)*1e6));p=cl
        d.append((datetime.date(2026,1,1)+datetime.timedelta(days=i)).isoformat())
    return {'o':o,'h':h,'l':l,'c':c,'v':v,'d':d}
S={f"T{k}":series() for k in range(400)}
t0=time.time();st=C.build_stats(S.values());print('stats in',round(time.time()-t0,2),'s');print(json.dumps(st)[:600])
rows={t:{'ser':s,'n':'Azienda '+t,'s':'Tech','m':{'chg1d':1.2},'sc':{'total':50+k%40}} for k,(t,s) in enumerate(S.items())}
hits=C.hits_today(rows,lambda r:r['n'].endswith('3'),70);print('hits',len(hits),hits[:2])
q=C.quiz_cases(S,'2026-12-18',40);print('quiz',len(q),'con figura',sum(1 for x in q if x['p']),'len finestra',len(q[0]['o']),len(q[0]['f']),'size KB',round(len(json.dumps(q,separators=(',',':')))/1024,1))
b=C.bars_of(S['T1'],60);assert len(b['o'])==60
# senza open: nessun errore
x={'c':[1]*100,'h':[1]*100,'l':[1]*100,'v':[1]*100,'d':['x']*100};assert C.scan_series(x)==[];C.build_stats([x])
# un caso del quiz: coerenza
k=q[0];assert len(k['o'])==len(k['h'])==len(k['l'])==len(k['c'])==40
# 3) scrittura: niente fondi monetari, niente candela non ancora chiusa
import scan, datetime as dt, tempfile, pathlib
U=lambda d,h:dt.datetime(2026,12,d,h,20,tzinfo=dt.timezone.utc)
def star(days):   # 30 candele piatte e in salita, l'ultima e' una stella cadente
    n=len(days);c=[100+i*.5 for i in range(n)];o=[x-.3 for x in c];h=[x+.3 for x in c];l=[x-.6 for x in c];h[-1]=c[-1]+4;o[-1]=c[-1]-.05;l[-1]=c[-1]-.1
    return {'o':o,'h':h,'l':l,'c':c,'v':[1e6]*n,'d':days}
days=lambda last,n=60:[(dt.date.fromisoformat(last)-dt.timedelta(days=n-1-i)).isoformat() for i in range(n)]
row=lambda t,s,last,atr=2:{'t':t,'n':t,'s':s,'sc':{'total':50},'m':{'price':129.5,'atr':atr,'chg1d':9},'ser':star(days(last))}
scan.ETF_CLASS['YCSH.MI']='Monetario'
R={r['t']:r for r in (row('YCSH.MI','ETF','2026-12-23'),row('CORTO.MI','ETF','2026-12-23',.05),row('SWDA.MI','ETF','2026-12-23'),row('NVDA','Tech','2026-12-24'),row('BTC-USD','Cripto','2026-12-26'))}
scan.CANDLES=pathlib.Path(tempfile.mkdtemp())/'c.json';scan.candles_write(R,U(26,10));D=json.loads(scan.CANDLES.read_text())
T={h['t']:h['d'] for h in D['hits']};print(T);assert 'YCSH.MI' not in T and 'CORTO.MI' not in T and 'YCSH.MI' not in D['bars'] and all(q['t'] not in ('YCSH.MI','CORTO.MI') for q in D['quiz'])
assert T.get('SWDA.MI')=='2026-12-23' and T.get('NVDA')=='2026-12-24'
assert 'BTC-USD' not in T and D['bars']['BTC-USD']['d'][-1]=='2026-12-25' if 'BTC-USD' in D['bars'] else True      # la stella era sulla candela ancora aperta
x=scan.riga_chiusa(R['BTC-USD'],U(26,10));assert x['ser']['d'][-1]=='2026-12-25' and len({len(v) for v in x['ser'].values()})==1 and abs(x['m']['chg1d']-(x['ser']['c'][-1]/x['ser']['c'][-2]-1)*100)<1e-9 and len(R['BTC-USD']['ser']['d'])==60
y=row('NVDA','Tech','2026-12-28');assert scan.riga_chiusa(y,U(28,16))['ser']['d'][-1]=='2026-12-27' and scan.riga_chiusa(y,U(28,22)) is y   # a borsa aperta la candela di oggi non conta
print('OK')
