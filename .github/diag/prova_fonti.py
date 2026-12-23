import yfinance as yf, sys
T=["ANT","NVDA","QCOM","AAPL","MRK","ENI.MI","ISP.MI","RACE.MI","LDO.MI","VNGA60.MI","EVER","BN.PA"]
print("yfinance",yf.__version__)
for t in T:
    k=yf.Ticker(t); r=[]
    for n,f in (("target",lambda:k.analyst_price_targets),("rac",lambda:k.recommendations_summary.head(1).to_dict("records")),("cal",lambda:k.calendar),("stime",lambda:k.eps_trend.shape if k.eps_trend is not None else None),("info",lambda:{a:k.info.get(a) for a in ("targetMeanPrice","targetLowPrice","targetHighPrice","numberOfAnalystOpinions","recommendationKey","earningsTimestamp","beta","shortPercentOfFloat")})):
        try: r.append(f"{n}={str(f())[:330]}")
        except Exception as e: r.append(f"{n}! {type(e).__name__} {str(e)[:90]}")
    print("##",t," || ".join(r))
