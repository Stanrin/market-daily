"""2026-12-22 用戶問：回調寬限洗唔洗補埋條件 1（年線）同 4（52W 低線）？只用科技股，做法同 grace_tech_bt.py。
usage: py -I grace14_bt.py <ydata2> <nasdaq_sec.json>"""
import json, os, random, statistics as st, sys
from collections import defaultdict
from multiprocessing import Pool
H = os.path.dirname(os.path.abspath(__file__))
_s = open(os.path.join(H, "semi_life_bt.py"), encoding="utf-8").read().split("YD = sys.argv[1]")[0]
_s = _s[_s.index("src = open("):]; _a = "atrp, i if newco else 9999, c / hav"; assert _s.count(_a) == 1
exec(_s.replace(_a, "atrp, i if newco else 9999, c / yav - 1, c / lav - 1, c / hav"))
YD = sys.argv[1] if len(sys.argv) > 1 else ""
POS = {1: (-5, 1), 4: (-4, 8), 3: (-3, 4), 5: (-2, 16)}   # condition -> (distance column, bit)
def gone(h, T, D): return h[-1] <= 0 and ((len(h) > 1 and h[-1] < -T and h[-2] <= 0) or (len(h) >= D and all(v <= 0 for v in h[-D:])))
def member(rows, rule, rnd):
    """rule: {condition: (T, D)}; 'rand' = keep by chance when 1 or 4 fails"""
    out, on, why, h = {}, False, defaultdict(int), {k: [] for k in POS}; q = rule.get("rand")
    for r in rows:
        for k, (c, _) in POS.items(): h[k] = (h[k] + [r[c]])[-10:]
        base = bool(r[2]) and r[6] >= 5e8; ok = base and r[4] == 127; was = on
        if not ok and on and base:
            bad = [k for k, (_, b) in POS.items() if not r[4] & b]; other = (r[4] | 1 | 8 | 4 | 16) != 127
            ok = not other and all((rnd.random() < q if q and k in (1, 4) else k in rule and not gone(h[k], *rule[k])) for k in bad)
            if not ok and not other:
                f = [k for k in bad if k not in rule or gone(h[k], *rule[k])]
                if f and set(f) <= {1, 4}: why["only 1/4 " + "+".join(map(str, sorted(f)))] += r[0] >= T0
        if was and not ok: why["all exits"] += r[0] >= T0
        on = bool(ok)
        if on: out[r[0]] = bool(~r[4] & 9)
    return out, why
T0 = 0
def main():
    global T0
    nd = json.load(open(YD + r"\INDEX_NDX.json")); dates = [r[0] for r in nd]; nc = [r[4] for r in nd]; N = len(dates)
    sec = {x["symbol"].replace("/", "."): x["sector"] for x in json.load(open(sys.argv[2], encoding="utf-8"))["data"]["rows"]}
    jobs = [(os.path.join(YD, f), f[:-5].replace("_", ":", 1), dates) for f in sorted(os.listdir(YD)) if f != "INDEX_NDX.json" and sec.get(f[:-5].split("_", 1)[1]) == "Technology"]
    with Pool(10) as p: X = [x for x in p.map(one, jobs, chunksize=4) if x[1]]
    T0 = t0 = next(i for i, d in enumerate(dates) if d >= "2018-01-02"); per = lambda i: "18-21" if dates[i] < "2022" else "22-26"
    now = {3: (.02, 3), 5: (.02, 3)}; R = {"now (3,5)": now, "+1": {**now, 1: (.02, 3)}, "+4": {**now, 4: (.02, 3)}}
    for t, d in ((.01, 3), (.02, 2), (.02, 3), (.02, 5), (.03, 3), (.03, 5), (.05, 3), (.05, 5), (9, 999)): R[f"+1+4 {t:.0%}/{d}d"] = {**now, 1: (t, d), 4: (t, d)}
    for q in (.5, .7): R[f"+1+4 random {q}"] = {**now, "rand": q}
    C = {s: {r[0]: r[1] for r in rows} for s, rows in X}; base = None; print(len(X), "stocks")
    for name, rule in R.items():
        rnd = random.Random(5); day, tol, n, back, why = defaultdict(list), defaultdict(list), defaultdict(int), defaultdict(list), defaultdict(int)
        for s, rows in X:
            m, w = member(rows, rule, rnd); c = C[s]
            for k, v in w.items(): why[k] += v
            for k in sorted(m):
                if k < t0 or k + 1 not in c: continue
                x = (c[k + 1] / c[k] - nc[k + 1] / nc[k]) * 1e4; day[k].append(x)
                if m[k]:
                    if k + 10 in c: tol[per(k)].append((c[k + 10] / c[k] - nc[k + 10] / nc[k]) * 100)
                if k + 1 not in m and k + 11 < N: n[per(k)] += 1; back[per(k)].append(any(k + q in m for q in range(2, 12)))
        P = {k: st.mean(v) for k, v in day.items()}; base = base or P; o = []
        for p in ("18-21", "22-26"):
            df = [P.get(k, 0) - base.get(k, 0) for k in range(t0, N - 1) if per(k) == p]; bl = [sum(df[z:z + 20]) for z in range(0, len(df) - 19, 20)]
            o.append(f"{p} exits {n[p]} back10 {st.mean(back[p]):.0%} bp/day {st.mean(P[k] for k in P if per(k) == p):+.2f} diff {st.mean(df):+.2f}+-{st.stdev(bl) * len(bl) ** .5 / len(df):.2f} extra days {len(tol[p])} next10 {st.mean(tol[p]) if tol[p] else 0:+.2f}%")
        print(f"{name:<18}", " | ".join(o), dict(why))
        if name in ("now (3,5)", "+1+4 2%/3d"): print("     by year", {y: round(st.mean(P[k] for k in P if dates[k][:4] == str(y)), 1) for y in range(2018, 2027)})
if __name__ == "__main__": main()
