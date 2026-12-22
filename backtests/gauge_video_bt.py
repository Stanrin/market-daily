import json, sys, math, random, statistics as st
# 2026-12-22 (user): check the live gauge the way the video does - threshold moved over 18 settings, each reading removed,
# 500 random controls, volatility as well as direction - plus years never used to design it (2008-2017).
# usage: gauge_video_bt.py long.json
M = json.load(open(sys.argv[1])); random.seed(11)
def build(names):
    cal = sorted(set(M["NDX"]) & set(M["SPY"])); D, S, last = [], {k: [] for k in names}, {}
    for d in cal:
        if d > "2026-12-21": break
        v = {}
        for k in names:
            x = M[k].get(d)
            if x is not None: last[k] = (x, 0)
            elif k in last and last[k][1] < 3: x = last[k][0]; last[k] = (x, last[k][1]+1)
            v[k] = x
        if any(x is None for x in v.values()): continue
        D.append(d)
        for k in names: S[k].append(v[k])
    return D, S
def ema(xs, p):
    e, o, a = None, [], 2/(p+1)
    for x in xs: e = x if e is None else x*a + e*(1-a); o.append(e)
    return o
def hyst(a, P):
    o, t, run, prev = [], 0, 0, None
    for x in a:
        run = run+1 if x == prev else 1; prev = x
        if run >= P: t = 1 if x else -1
        o.append(t)
    return o
class G:
    def __init__(s, old):
        names = [k for k in M if k not in (("CPER","SPHB","SPLV") if old else ("HG",))]
        s.D, s.S = build(names); s.n = len(s.D); S = s.S
        R = lambda a, b: [x/y for x, y in zip(S[a], S[b])]
        def idx(ks, N=20):
            x, o, r = 100.0, [], [0.0]
            for i in range(1, s.n): r.append(sum(S[k][i]/S[k][i-1]-1 for k in ks)/len(ks))
            for i in range(s.n):
                if i > N:
                    sd = st.pstdev(r[i-N:i]); x *= 1 + r[i]*.01/sd if sd > 0 else 1
                o.append(x)
            return o
        a, b = idx(["RSPT","SMH","IGV"]), idx(["XLP","XLV","XLU"])
        s.ser = {"垃圾債/國債": (R("HYG","IEF"),1,1.5), "銅/金": (R("HG" if old else "CPER","GLD"),1,1.5), "美元": (S["UUP"],-1,1.5), "MOVE": (S["MOVE"],-1,1.5), "VIX結構": (R("VIX","VIX3M"),-1,1.5),
            "非必需/必需": (R("XLY","XLP"),1,1), "高beta/低波": (None if old else R("SPHB","SPLV"),1,1), "細價/大型": (R("IWM","SPY"),1,1), "等權/市值": (R("RSP","SPY"),1,1), "科技/防守": ([x/y for x, y in zip(a, b)],1,1), "NDX/SPX": (R("NDX","SPX"),1,1)}
        if old: del s.ser["高beta/低波"]
        s.full = sum(w for _, _, w in s.ser.values()); s.rd = {k: s.read(k, 21, 5) for k in s.ser}
        q = S["NDX"]; s.q = q; H = 20
        r = [0.0] + [q[i]/q[i-1]-1 for i in range(1, s.n)]; s.r = r
        s.fv = [st.pstdev(r[i+1:i+H+1])*math.sqrt(252)*100 if i+H < s.n else None for i in range(s.n)]
        s.bad = [min(q[i+1:i+H+1])/q[i]-1 < -.05 if i+H < s.n else None for i in range(s.n)]
        s.fr = [(q[i+H]/q[i]-1)*100 if i+H < s.n else None for i in range(s.n)]
        s.pv = [st.pstdev(r[max(1,i-19):i+1])*math.sqrt(252)*100 if i > 20 else 0 for i in range(s.n)]
    def read(s, k, p, d):
        x, sg, _ = s.ser[k]; e = ema(x, p); return [sg*v for v in hyst([a > b for a, b in zip(x, e)], d)]
    def score(s, rd=None, w=None):
        rd = rd or s.rd; w = w or {k: s.ser[k][2] for k in rd}; f = sum(w[k] for k in rd)
        return [sum(w[k]*rd[k][i] for k in rd)/f for i in range(s.n)]
    def I(s, a, b): return [i for i in range(70, s.n-20) if a <= s.D[i] < b]
mean = lambda v: sum(v)/len(v) if v else float("nan")
def stat(g, sc, I, th):
    lo, hi = [i for i in I if sc[i] <= -th], [i for i in I if sc[i] >= th]
    if len(lo) < 20 or len(hi) < 20: return None
    P = lambda v: 100*mean([g.bad[i] for i in v]); V = lambda v: mean([g.fv[i] for i in v])
    return dict(gap=P(lo)-P(hi), lo=P(lo), hi=P(hi), vr=V(lo)/V(hi), vl=V(lo), vh=V(hi), nl=len(lo), nh=len(hi), rl=mean([g.fr[i] for i in lo]), rh=mean([g.fr[i] for i in hi]), all=P(I), va=V(I))
def auc(g, x, I):  # threshold-free: chance that a day before a >5% drop has a more defensive reading than a day before none
    o = sorted(I, key=lambda i: -x[i]); rk, j = {}, 0
    while j < len(o):
        k = j
        while k+1 < len(o) and x[o[k+1]] == x[o[j]]: k += 1
        for m in range(j, k+1): rk[o[m]] = (j+k)/2+1
        j = k+1
    b = [i for i in I if g.bad[i]]; nb, ng = len(b), len(I)-len(b)
    return (sum(rk[i] for i in b)-nb*(nb+1)/2)/(nb*ng)*100 if nb and ng else float("nan")
def auc_v(g, x, I):  # same, inside thirds of the past-20-day volatility
    o = sorted(I, key=lambda i: g.pv[i]); k = len(o)//3; return mean([auc(g, x, o[a*k:(a+1)*k]) for a in range(3)])
A, B = G(True), G(False)
PER = [("2008–11*", A, A.I("2007-10","2012")), ("2012–17", B, B.I("2012-03","2018")), ("2018–21", B, B.I("2018","2022")), ("2022起", B, B.I("2022","2027"))]
print("data", A.D[0], B.D[0], B.D[-1], [(p, len(I)) for p, _, I in PER]); TH = 7/13.5
print("\n== A live gauge by period")
for p, g, I in PER:
    sc = g.score(); x = stat(g, sc, I, TH-1e-9)
    print(p, {k: round(v, 2 if k == "vr" else 1) for k, v in x.items()} if x else None, "auc", round(auc(g, sc, I)), "auc@equal vol", round(auc_v(g, sc, I)))
print("\n== B 500 random shifts: share of random at least as good (gap / vol ratio)")
for p, g, I in PER:
    sc = g.score(); x = stat(g, sc, I, TH-1e-9); a, m = I[0], len(I); c = [0, 0, 0]
    for _ in range(500):
        k = random.randrange(40, m-40); t = [0]*g.n
        for z, i in enumerate(I): t[i] = sc[I[(z+k) % m]]
        y = stat(g, t, I, TH-1e-9); c[0] += y["gap"] >= x["gap"]; c[1] += y["vr"] >= x["vr"]; c[2] += 1
    print(p, round(c[0]/c[2], 3), round(c[1]/c[2], 3))
print("\n== C 18 thresholds (score out of 13.5): gap | vol ratio")
for t in [3+.5*x for x in range(18)]:
    o = []
    for p, g, I in PER:
        x = stat(g, g.score(), I, t/13.5-1e-9); o.append(f"{x['gap']:4.0f} {x['vr']:.2f} n{x['nl']}/{x['nh']}" if x else "  na")
    print(f"±{t:4.1f}", " | ".join(o))
print("\n== D remove each reading: auc change vs live (negative = the reading helps)")
L = [auc(g, g.score(), I) for _, g, I in PER]; print("live", [round(x, 1) for x in L])
for k in B.ser:
    o = []
    for (p, g, I), l in zip(PER, L):
        if k not in g.ser: o.append("  - "); continue
        o.append(f"{auc(g, g.score({a: b for a, b in g.rd.items() if a != k}), I)-l:+.1f} (alone {auc(g, g.rd[k], I):.0f})")
    print(k, o)
print("\n== E EMA length x days: auc")
for e in (10, 15, 21, 30, 40, 50):
    print(e, " ".join(f"d{d}:" + "/".join(f"{auc(g, g.score({k: g.read(k, e, d) for k in g.ser}), I):.0f}" for _, g, I in PER) for d in (1, 3, 5, 8, 10)))
print("\n== F alternatives: auc (auc at equal past volatility)")
def ens(g):
    o = [0]*g.n; c = 0
    for e in (10, 15, 21, 30, 40, 50):
        for d in (3, 5, 8): o = [a+b for a, b in zip(o, g.score({k: g.read(k, e, d) for k in g.ser}))]; c += 1
    return [x/c for x in o]
def smooth(x, p=10): return ema(x, p)
def sma(q, p): return [mean(q[max(0, i-p+1):i+1]) for i in range(len(q))]
def zs(x):  # percentile of today in its own past 252 days, no look-ahead, -> -1..1 (high = calm)
    o = []
    for i in range(len(x)):
        w = x[max(0, i-251):i+1]; o.append(1-2*sum(v <= x[i] for v in w)/len(w))
    return o
ALT = {}
for g in (A, B):
    base = g.score(); eq = g.score(w={k: 1 for k in g.ser}); E = ens(g); s200 = sma(g.q, 200); s50 = sma(g.q, 50)
    t200 = [1 if a > b else -1 for a, b in zip(g.q, s200)]; vx = [-v for v in g.S["VIX"]]; vz = zs(g.S["VIX"]); pvz = zs(g.pv); rvn = [-v for v in g.pv]
    ALT[id(g)] = {"現行": base, "全部等重": eq, "18個設定平均": E, "現行再平滑10日": smooth(base), "淨係 NDX 企 SMA200": t200, "淨係 NDX 距 SMA200 %": [a/b-1 for a, b in zip(g.q, s200)], "淨係 VIX 水平": vx, "淨係 NDX 過去20日波幅": rvn,
        "VIX 一年內排位": vz, "現行+SMA200 各半": [(a+b)/2 for a, b in zip(base, t200)], "現行+VIX排位 各半": [(a+b)/2 for a, b in zip(base, vz)], "18平均+VIX排位": [(a+b)/2 for a, b in zip(E, vz)], "現行+波幅排位": [(a+b)/2 for a, b in zip(base, pvz)]}
for k in ALT[id(A)]: print(f"{k:20s}", " | ".join(f"{p} {auc(g, ALT[id(g)][k], I):.0f} ({auc_v(g, ALT[id(g)][k], I):.0f})" for p, g, I in PER))
print("\n== G same number of days: worst 15% / best 20% of days of each score inside the period: drop>5%, volatility")
for k in ALT[id(A)]:
    o = []
    for p, g, I in PER:
        z = sorted(I, key=lambda i: ALT[id(g)][k][i]); lo, hi = z[:int(.15*len(z))], z[-int(.2*len(z)):]
        o.append(f"{100*mean([g.bad[i] for i in lo]):.0f}/{100*mean([g.bad[i] for i in hi]):.0f} vol {mean([g.fv[i] for i in lo]):.0f}/{mean([g.fv[i] for i in hi]):.0f}")
    print(f"{k:20s}", " | ".join(o))
print("\n== H by year: drop>5% after 防守/進攻 (days)")
for y in range(2008, 2027):
    g = A if y < 2012 else B; I = g.I(str(y), str(y+1)); sc = g.score(); lo, hi = [i for i in I if sc[i] <= -TH+1e-9], [i for i in I if sc[i] >= TH-1e-9]
    P = lambda v: f"{100*mean([g.bad[i] for i in v]):.0f}%({len(v)})" if v else "-"
    print(y, P(lo), P(hi), "all", P(I), "vol", *(f"{mean([g.fv[i] for i in v]):.0f}" if v else "-" for v in (lo, hi, I)))
