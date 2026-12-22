import os,json,glob,random,bisect,sys
from statistics import median
S=os.environ.get("BT_DATA") or os.path.join(os.environ["TEMP"],"claude","s","202368175601","scratchpad")
random.seed(7)
rows=json.load(open(S+"/nasdaq_sec.json",encoding="utf-8"))["data"]["rows"]; tech={r["symbol"].strip() for r in rows if r["sector"]=="Technology"}
nm=json.load(open(S+"/t_itnames.txt",encoding="utf-8")); it={x.split(":")[1] for x in nm["it"]}; oth={x.split(":")[1] for x in nm["other"]}
use=(tech|it)-oth
ndx=json.load(open(S+"/ydata2/INDEX_NDX.json")); nd={r[0]:r[4] for r in ndx}; nds=[r[0] for r in ndx]
def rsi(v,k=14):
    r=[None]*len(v)
    if len(v)<=k: return r
    ag=al=0
    for i in range(1,k+1):
        d=v[i]-v[i-1]; ag+=max(d,0); al+=max(-d,0)
    ag/=k; al/=k; r[k]=100-100/(1+ag/al) if al else 100
    for i in range(k+1,len(v)):
        d=v[i]-v[i-1]; ag=(ag*(k-1)+max(d,0))/k; al=(al*(k-1)+max(-d,0))/k; r[i]=100-100/(1+ag/al) if al else 100
    return r
E=[]; strong={}; ns=0
for f in glob.glob(S+"/ydata2/*.json"):
    sy=os.path.basename(f)[:-5].split("_",1)[1]
    if sy not in use: continue
    b=[r for r in json.load(open(f)) if r[4] is not None and r[2] is not None]
    if len(b)<300: continue
    ns+=1; d=[x[0] for x in b]; c=[x[4] for x in b]; h=[x[2] for x in b]; vol=[(x[5] or 0)*x[4] for x in b]; r=rsi(c); n=len(c)
    piv=[p>=18 and p+3<n and c[p]==max(c[p-3:p+4]) for p in range(n)]
    for i in range(252,n-20):
        if d[i]<"2018-01-01" or c[i]<10: continue
        if sum(vol[i-19:i+1])/20<1e8: continue
        if c[i]<.8*max(h[i-251:i+1]) or c[i]<sum(c[i-49:i+1])/50: continue
        if d[i] not in nd or d[i+20] not in nd: continue
        fw=c[i+1:i+21]; ret=(c[i+20]/c[i]-1)*100; ex=ret-(nd[d[i+20]]/nd[d[i]]-1)*100
        nh=c[i]==max(c[i-29:i+1])
        best=max([r[p] for p in range(i-30,i-4) if piv[p] and r[p] is not None] or [0]) if nh else 0
        E.append((sy,i,d[i][:4],nh,best,r[i],ret,ex,min(fw)/c[i]-1<=-.10,max(c[i+1:i+11])>c[i],d[i]))
print("stocks",ns,"strong days",len(E),"new-high days",sum(e[3] for e in E))
def dv(e,gap=3,fl=60): return e[3] and e[4]>fl and e[5]<=e[4]-gap
def first(L,k=10):
    o=[];last={}
    for e in L:
        if e[0] not in last or e[1]-last[e[0]]>k: o.append(e)
        last[e[0]]=e[1]
    return o
def st(L): 
    n=len(L)
    return "n=0" if not n else f"n={n:5d} 20d med {median(e[6] for e in L):+5.1f} vsNDX {median(e[7] for e in L):+5.1f} drop10 {100*sum(e[8] for e in L)/n:4.1f}% newhigh10d {100*sum(e[9] for e in L)/n:4.1f}%"
P=[("2018-21",lambda e:e[2]<="2021"),("2022+",lambda e:e[2]>="2022")]
D=[e for e in E if dv(e)]; N=[e for e in E if e[3] and not dv(e)]
for nme,p in P:
    print(nme); 
    for lab,L in(("divergence all days",D),("divergence first in 10d",first(D)),("new high, no div",N),("new high no div first",first(N)),("all strong days",E)): print("  %-26s"%lab,st([e for e in L if p(e)]))
print("BY YEAR first-in-10d div vs no-div")
fd,fn=first(D),first(N)
for y in sorted({e[2] for e in E}): print(y,"DIV",st([e for e in fd if e[2]==y]),"| NO",st([e for e in fn if e[2]==y]))
print("SWEEP")
for fl in(50,60,70):
    for gap in(0,3,5,8,12):
        L=first([e for e in E if dv(e,gap,fl)]); print(fl,gap," | ".join(st([e for e in L if p(e)]) for _,p in P))
print("RANDOM (same count per year, new-high days), 1000 draws")
allnh=[e for e in E if e[3]]
for nme,p in P:
    L=[e for e in fd if p(e)]; by={}
    for e in L: by[e[2]]=by.get(e[2],0)+1
    pool={y:[e for e in allnh if e[2]==y] for y in by}; dr=[];mx=[]
    for _ in range(1000):
        s=[e for y,k in by.items() for e in random.sample(pool[y],k)]; dr.append(100*sum(e[8] for e in s)/len(s)); mx.append(median(e[7] for e in s))
    a=100*sum(e[8] for e in L)/len(L); m=median(e[7] for e in L); print(nme,f"drop10 real {a:.1f} random mean {sum(dr)/1000:.1f}, random>=real {sum(x>=a for x in dr)/10:.1f}% | vsNDX real {m:+.2f} random {sum(mx)/1000:+.2f}, random<=real {sum(x<=m for x in mx)/10:.1f}%")
# length of label
runs=[];cur=None
for e in D:
    if cur and cur[0]==e[0] and e[1]==cur[1]+1: runs[-1]+=1
    else: runs.append(1)
    cur=(e[0],e[1])
print("label runs",len(runs),{k:round(100*sum(x==k for x in runs)/len(runs),1) for k in(1,2,3,4)},"5+",round(100*sum(x>=5 for x in runs)/len(runs),1),"share of new-high days with label",round(100*len(D)/len(allnh),1))
