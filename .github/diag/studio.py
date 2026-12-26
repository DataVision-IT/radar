import json,urllib.request,time,collections,io,contextlib,logging,re
import yfinance as yf;logging.getLogger('yfinance').setLevel(logging.CRITICAL)
from yfinance.data import YfData
P=print;G=lambda u:json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=40))
M=G('https://datavision-it.github.io/radar/data/market.json');I={x['t']:x for x in M['items']}
L='ASND OSW HEI.DE HEIA.AS ENG.MC DGE.L EWTX INDP RDY RJET SG SKYH TBBB 4503.T 2319.HK SAP.TO DRX.L DMP.AX HLT MAR TRV ATR CHH H PK ADS.DE CWT DRH RI.PA LOG.MC OVS.MI SEB-A.ST SWED-A.ST TSCO.L UU.L BOC DEO KINS KOF RPRX 8058.T 8309.T PCO.WA LUKN.SW'.split()
def q(f):
    b=io.StringIO()
    with contextlib.redirect_stderr(b),contextlib.redirect_stdout(b):
        try:return f()
        except Exception as e:return type(e).__name__
t0=time.time();full=0;cal=0;miss=[]
for t in L:
    k=yf.Ticker(t);i=q(lambda:k.info);i=i if isinstance(i,dict) else {}
    a,b=i.get('revenueGrowth'),i.get('grossMargins');full+=a is not None and b is not None
    if a is None or b is None:miss.append((t,a,b,i.get('sector')))
    c=q(lambda:k.calendar);cal+=isinstance(c,dict) and bool(c)
P('@@ a freddo: info completa',full,'calendario',cal,'su',len(L),'secondi',round(time.time()-t0),'mancano',miss)
def sti(t):
    k=yf.Ticker(t);s=q(lambda:k.quarterly_income_stmt);b=q(lambda:k.quarterly_balance_sheet);a=q(lambda:k.income_stmt)
    if not hasattr(s,'index'):return None
    g=lambda d,r:[(str(x)[:10],v) for x,v in d.loc[r].dropna().items()] if hasattr(d,'index') and r in d.index else []
    return dict(rq=g(s,'Total Revenue')[:5],gq=g(s,'Gross Profit')[:4],ra=g(a,'Total Revenue')[:2],ga=g(a,'Gross Profit')[:1],debt=g(b,'Total Debt')[:1],cash=g(b,'Cash Cash Equivalents And Short Term Investments')[:1])
d=YfData();P('@@ strat',d._cookie_strategy)
class C:pass
orig=YfData._get_cookie_and_crumb
def rotto(self,*a,**k):
    r=orig(self,*a,**k);return ('XXXXXXXXXXX',)+tuple(r[1:]) if isinstance(r,tuple) else r
YfData._get_cookie_and_crumb=rotto
x=q(lambda:yf.Ticker('KO').info);P('@@ con chiave rotta: info KO',(len(x) if isinstance(x,dict) else x))
t0=time.time();ok=0
for t in ('KO','ENI.MI','HEIA.AS','HLT','TRV','4503.T','DGE.L','SEB-A.ST'):
    r=sti(t);ok+=bool(r and r['rq'] or r and r['ra']);P('@@ bilanci',t,json.dumps({k:[(a,f'{v:.3g}') for a,v in z] for k,z in r.items()}) if r else None)
P('@@ bilanci con chiave rotta',ok,'su 8, secondi',round(time.time()-t0))
YfData._get_cookie_and_crumb=orig
# ETF che non tornano
for t in ('CSSX5E.MI','SMART.MI','CSEMU.MI','C50.MI'):
    h=yf.Ticker(t).history(period='1mo',auto_adjust=False);P('@@ etf',t,[(str(a)[:10],round(o,2),round(hh,2),round(l,2),round(c,2),int(v)) for a,o,hh,l,c,v in zip(h.index,h.Open,h.High,h.Low,h.Close,h.Volume)][-7:])
for t in ('ASND','ADS.DE','MSCI','SNOW','GMAB','KSPI','OR.PA','NOVN.SW'):P('@@ nome',t,I[t]['n'])
P('@@ nomi mancanti',[(x['t'],x['n'],x['s']) for x in I.values() if not x['n'] or x['n']==x['t']])
n=0
for x in I.values():
    if x.get('c'):
        B=[(i-len(x['c']),x['l'][i],x['c'][i],x['h'][i],x['v'][i]) for i in range(len(x['c'])) if x['c'][i]>x['h'][i]*1.001 or x['c'][i]<x['l'][i]*.999]
        if B and n<8:n+=1;P('@@ fuori',x['t'],len(B),B[-3:])
