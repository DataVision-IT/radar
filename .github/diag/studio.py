import yfinance as yf,numpy as np
for t in ("SOL-EUR","BTC-EUR"):
    c=yf.Ticker(t).history(period="max",auto_adjust=True)["Close"].dropna();r=c.pct_change().dropna();g=lambda n:round((c.iloc[-1]/c.iloc[-1-n]-1)*100,1)
    print("@@",t,"da",str(c.index[0])[:10],"ora",round(float(c.iloc[-1]),2),str(c.index[-1])[:10],"1m",g(30),"6m",g(182),"1a",g(365),"3a",g(1095) if len(c)>1096 else None,"max",round(float(c.max()),1),str(c.idxmax())[:10],"dal max",round((c.iloc[-1]/c.max()-1)*100),"min1a",round(float(c.iloc[-365:].min()),1),"vol63 %.1f"%(r.iloc[-63:].std()*100),"peggior calo",round(((c/c.cummax()-1).min())*100),"12m in perdita %.0f"%((c.shift(-365)/c-1).dropna().lt(0).mean()*100),"21g <-10 toccato %.0f"%((c[::-1].rolling(30).min()[::-1].shift(-1)/c-1).dropna().le(-.1).mean()*100))
