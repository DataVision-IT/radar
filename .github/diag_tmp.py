import sys,time,io,urllib.request,urllib.error
sys.path.insert(0,'scanner'); import yfinance as yf, scan
U=[t for t,n,s in scan.build_universe([]) if '.' not in t][:300]
def cnt(df,L,d='2026-12-22'):
    ok=0
    for t in L:
        try:
            s=df[t].dropna(subset=['Close']); ok+=any(x.strftime('%Y-%m-%d')==d for x in s.index)
        except KeyError: pass
    return ok
for name,kw in (('1d periodo 1mo',dict(period='1mo',interval='1d')),('1d inizio/fine',dict(start='2026-12-18',end='2026-12-23',interval='1d')),('1d inizio/fine domani',dict(start='2026-12-21',end='2026-12-24',interval='1d')),('1h 5d',dict(period='5d',interval='1h')),('90m 5d',dict(period='5d',interval='90m')),('1d repair',dict(period='1mo',interval='1d',repair=False,auto_adjust=False))):
    t0=time.time()
    try: df=yf.download(U,group_by='ticker',threads=True,progress=False,**{'auto_adjust':True,**kw}); print('DIAG',name,'| con il 22/12:',cnt(df,U),'su',len(U),'| s',round(time.time()-t0,1))
    except Exception as e: print('DIAG',name,type(e).__name__,str(e)[:120])
try:
    df=yf.download(['AAPL','GILD','EPR','KO'],period='5d',interval='1d',group_by='ticker',progress=False,auto_adjust=True); print('DIAG',df['EPR'].tail(4).to_string()); print('DIAG',df['KO'].tail(4).to_string())
except Exception as e: print('DIAG err',e)
for u in ('https://news.google.com/rss/search?q=Nvidia+stock+when:7d&hl=en-US&gl=US&ceid=US:en','https://news.google.com/rss/search?q=Enel+azioni+when:7d&hl=it&gl=IT&ceid=IT:it','https://feeds.finance.yahoo.com/rss/2.0/headline?s=NVDA&region=US&lang=en-US','https://www.bing.com/news/search?q=Nvidia+stock&format=rss'):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=20); b=r.read(); print('DIAG',u[:60],r.status,len(b),b.count(b'<item>'))
    except urllib.error.HTTPError as e: print('DIAG',u[:60],'HTTP',e.code,dict(e.headers).get('Retry-After'))
    except Exception as e: print('DIAG',u[:60],type(e).__name__)
