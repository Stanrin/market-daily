"""2026-12-23 用戶問：點睇每個板塊近期表現？11 個 SPDR 板塊 ETF 對 SPY 三個月／一個月／一星期強弱，之後 20 個交易日會唔會繼續？
每週最後一個交易日計一次；三個月／一個月／一星期 = ETF 對 SPY 嘅比率，對比 60／20／5 個交易日前（起點用前後幾日平均，一日急升急跌唔會影響太大）。usage: py -I sector_rel_bt.py <sectors_px.json>"""
import json, sys, datetime as dt, bisect, random, statistics as st
P = json.load(open(sys.argv[1])); SEC = ["XLK","XLC","XLY","XLF","XLI","XLB","XLE","XLV","XLP","XLU","XLRE"]; D = sorted(P["SPY"]); ix = {d: i for i, d in enumerate(D)}; random.seed(5)
def back(d, kind):
    x = dt.date.fromisoformat(d)
    if kind == "W": y = x-dt.timedelta(days=7)
    else:
        m = x.month-(1 if kind == "M" else 3); yy = x.year+(m-1)//12; m = (m-1) % 12+1
        for dd in range(x.day, 0, -1):
            try: y = dt.date(yy, m, dd); break
            except ValueError: pass
    k = bisect.bisect_right(D, y.isoformat())-1; return D[k] if k >= 0 else None
N = {"Q": (60, 2), "M": (20, 2), "W": (5, 1)}   # days back, +- days averaged at the start
def rel(s, d, kind):
    n, w = N[kind]; i = ix[d]; q = [D[i-k] for k in range(n-w, n+w+1)] if i >= n+w else []
    if not q or any(x not in P[s] for x in q+[d]): return None
    return (P[s][d]/P["SPY"][d]/(sum(P[s][x]/P["SPY"][x] for x in q)/len(q))-1)*100
def row(d, names):
    o = {}
    for s in names:
        v = [rel(s, d, k) for k in "QMW"]
        if None not in v: o[s] = v
    return o
def fwd(s, d, n=20): i = ix[d]; return (P[s][D[i+n]]/P[s][d]-P["SPY"][D[i+n]]/P["SPY"][d])*100 if i+n < len(D) else None
W = [d for a, d in zip(D[1:]+["9999-12-31"], D) if a == "9999-12-31" or dt.date.fromisoformat(a).isocalendar()[:2] != dt.date.fromisoformat(d).isocalendar()[:2]]
if __name__ == "__main__":
    print("12-22", {s: [round(x, 1) for x in v] for s, v in row(D[-1], SEC+["SMH", "IGV", "CIBR"]).items()}); print("12-21", {s: [round(x, 1) for x in v] for s, v in row(D[-2], SEC+["SMH", "IGV", "CIBR"]).items()})
    R = [(d, row(d, SEC)) for d in W if "2018" <= d]; R = [(d, r, {s: fwd(s, d) for s in r}) for d, r in R if ix[d]+20 < len(D)]
    m = lambda v: f"{st.mean(v):+.2f} win {100*sum(x > 0 for x in v)/len(v):.0f}% n{len(v)}" if len(v) > 9 else "-"
    lab = lambda q, k: "both strong" if q > 1 and k > 1 else "turning up" if q < -1 and k > 1 else "turning down" if q > 1 and k < -1 else "both weak" if q < -1 and k < -1 else "near SPY"
    for p, a, b in (("2018-21", "2018", "2022"), ("2022-26", "2022", "2027")):
        X = [r for r in R if a <= r[0] < b]; print("\n"+p, "weeks", len(X), "| all sectors", m([f for _, _, F in X for f in F.values()]))
        for L in ("both strong", "turning up", "near SPY", "turning down", "both weak"): print(f"  {L:13s}", m([F[s] for _, r, F in X for s, v in r.items() if lab(v[0], v[1]) == L]))
        for j, nm in enumerate(("3 months", "1 month", "1 week")):
            def spread(perm=False):
                o = []
                for i, (_, r, F) in enumerate(X):
                    s = sorted(r, key=lambda t: -r[t][j])
                    if perm: s = [Q[i//4 % len(Q)].get(t, 0) for t in s] if False else random.sample(s, len(s))
                    o.append(st.mean(F[t] for t in s[:3])-st.mean(F[t] for t in s[-3:]))
                return o
            o = spread(); w = st.mean(o[::4]) ; t = st.mean(o[::4])/(st.stdev(o[::4])/len(o[::4])**.5); print(f"  top3 minus bottom3 by {nm}: {st.mean(o):+.2f} (every 4th week {w:+.2f}, t {t:+.1f})")
    print("\nby year, top3-bottom3 by 1 month / 3 months")
    for y in range(2018, 2027):
        X = [r for r in R if r[0][:4] == str(y)]; print(y, *(f"{st.mean([st.mean(F[t] for t in sorted(r, key=lambda t: -r[t][j])[:3])-st.mean(F[t] for t in sorted(r, key=lambda t: -r[t][j])[-3:]) for _, r, F in X]):+.2f}" for j in (1, 0)))
