"""2026-12-22 Semi-Liquid 連榜股：幾多日先算連榜、幾時見頂、跌出之後點（同 Liquid 用同一個程式比）。
名單每日由價量重建（lab_prep.one 嘅條件，加入回調寬限），成交額 2–5 億 = Semi，>= 5 億 = Liquid。
usage: py -I semi_life_bt.py <ydata2> <out json>   限制：今日股票池（倖存者偏差）、冇市值／營收／EPS／FCF。"""
import json, os, random, statistics as st, sys
from collections import defaultdict
from multiprocessing import Pool
H = os.path.dirname(os.path.abspath(__file__))
src = open(H + r"\lab_prep.py", encoding="utf-8").read().split("def bars(p)")[0]
def sub(a, b):
    global src
    assert src.count(a) == 1, a; src = src.replace(a, b)
sub("base = turn >= 5e8 and", "base = turn >= 2e8 and c >= 10 and")
sub("c > e21[i], turn >= 5e8,", "c > e21[i], turn,")
sub("atrp, i if newco else 9999)", "atrp, i if newco else 9999, c / hav - 1, c / e9[i] - 1, c / H[hi[i]] - 1)")
exec(src)
YD = sys.argv[1] if len(sys.argv) > 1 else ""
SS, WS = (3, 5, 7, 10, 15, 20), (20, 40, 60)

def member(rows):
    """{date index: tier} using entry = all 7 conditions, stay = 3 and 5 may fail up to 2% and not 3 days in a row"""
    out, on, hist = {}, False, []
    for r in rows:
        hist.append((r[-3], r[-2])); hist = hist[-3:]
        ok = r[2] and r[4] == 127
        if not ok and on and r[2] and (r[4] | 0b10100) == 127:
            ok = all(not (x[-1] <= -0.02 or (len(x) == 3 and all(v <= 0 for v in x))) for x in ([h[0] for h in hist], [h[1] for h in hist]))
        on = bool(ok)
        if on: out[r[0]] = "S" if r[6] < 5e8 else "L"
    return out

def main():
    nd = json.load(open(YD + r"\INDEX_NDX.json")); dates = [r[0] for r in nd]; nc = [r[4] for r in nd]; N = len(dates)
    jobs = [(os.path.join(YD, f), f[:-5].replace("_", ":", 1), dates) for f in sorted(os.listdir(YD)) if f != "INDEX_NDX.json"]
    with Pool(10) as p: res = [x for x in p.map(one, jobs, chunksize=8) if x[1]]
    C, M = {}, {}
    for s, rows in res:
        C[s] = {r[0]: r[1] for r in rows}; M[s] = member(rows)
    json.dump({"dates": dates, "M": {s: {dates[i]: t for i, t in m.items()} for s, m in M.items() if m}}, open(sys.argv[2] + ".members.json", "w"))
    t0 = next(i for i, d in enumerate(dates) if d >= "2018-01-02")
    fwd = lambda s, i, h: C[s][i + h] / C[s][i] - nc[i + h] / nc[i] if i + h in C[s] and i in C[s] else None
    day = defaultdict(list)
    for s, m in M.items():
        for i, t in m.items():
            if i >= t0: day[i, t].append(s)
    sz = defaultdict(list)
    for i in range(t0, N):
        for t in "SL": sz[t, dates[i][:4]].append(len(day.get((i, t), [])))
    print("list size median/year", {t: {y: st.median(v) for (u, y), v in sz.items() if u == t} for t in "SL"})
    base = {k: st.mean(v) for k, v in ((k, [x for x in (fwd(s, k[0], 20) for s in l) if x is not None]) for k, l in day.items()) if v}
    eps = []
    for s, m in M.items():
        ks = sorted(m); a = 0
        while a < len(ks):
            b = a
            while b + 1 < len(ks) and ks[b + 1] == ks[b] + 1 and m[ks[b + 1]] == m[ks[a]]: b += 1
            i0, i1 = ks[a], ks[b]
            nxt = m.get(i1 + 1)
            if i0 >= t0: eps.append(dict(s=s, t=m[i0], i0=i0, i1=i1, n=b - a + 1, end="open" if i1 == N - 1 else "move" if nxt else "drop", frm=m.get(i0 - 1)))
            a = b + 1
    yr = lambda i: dates[i][:4]; per = lambda i: "18-21" if dates[i] < "2022" else "22-26"
    md = lambda x: round(st.median(x), 2) if x else None; mn = lambda x: round(st.mean(x) * 100, 2) if x else None
    out = {}
    print("\nA. runs of 10+ days that ended by dropping off (page definition)")
    for t in "SL":
        for P in ("18-21", "22-26", "last 125"):
            for S in (5, 10):
                E = [e for e in eps if e["t"] == t and e["end"] == "drop" and e["n"] >= S and (per(e["i0"]) == P if P != "last 125" else e["i0"] >= N - 125)]
                pk, mg, eg, fs, a20 = [], [], [], [], []
                for e in E:
                    c = C[e["s"]]; seg = [c[k] for k in range(e["i0"], e["i1"] + 1)]; x = c.get(e["i1"] + 1)
                    if x is None: continue
                    pk.append(seg.index(max(seg)) + 1); mg.append((max(seg) / seg[0] - 1) * 100); eg.append((x / seg[0] - 1) * 100); fs.append((x / seg[S - 1] - 1) * 100)
                    if e["i1"] + 21 in c: a20.append((c[e["i1"] + 21] / x - 1) * 100)
                print(t, P, f"S={S}", "n", len(pk), "days", md([e["n"] for e in E]), "peakDay", md(pk), "peak by day10", round(sum(v <= 10 for v in pk) / max(1, len(pk)) * 100), "maxGain", md(mg), "endGain", md(eg), f"from day{S}", md(fs), "up%", round(sum(v > 0 for v in fs) / max(1, len(fs)) * 100), "after20", md(a20))
    print("\nB. day of the highest close in the 60 trading days from the first day on the list (no look at how long it stayed)")
    for t in "SL":
        for y in ["18-21", "22-26"] + [str(v) for v in range(2018, 2027)]:
            v = []
            for e in eps:
                if e["t"] != t or e["frm"] or (per(e["i0"]) != y and yr(e["i0"]) != y): continue
                c = C[e["s"]]; seg = [c.get(e["i0"] + k) for k in range(60)]
                if None in seg: continue
                v.append(seg.index(max(seg)) + 1)
            if v: print(t, y, "n", len(v), "median", md(v), "within 10 days", round(sum(x <= 10 for x in v) / len(v) * 100), "% in the last 10 days", round(sum(x > 50 for x in v) / len(v) * 100), "%")
    print("\nC. on the day a run reaches day S: next 20 days minus NDX, minus the whole list that day, minus random list names; left before S+10; still higher")
    rnd = random.Random(7)
    for t in "SL":
        for S in SS:
            for P in ("18-21", "22-26"):
                ex, rel, rc, up, left, by = [], [], [], [], [], defaultdict(list)
                for e in eps:
                    i = e["i0"] + S - 1
                    if e["t"] != t or e["n"] < S or per(i) != P: continue
                    f = fwd(e["s"], i, 20)
                    if f is None: continue
                    ex.append(f); rel.append(f - base[i, t]); by[yr(i)].append(f - base[i, t]); g = fwd(rnd.choice(day[i, t]), i, 20)
                    if g is not None: rc.append(g - base[i, t])
                    if e["end"] == "drop" and e["i1"] + 1 in C[e["s"]]: up.append(C[e["s"]][e["i1"] + 1] > C[e["s"]][i])
                    left.append(e["n"] >= S + 5)
                print(t, f"S={S}", P, "n", len(ex), "vsNDX", mn(ex), "vsList", mn(rel), "random", mn(rc), "up from S to drop %", round(st.mean(up) * 100), "stays 5 more %", round(st.mean(left) * 100), {y: mn(v) for y, v in sorted(by.items())})
    print("\nD. after a run of S+ days dropped off: back on a list within W days, 20 days later minus NDX, falls under its drop close by 10%+ in 20 days")
    for t in "SL":
        for lo, hi in ((1, 2), (3, 4), (5, 9), (5, 999), (7, 999), (10, 999), (15, 999), (20, 999)):
            for P in ("18-21", "22-26"):
                bk, ex, dn, by = defaultdict(list), [], [], defaultdict(list)
                for e in eps:
                    i = e["i1"] + 1
                    if e["t"] != t or e["end"] != "drop" or not lo <= e["n"] <= hi or per(i) != P or i + 60 >= N or i not in C[e["s"]]: continue
                    b = next((k for k in range(1, 61) if i + k in M[e["s"]]), 99)
                    for W in WS: bk[W].append(b <= W)
                    by[yr(i)].append(b <= 40)
                    f = fwd(e["s"], i, 20)
                    if f is not None: ex.append(f)
                    q = [C[e["s"]].get(i + k) for k in range(1, 21)]; q = [x for x in q if x]
                    dn.append(bool(q) and min(q) < C[e["s"]][i] * 0.9)
                if ex: print(t, f"{lo}-{hi} days", P, "n", len(ex), "back%", {W: round(st.mean(v) * 100) for W, v in bk.items()}, "vsNDX", mn(ex), "fell10% %", round(st.mean(dn) * 100), "back40 by year", {y: round(st.mean(v) * 100) for y, v in sorted(by.items())})
    mv = [e for e in eps if e["t"] == "S" and e["n"] >= 5]
    print("\nSemi runs of 5+ days:", len(mv), "ended by moving up to Liquid %", round(sum(e["end"] == "move" for e in mv) / len(mv) * 100))

if __name__ == "__main__": main()
