import csv, json, sys, math, random, statistics as st
# 2026-12-22 (user): is oil worth a place in the risk gauge - on its own, against other assets, or through proxies?
# usage: oil_gauge_bt.py history/etf_daily.csv oil.json     Same reading as the live gauge: trend flips after 5 days in a row
# on the other side of EMA21. Outcome: does NDX close more than 5% lower at some point in the next 20 trading days.
rows = list(csv.DictReader(open(sys.argv[1], encoding="utf-8"))); M = json.load(open(sys.argv[2])); random.seed(7)
G = ["HYG","IEF","CPER","GLD","UUP","MOVE","VIX","VIX3M","XLY","XLP","SPHB","SPLV","IWM","SPY","RSP","RSPT","SMH","IGV","XLV","XLU","NDX","SPX"]
OP = [k for k in M if k != "IEF"]
def f(x):
    try: return float(x)
    except: return None
D, S, last = [], {k: [] for k in G + OP}, {}
for r in rows:
    d, v = r["date"], {k: f(r.get(k)) for k in G}
    for k in OP:
        x = M[k].get(d)
        if x is not None: last[k] = (x, 0)
        elif k in last and last[k][1] < 2: x = last[k][0]; last[k] = (x, last[k][1] + 1)
        v[k] = x
    if v["MOVE"] is None and S["MOVE"]: v["MOVE"] = S["MOVE"][-1]
    if any(v[k] is None for k in G + OP): continue
    D.append(d)
    for k in v: S[k].append(v[k])
n = len(D)
def ema(xs, p=21):
    e, o = None, []
    for x in xs: e = x if e is None else x*2/(p+1) + e*(1-2/(p+1)); o.append(e)
    return o
def hyst(a, P=5):
    o, t = [], 0
    for i in range(n):
        w = a[max(0, i-P+1):i+1]
        if len(w) == P: t = 1 if all(w) else -1 if not any(w) else t
        o.append(t)
    return o
ab = lambda r, p=21: [x > y for x, y in zip(r, ema(r, p))]
R = lambda a, b: [x/y for x, y in zip(S[a], S[b])]
rd = lambda r, sg=1, p=21, P=5: [sg*x for x in hyst(ab(r, p), P)]
def voladj(T, DD, N=20):
    def idx(ks):
        x, o, r = 100.0, [], [0.0]
        for i in range(1, n): r.append(sum(S[k][i]/S[k][i-1]-1 for k in ks)/len(ks))
        for i in range(n):
            if i > N:
                s = st.pstdev(r[i-N:i]); x *= 1 + r[i]*.01/s if s > 0 else 1
            o.append(x)
        return o
    return [x/y for x, y in zip(idx(T), idx(DD))]
base = [rd(R("HYG","IEF")), rd(R("CPER","GLD")), rd(S["UUP"],-1), rd(S["MOVE"],-1), rd(R("VIX","VIX3M"),-1)]
surf = [rd(R(a,b)) for a,b in (("XLY","XLP"),("SPHB","SPLV"),("IWM","SPY"),("RSP","SPY"),("NDX","SPX"))] + [rd(voladj(["RSPT","SMH","IGV"],["XLP","XLV","XLU"]))]
gauge = [1.5*sum(s[i] for s in base) + sum(s[i] for s in surf) for i in range(n)]
q, H = S["NDX"], 20
idx = [i for i in range(n-H) if D[i] >= "2018-03-01"]; I1 = [i for i in idx if D[i] < "2022"]; I2 = [i for i in idx if D[i] >= "2022"]
bad = {i: min(q[i+1:i+H+1])/q[i]-1 < -.05 for i in idx}
fv = {i: st.pstdev([q[j+1]/q[j]-1 for j in range(i, i+H)])*math.sqrt(252)*100 for i in idx}
fr = {i: (q[i+H]/q[i]-1)*100 for i in idx}
P = lambda v: 100*sum(bad[i] for i in v)/len(v) if len(v) >= 20 else float("nan")
def gap(s, I): return P([i for i in I if s[i] == -1]) - P([i for i in I if s[i] == 1])
ret = lambda k: [0.0] + [S[k][i]/S[k][i-1]-1 for i in range(1, n)]
crack = [(2*a*42 + b*42)/3/c for a, b, c in zip(S["RB=F"], S["HO=F"], S["CL=F"])]
cu = hyst(ab(S["CPER"])); oil = hyst(ab(S["USO"])); xl = hyst(ab(R("XLE","SPY")))
C = {  # +1 = 進攻
 "[油] WTI CL": S["CL=F"], "[油] Brent": S["BZ=F"], "[油] USO": S["USO"],
 "[關係] 油/金": R("USO","GLD"), "[關係] 油/銅": R("USO","CPER"), "[關係] 油/SPY": R("USO","SPY"), "[關係] 油/美元": R("USO","UUP"), "[關係] 油/國債 IEF": R("USO","IEF"), "[關係] 油/商品 DBC": R("USO","DBC"),
 "[代理] XLE": S["XLE"], "[代理] XLE/SPY": R("XLE","SPY"), "[代理] XOP/SPY": R("XOP","SPY"), "[代理] OIH/SPY": R("OIH","SPY"), "[代理] XLE/XLY": R("XLE","XLY"), "[代理] XLE/XLP": R("XLE","XLP"), "[代理] XLE/油": R("XLE","USO"),
 "[代理] 航空 JETS/SPY": R("JETS","SPY"), "[代理] 運輸 IYT/SPY": R("IYT","SPY"), "[代理] 通脹預期 TIP/IEF": R("TIP","IEF"), "[代理] 油波幅 OVX": S["^OVX"], "[代理] OVX/VIX": R("^OVX","VIX"), "[代理] 煉油毛利": crack, "[代理] 加元": S["CADUSD=X"], "[代理] 挪威克朗": S["NOKUSD=X"]}
sig = {k: rd(v) for k, v in C.items()}
print("range", D[idx[0]], D[-1], "days", len(idx), "base rate", round(P(I1)), round(P(I2)))
# random control: shift the whole signal in time (keeps its own persistence); p = share of shifts with a gap at least as big
def shift_p(s, I, g, N=400):
    a, m, c = idx[0], n - idx[0], 0; w = s[a:]
    for _ in range(N):
        k = random.randrange(60, m-60); t = {i: w[(i-a+k) % m] for i in I}
        x = P([i for i in I if t[i] == -1]) - P([i for i in I if t[i] == 1])
        c += x >= g
    return c/N
# volatility control: the gap inside each third of the past-20-day NDX volatility, averaged
pv = [0]*n
for i in range(21, n): pv[i] = st.pstdev([q[j]/q[j-1]-1 for j in range(i-19, i+1)])
def vgap(s, I):
    o = sorted(I, key=lambda i: pv[i]); k = len(o)//3; g = [gap(s, o[a*k:(a+1)*k]) for a in range(3)]; g = [x for x in g if x == x]
    return sum(g)/len(g) if g else float("nan")
print("\n== 1 alone: direction picked on 2018-21; gap = P(drop>5%) 防守 - 進攻; p = random shift; vg = gap at equal volatility")
pick = {}
for k, s in sig.items():
    g1 = gap(s, I1); sg = 1 if g1 >= 0 else -1; t = [sg*x for x in s]; pick[k] = t; a, b = gap(t, I1), gap(t, I2)
    print(f"{k:22s} {'升=進攻' if sg==1 else '升=防守'} 18-21 {a:4.0f} (p{shift_p(t,I1,a):.2f} vg{vgap(t,I1):4.0f}) | 22+ {b:4.0f} (p{shift_p(t,I2,b):.2f} vg{vgap(t,I2):4.0f})")
for k, v in {"(現有) HYG/IEF": base[0], "(現有) 銅/金": base[1], "(現有) VIX 結構": base[4], "(現有) 高beta": surf[1], "(現有) NDX/SPX": surf[4]}.items(): print(f"{k:22s} 18-21 {gap(v,I1):4.0f} | 22+ {gap(v,I2):4.0f}")
print("\n== 2 four states: oil x copper (demand or supply)")
for a, b, l in ((1,1,"油升銅升"),(1,-1,"油升銅跌"),(-1,1,"油跌銅升"),(-1,-1,"油跌銅跌")):
    print(l, " | ".join(f"{P(v):.0f}% n{len(v)} vol{st.mean(fv[i] for i in v):.0f} ret{st.mean(fr[i] for i in v):+.1f}" for v in ([i for i in I if oil[i]==a and cu[i]==b] for I in (I1, I2))))
print("\n== 2b stock-oil 60d correlation (daily returns NDX, USO)")
ru, rq = ret("USO"), ret("NDX"); co = [0]*n
for i in range(60, n): co[i] = st.correlation(ru[i-59:i+1], rq[i-59:i+1])
for th in (0, .1, .2, .3, .4):
    print(f"corr>{th}", " | ".join(f"{P([i for i in I if co[i]>th]):.0f}% vs {P([i for i in I if co[i]<=th]):.0f}% n{sum(co[i]>th for i in I)}" for I in (I1, I2)))
print("\n== 3 shock sweep: change of oil over W days beyond X -> P(drop>5%), n")
for W in (5, 10, 20, 60):
    for X in (.05, .1, .15, .2, .3):
        def cell(sg, I):
            v = [i for i in I if i >= W and sg*(S["CL=F"][i]/S["CL=F"][i-W]-1) >= X]; ep = sum(1 for a, b in zip([-99]+v, v) if b-a > 20)
            return f"{P(v):3.0f}% n{len(v)}/{ep}ep"
        print(f"W{W} {X:.0%}  up: {cell(1,I1)} | {cell(1,I2)}   down: {cell(-1,I1)} | {cell(-1,I2)}")
for X in (30, 35, 40, 45, 50, 60): print(f"OVX>{X}", " | ".join(f"{P([i for i in I if S['^OVX'][i]>X]):.0f}% n{sum(S['^OVX'][i]>X for i in I)}" for I in (I1, I2)))
def best(sc, full):
    o = []
    for t in [x/2 for x in range(int(full*.6), int(full*1.0)+1)]:
        lo, hi = [i for i in I1 if sc[i] <= -t], [i for i in I1 if sc[i] >= t]
        if min(len(lo), len(hi)) < .15*len(I1): continue
        o.append((P(lo)-P(hi), t))
    return max(o)[1] if o else None
def rep(name, sc, full, th=None):
    t = th or best(sc, full); o = f"{name:30s} th±{t} "; gs = []
    for I in (I1, I2):
        lo, hi = [i for i in I if sc[i] <= -t], [i for i in I if sc[i] >= t]; g = P(lo)-P(hi); gs.append(g)
        o += f"| {P(lo):3.0f}/{P(hi):3.0f} gap {g:3.0f} vol {st.mean(fv[i] for i in lo)-st.mean(fv[i] for i in hi):4.1f} "
    e = [1 if sc[i] >= t else -1 if sc[i] <= -t else 0 for i in idx]; sw = sum(a != b for a, b in zip(e, e[1:]))/(len(idx)/252)
    print(o + f"| {sw:.0f}/yr"); return gs, t
print("\n== 4 joined to the live gauge; threshold re-picked on 2018-21 each time (防守/進攻)")
g0, t0 = rep("live (th 7)", gauge, 13.5, 7); rep("live re-picked", gauge, 13.5)
res = {}
for k, t in pick.items():
    for w, l in ((1.5, "底"), (1, "表")): res[k, l] = rep(f"+{k} {l}", [g + w*x for g, x in zip(gauge, t)], 13.5+w)[0]
nocu = [g - 1.5*c for g, c in zip(gauge, base[1])]
rep("live without 銅/金", nocu, 12)
for k in ("[關係] 油/金", "[關係] 油/銅", "[代理] XLE/SPY", "[代理] 油波幅 OVX"): rep("銅/金 -> " + k, [g + 1.5*x for g, x in zip(nocu, pick[k])], 13.5)
print("\n== 5 random added reading: shift each candidate in time, join as 底, re-pick; how often better than live in both periods")
hit = N = 0; g_l = []
for _ in range(300):
    s = random.choice(list(pick.values())); a, m = idx[0], n-idx[0]; k = random.randrange(60, m-60); w = s[a:]
    sc = [gauge[i] + (1.5*w[(i-a+k) % m] if i >= a else 0) for i in range(n)]; t = best(sc, 15)
    if not t: continue
    gs = [P([i for i in I if sc[i] <= -t]) - P([i for i in I if sc[i] >= t]) for I in (I1, I2)]; N += 1; hit += gs[0] > g0[0] and gs[1] > g0[1]; g_l.append(gs)
print("both better:", hit, "of", N, "median", [round(st.median(x[j] for x in g_l)) for j in (0, 1)])
good = [k for k, g in res.items() if g[0] > g0[0] and g[1] > g0[1]]; print("candidates better in both:", good)
print("\n== 6 by year, alone (防守/進攻)")
show = sorted(pick, key=lambda k: -min(gap(pick[k], I1), gap(pick[k], I2)))[:5]
for k in show:
    print(k, " ".join(f"{y}:{P([i for i in idx if D[i][:4]==y and pick[k][i]==-1]):.0f}/{P([i for i in idx if D[i][:4]==y and pick[k][i]==1]):.0f}" for y in map(str, range(2018, 2027))))
    print("   EMA/day sweep", " ".join(f"{p}/{d}:" + "/".join(f"{gap([(1 if pick[k][-1]==sig[k][-1] else -1)*x for x in rd(C[k],1,p,d)], I):.0f}" for I in (I1, I2)) for p in (10, 21, 34, 50) for d in (3, 5, 8)))
ag = lambda a, b: 100*sum(a[i]==b[i] for i in idx)/len(idx)
print("overlap with 銅/金:", {k: round(ag(pick[k], base[1])) for k in show}); print("today:", D[-1], {k: v[-1] for k, v in pick.items()})
print("\n== 7 leave one out of the live 11 at several thresholds (share of full score): gap 18-21/22+")
NM = ["HYG/IEF","銅/金","美元","MOVE","VIX 結構","XLY/XLP","高beta","細價股","等權重","NDX/SPX","科技/防守"]; al = [(1.5, x) for x in base] + [(1, x) for x in surf]
def row(name, sc, full):
    o = []
    for sh in (.41, .44, .48, .52, .55):
        t = round(full*sh*2)/2; g = [P([i for i in I if sc[i] <= -t]) - P([i for i in I if sc[i] >= t]) for I in (I1, I2)]; o.append(f"±{t}:{g[0]:.0f}/{g[1]:.0f}")
    print(f"{name:12s}", "  ".join(o))
row("全部", gauge, 13.5)
for j, (w, x) in enumerate(al): row("冇 " + NM[j], [g - w*y for g, y in zip(gauge, x)], 13.5 - w)
row("+XLE/油 底", [g + 1.5*x for g, x in zip(gauge, pick["[代理] XLE/油"])], 15)
print("銅/金 by year", " ".join(f"{y}:{P([i for i in idx if D[i][:4]==y and base[1][i]==-1]):.0f}/{P([i for i in idx if D[i][:4]==y and base[1][i]==1]):.0f}" for y in map(str, range(2018, 2027))))
print("XLE/油 by year", " ".join(f"{y}:{P([i for i in idx if D[i][:4]==y and pick['[代理] XLE/油'][i]==-1]):.0f}/{P([i for i in idx if D[i][:4]==y and pick['[代理] XLE/油'][i]==1]):.0f}" for y in map(str, range(2018, 2027))))
