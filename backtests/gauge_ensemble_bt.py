import sys, io, contextlib, os
# second round: is the average of 18 settings really better than the single live setting?  usage: gauge_ensemble_bt.py long.json
sys.argv = [sys.argv[0], sys.argv[1]]
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "gauge_video_bt.py"), encoding="utf-8-sig").read().split('print("data"')[0]
exec(src)
def grid(g, E, Ds):
    o = [0]*g.n; c = 0
    for e in E:
        for d in Ds: o = [a+b for a, b in zip(o, g.score({k: g.read(k, e, d) for k in g.ser}))]; c += 1
    return [x/c for x in o]
GR = {"18 (10-50 x 3,5,8)": ((10,15,21,30,40,50),(3,5,8)), "只換 EMA, 5日": ((10,15,21,30,40,50),(5,)), "只換日數, EMA21": ((21,),(3,5,8)), "9 (10,21,50 x 3,5,8)": ((10,21,50),(3,5,8)), "3 (10,21,50 x 5)": ((10,21,50),(5,)), "窄 (15,21,30 x 4,5,6)": ((15,21,30),(4,5,6)), "短 (10,15,21 x 3,5,8)": ((10,15,21),(3,5,8)), "長 (30,40,50 x 3,5,8)": ((30,40,50),(3,5,8)), "寬 (8-60 x 2-10)": ((8,13,21,34,60),(2,5,10))}
live = {id(g): g.score() for g in (A, B)}; X = {k: {id(g): grid(g, *v) for g in (A, B)} for k, v in GR.items()}
print("== 1 auc of each average"); print("live", [round(auc(g, live[id(g)], I), 1) for _, g, I in PER])
for k, x in X.items(): print(f"{k:24s}", [round(auc(g, x[id(g)], I), 1) for _, g, I in PER])
M18 = X["18 (10-50 x 3,5,8)"]
print("== 2 thresholds for the 18 average (share of full): gap | vol ratio | days"); TT = [.2+.025*z for z in range(17)]
for t in TT:
    o = []
    for p, g, I in PER:
        x = stat(g, M18[id(g)], I, t); o.append(f"{x['lo']:3.0f}/{x['hi']:3.0f} {x['gap']:3.0f} {x['vr']:.2f} n{100*x['nl']/len(I):.0f}%/{100*x['nh']/len(I):.0f}%" if x else "na")
    print(f"{t:.3f} (±{t*13.5:.1f})", " | ".join(o))
g, I = B, PER[2][2]; best = max((stat(g, M18[id(g)], I, t)["gap"], t) for t in TT if stat(g, M18[id(g)], I, t) and min(stat(g, M18[id(g)], I, t)["nl"], stat(g, M18[id(g)], I, t)["nh"]) >= .15*len(I)); T = best[1]; print("picked on 2018-21:", best, T*13.5)
def env(sc, t): return [1 if x >= t-1e-9 else -1 if x <= -t+1e-9 else 0 for x in sc]
print("== 3 head to head"); L = 7/13.5
for p, g, I in PER:
    for nm, sc, t in (("live", live[id(g)], L), ("avg18", M18[id(g)], T)):
        x = stat(g, sc, I, t-1e-9); e = env(sc, t); sw = sum(e[i] != e[i-1] for i in I)/(len(I)/252)
        print(p, nm, f"drop {x['lo']:.0f}/{x['hi']:.0f} gap {x['gap']:.0f} vol {x['vl']:.0f}/{x['vh']:.0f} ratio {x['vr']:.2f} days {x['nl']}/{x['nh']} switches {sw:.0f}/yr")
print("== 4 block bootstrap (60-day blocks) of the auc difference avg18 - live")
al = []
for p, g, I in PER:
    bl = [I[i:i+60] for i in range(0, len(I), 60)]; d = []
    for _ in range(300):
        s = [i for b in random.choices(bl, k=len(bl)) for i in b]; m = {}
        class Q: pass
        q = Q(); q.bad = [g.bad[i] for i in s]; r = range(len(s)); q.pv = None
        u = auc(q, [M18[id(g)][i] for i in s], list(r)) - auc(q, [live[id(g)][i] for i in s], list(r)); d.append(u)
    d.sort(); print(p, "median %.1f, 5%%-95%% %.1f..%.1f, share>0 %.2f" % (st.median(d), d[15], d[285], mean([x > 0 for x in d])))
print("== 5 random control for avg18 (500 shifts): gap, vol ratio")
for p, g, I in PER:
    sc = M18[id(g)]; x = stat(g, sc, I, T-1e-9); m = len(I); c = [0, 0]
    for _ in range(500):
        k = random.randrange(40, m-40); t = [0]*g.n
        for z, i in enumerate(I): t[i] = sc[I[(z+k) % m]]
        y = stat(g, t, I, T-1e-9); c[0] += y["gap"] >= x["gap"]; c[1] += y["vr"] >= x["vr"]
    print(p, c[0]/500, c[1]/500)
print("== 6 first day NDX is 10% below its 252-day high (after >=60 days not): state that day, live vs avg18")
for g in (A, B):
    q = g.q; on, since, out = False, 99, []
    for i in range(70, g.n):
        dd = q[i]/max(q[max(0, i-251):i+1])-1
        if dd <= -.10 and since >= 60 and (g is B or g.D[i] < "2012"): out.append((g.D[i], env(live[id(g)], L)[i], env(M18[id(g)], T)[i]))
        since = 0 if dd <= -.10 else since+1
    print(out)
print("== 7 by year avg18: drop 防守/進攻 (days)")
for y in range(2008, 2027):
    g = A if y < 2012 else B; I = g.I(str(y), str(y+1)); e = env(M18[id(g)], T); P = lambda v: f"{100*mean([g.bad[i] for i in v]):.0f}%({len(v)})" if v else "-"
    print(y, P([i for i in I if e[i] == -1]), P([i for i in I if e[i] == 1]), "all", P(I))
print("== 8 latest days"); 
for i in range(B.n-12, B.n): print(B.D[i], round(live[id(B)][i]*13.5, 1), env(live[id(B)], L)[i], round(M18[id(B)][i]*13.5, 1), env(M18[id(B)], T)[i])
