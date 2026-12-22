"""2026-12-22 用戶問：強勢股名單而家只收資訊科技，回調寬限係咪應該改？
現行：已入選嘅股，條件 3（52W 高線）同 5（EMA9）要連續 2 日收市低過條線而今日低超過 2%，或者連續 3 日低過，先跌出。
名單由價量每日重建（semi_life_bt.py 嘅條件，成交額 >= 5 億）。揀 2018-21，驗證 2022 起。
usage: py -I grace_tech_bt.py <ydata2> <nasdaq_sec.json>   限制：今日股票池同行業（倖存者偏差）、冇市值／營收／EPS／FCF、冇交易成本。"""
import json, os, random, statistics as st, sys
from collections import defaultdict
from multiprocessing import Pool
H = os.path.dirname(os.path.abspath(__file__))
_s = open(os.path.join(H, "semi_life_bt.py"), encoding="utf-8").read().split("YD = sys.argv[1]")[0]
exec(_s[_s.index("src = open("):])
YD = sys.argv[1] if len(sys.argv) > 1 else ""
def leave(h, a, T, D, atr):
    """h = distances to one line, newest last; True = the tolerance is used up"""
    if h[-1] > 0: return False
    lim = T * a if atr else T
    if T is not None and len(h) > 1 and h[-1] < -lim and h[-2] <= 0: return True
    return D is not None and len(h) >= D and all(v <= 0 for v in h[-D:])
def member(rows, rule, rnd=None):
    kind, T, D, B = rule; out, on, hh, hl, bad = {}, False, [], [], 0
    for r in rows:
        hh = (hh + [r[-3]])[-12:]; hl = (hl + [r[-2]])[-12:]; a = r[-5] / 100 if r[-5] > .5 else r[-5]
        base = bool(r[2]) and r[6] >= 5e8; bad = 0 if base else bad + 1
        ok = base and r[4] == 127
        if not ok and on and (r[4] | 0b10100) == 127 and (base or bad <= B):
            if kind == "none": ok = r[4] == 127
            elif kind == "free": ok = True
            elif kind == "rand": ok = r[4] == 127 or rnd.random() < T
            else: ok = not (leave(hh, a, T, D, kind == "atr") or leave(hl, a, T, D, kind == "atr"))
        on = bool(ok)
        if on: out[r[0]] = r[4] != 127 or not base
    return out
def main():
    nd = json.load(open(YD + r"\INDEX_NDX.json")); dates = [r[0] for r in nd]; nc = [r[4] for r in nd]; N = len(dates)
    sec = {x["symbol"].replace("/", "."): x["sector"] for x in json.load(open(sys.argv[2], encoding="utf-8"))["data"]["rows"]}
    jobs = [(os.path.join(YD, f), f[:-5].replace("_", ":", 1), dates) for f in sorted(os.listdir(YD)) if f != "INDEX_NDX.json"]
    with Pool(10) as p: res = [x for x in p.map(one, jobs, chunksize=8) if x[1]]
    t0 = next(i for i, d in enumerate(dates) if d >= "2018-01-02"); per = lambda i: "18-21" if dates[i] < "2022" else "22-26"
    R = {"now 2%/3d": ("pct", .02, 3, 0), "none": ("none", 0, 0, 0), "no limit": ("free", 0, 0, 0)}
    for t in (0, .01, .03, .04, .05, .07): R[f"{t:.0%}/3d"] = ("pct", t, 3, 0)
    for d in (2, 4, 5, 7): R[f"2%/{d}d"] = ("pct", .02, d, 0)
    for t in (.03, .05): R[f"{t:.0%}/5d"] = ("pct", t, 5, 0)
    for t in (.25, .5, .75, 1, 1.5): R[f"{t}ATR/3d"] = ("atr", t, 3, 0)
    for b in (1, 2, 3, 5): R[f"2%/3d base+{b}d"] = ("pct", .02, 3, b)
    for q in (.5, .7): R[f"random keep {q}"] = ("rand", q, 0, 0)
    for grp, f in (("TECH", lambda s: sec.get(s.split(":")[1]) == "Technology"), ("OTHER", lambda s: sec.get(s.split(":")[1]) not in ("Technology", None))):
        X = [x for x in res if f(x[0])]; C = {s: {r[0]: r[1] for r in rows} for s, rows in X}; print("\n#####", grp, len(X), "stocks; atr sample", X[0][1][-1][-5])
        base = None
        for name, rule in R.items():
            rnd = random.Random(5); day, gr, ne, back, ln, tr, w = defaultdict(list), defaultdict(list), defaultdict(int), defaultdict(list), defaultdict(list), defaultdict(list), defaultdict(int)
            for s, rows in X:
                m = member(rows, rule, rnd); c = C[s]; ks = sorted(k for k in m if k >= t0)
                for k in ks:
                    if k + 1 < N and k + 1 in c:
                        x = (c[k + 1] / c[k] - nc[k + 1] / nc[k]) * 1e4; day[k].append(x)
                        if m[k]: gr[per(k)].append(x)
                a = 0
                while a < len(ks):
                    b = a
                    while b + 1 < len(ks) and ks[b + 1] == ks[b] + 1: b += 1
                    i, j = ks[a], ks[b]; p = per(i); a = b + 1
                    if j + 1 not in c or j + 11 >= N: continue
                    ne[p] += 1; ln[p].append(j - i + 1); tr[p].append((c[j + 1] / c[i] - nc[j + 1] / nc[i]) * 100); back[p].append(any(j + q in m for q in range(2, 12)))
            P = {k: st.mean(v) for k, v in day.items()}
            if base is None: base = P
            o = []
            for p in ("18-21", "22-26"):
                v = [P[k] for k in P if per(k) == p]; df = [P.get(k, 0) - base.get(k, 0) for k in range(t0, N - 1) if per(k) == p]
                bl = [sum(df[z:z + 20]) for z in range(0, len(df) - 19, 20)]; se = st.stdev(bl) * len(bl) ** .5 / len(df)
                o.append(f"{p} n{ne[p]} days {st.mean(ln[p]):.1f} trade {st.mean(tr[p]):+.2f}% back10 {st.mean(back[p]):.0%} list/day {st.mean(v):+.1f}bp diff {st.mean(df):+.1f}+-{se:.1f} size {st.mean(len(day[k]) for k in day if per(k) == p):.1f} tolerated-day {st.mean(gr[p]) if gr[p] else 0:+.1f}bp(n{len(gr[p])})")
            print(f"{name:<17}", " | ".join(o))
            if grp == "TECH" and name in ("now 2%/3d", "none", "3%/3d", "4%/3d", "5%/5d", "1ATR/3d", "no limit", "2%/3d base+2d"):
                print("      by year bp/day", {y: round(st.mean(v), 1) for y in range(2018, 2027) if (v := [P[k] for k in P if dates[k][:4] == str(y)])})
if __name__ == "__main__": main()
