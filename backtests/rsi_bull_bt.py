# RSI bullish divergence: same method as rsi_div_bt.py, mirrored (new 30-day closing low, RSI higher than at an earlier pivot low with RSI < 40)
import os,json,glob,random,bisect
from collections import Counter
from statistics import median
src=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"rsi_div_bt.py"),encoding="utf-8").read().split("E=[]; strong")[0]
exec(src)
E=[]
for f in glob.glob(S+"/ydata2/*.json"):
    sy=os.path.basename(f)[:-5].split("_",1)[1]
    if sy not in use: continue
    b=[r for r in json.load(open(f)) if r[4] is not None and r[2] is not None]
    if len(b)<300: continue
    d=[x[0] for x in b]; c=[x[4] for x in b]; vol=[(x[5] or 0)*x[4] for x in b]; r=rsi(c); n=len(c)
    for i in range(252,n-20):
        if d[i]<"2018-01-01" or c[i]<10 or c[i]!=min(c[i-29:i+1]): continue
        if sum(vol[i-19:i+1])/20<1e8 or d[i] not in nd or d[i+20] not in nd: continue
        pv=[r[p] for p in range(i-30,i-4) if r[p] is not None and c[p]==min(c[p-3:p+4])]
        fw=c[i+1:i+21]; v=sum(abs(c[k]/c[k-1]-1) for k in range(i-19,i+1))/20; k=2*v*20**.5
        ret=(c[i+20]/c[i]-1)*100; ex=ret-(nd[d[i+20]]/nd[d[i]]-1)*100
        E.append((sy,i,d[i][:4],min(pv or [99]),r[i],ret,ex,max(fw)/c[i]-1>=.10,max(fw)/c[i]-1>=k,min(c[i+1:i+11])<c[i],v))
def first(L,k=10):
    o=[];last={}
    for e in L:
        if e[0] not in last or e[1]-last[e[0]]>k: o.append(e)
        last[e[0]]=e[1]
    return o
vs=sorted(e[10] for e in E); cut=[vs[len(vs)*k//10] for k in range(1,10)]; key=lambda e:(e[2],bisect.bisect(cut,e[10]))
pool={}
for e in E: pool.setdefault(key(e),[]).append(e)
print("new-low days",len(E))
def line(L):
    n=len(L); by=Counter(key(e) for e in L); res=[[],[],[]]; f=(lambda x:100*sum(e[7] for e in x)/n,lambda x:100*sum(e[8] for e in x)/n,lambda x:median(e[6] for e in x))
    for _ in range(500):
        x=[e for q,c in by.items() for e in random.choices(pool[q],k=c)]
        for j in range(3): res[j].append(f[j](x))
    return f"n={n} newlow10d {100*sum(e[9] for e in L)/n:.0f}% | "+" | ".join(f"{nm} {f[j](L):.1f} rand {sum(res[j])/500:.1f} p{sum(v>=f[j](L) for v in res[j])/5:.1f}" for j,nm in enumerate(("up10","up2x","vsNDX")))
for fl in(40,30):
    for gap in(0,3,5,8,12,15):
        L=first([e for e in E if e[3]<fl and e[4]>=e[3]+gap])
        for nm,p in(("18-21",lambda y:y<="2021"),("22+",lambda y:y>="2022")):
            q=[e for e in L if p(e[2])]
            if len(q)>=20: print(fl,gap,nm,line(q))
L=first([e for e in E if e[3]<40 and e[4]>=e[3]+3])
for y in sorted({e[2] for e in E}):
    q=[e for e in L if e[2]==y]
    if q: print(y,line(q))
