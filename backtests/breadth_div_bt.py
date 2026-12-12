# 廣度背馳回測（2026-12-12）：QQQ 升但 S5FI 跌，之後 20 日 QQQ 跌超過 5% 嘅機會
# 用法：py breadth_div_bt.py <S5FI json> <QQQ json>（TradingView get-ohlcv columns）
import json, sys, datetime as dt
def load(p):
    b = json.load(open(p, encoding="utf-8"))["bars"]
    return {dt.datetime.fromtimestamp(t, dt.timezone.utc).date(): (c,h) for t, c, h in zip(b["t"], b["c"], b["h"])}
s5, qq = load(sys.argv[1]), load(sys.argv[2])
days = sorted(set(s5) & set(qq)); qc=[qq[d][0] for d in days]; sc=[s5[d][0] for d in days]
R=[]
for i,d in enumerate(days):
    if i<252 or i+20>=len(days) or d.year<2018: continue
    hi=max(qc[i-251:i+1])
    R.append(dict(q5=qc[i]/qc[i-5]-1, s5=sc[i]-sc[i-5], d=d, q10=qc[i]/qc[i-10]-1, q20=qc[i]/qc[i-20]-1, s10=sc[i]-sc[i-10], s20=sc[i]-sc[i-20], near=qc[i]/hi-1, s=sc[i], bad=min(qc[i+1:i+21])/qc[i]-1<-0.05))
P=[r for r in R if r['d'].year<=2021]; V=[r for r in R if r['d'].year>=2022]
def rate(f,sel):
    s=[r for r in sel if f(r)]; return (sum(r['bad'] for r in s)/len(s)*100 if s else float('nan'), len(s))
C={"5日 QQQ升 & S5FI跌>=5": lambda r: r["q5"]>0 and r["s5"]<=-5, "5日 QQQ升 & S5FI跌>=10": lambda r: r["q5"]>0 and r["s5"]<=-10,
 "10日 QQQ升 & S5FI跌>=10": lambda r: r['q10']>0 and r['s10']<=-10,
 "10日 QQQ升 & S5FI跌>=5": lambda r: r['q10']>0 and r['s10']<=-5,
 "20日 QQQ升 & S5FI跌>=10": lambda r: r['q20']>0 and r['s20']<=-10,
 "20日 QQQ升 & S5FI跌>=15": lambda r: r['q20']>0 and r['s20']<=-15,
 "近高3%內 & S5FI 20日跌>=10": lambda r: r['near']>-0.03 and r['s20']<=-10,
 "近高3%內 & S5FI<60": lambda r: r['near']>-0.03 and r['s']<60,
}
for k,f in C.items():
    a=rate(f,P); b=rate(f,V); na=rate(lambda r: not f(r),P); nb=rate(lambda r: not f(r),V)
    print(f"{k:24s} 揀 {a[0]:3.0f}%({a[1]}) 其餘 {na[0]:3.0f}% | 驗 {b[0]:3.0f}%({b[1]}) 其餘 {nb[0]:3.0f}%")
for k in ("20日 QQQ升 & S5FI跌>=10","近高3%內 & S5FI<60"):
    f=C[k]; print(k)
    for y in range(2018,2027):
        s=[r for r in R if r['d'].year==y]; a=rate(f,s); b=rate(lambda r: not f(r),s)
        print(f"  {y}: {a[0]:3.0f}%({a[1]}) 其餘 {b[0]:3.0f}%")

