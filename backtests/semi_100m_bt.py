"""2026-12-22 Semi-Liquid 成交額門檻由 2 億改返 1 億（只收資訊科技之後股票太少）：1–2 億呢批科技強勢股同 2–5 億比點？
名單重建同 semi_life_bt.py 一樣，只係門檻降到 1 億。限制：價格庫只有今日成交額 1.2 億以上嘅股票（1–1.2 億冇），今日行業分類，冇財務條件。
usage: py -I semi_100m_bt.py <ydata2> <out json> <nasdaq_sec.json> <it_names.json> <base data.json>"""
import json, os, random, statistics as st, sys
from collections import defaultdict
from multiprocessing import Pool
H = os.path.dirname(os.path.abspath(__file__))
_m = open(H + r"\semi_life_bt.py", encoding="utf-8-sig").read()
_m = _m[:_m.index("def main():")].replace("base = turn >= 2e8 and", "base = turn >= TH and").replace('"S" if r[6] < 5e8 else "L"', '"A" if r[6] < 2e8 else "S" if r[6] < 5e8 else "L"').replace("exec(src)", 'src = src.replace("TH and", "1e8 and"); exec(src)')
exec(_m)
def main():
    YD, OUT, SF, IT, BASE = sys.argv[1:6]
    nd = json.load(open(YD + r"\INDEX_NDX.json")); dates = [r[0] for r in nd]; nc = [r[4] for r in nd]; N = len(dates)
    jobs = [(os.path.join(YD, f), f[:-5].replace("_", ":", 1), dates) for f in sorted(os.listdir(YD)) if f != "INDEX_NDX.json"]
    with Pool(10) as p: res = [x for x in p.map(one, jobs, chunksize=8) if x[1]]
    info = {x["symbol"].replace("/", "."): x["sector"] for x in json.load(open(SF, encoding="utf-8"))["data"]["rows"]}
    I = json.load(open(IT, encoding="utf-8")); mp = {**{k: True for k in I["it"]}, **{k: False for k in I["other"]}}
    sec = json.load(open(BASE, encoding="utf-8"))["smallCap"]["sectors"]; mp.update({k: v == "資訊科技" for k, v in sec.items() if k not in mp})
    it = lambda s: mp.get(s, info.get(s.split(":")[1]) == "Technology")
    C, M = {}, {}
    for s, rows in res: C[s] = {r[0]: r[1] for r in rows}; M[s] = member(rows)
    json.dump({dates[i]: sorted((s, M[s][i]) for s in M if i in M[s] and it(s)) for i in range(N - 90, N)}, open(OUT, "w"))
    t0 = next(i for i, d in enumerate(dates) if d >= "2018-01-02"); day = defaultdict(list)
    for s, m in M.items():
        for i, t in m.items():
            if i >= t0: day[i, t, it(s)].append(s)
    P = [("18-21", lambda y: y < "2022"), ("22-26", lambda y: y >= "2022")]; YR = [str(y) for y in range(2018, 2027)]
    f = lambda s, i, h: (C[s][i + h] / C[s][i] - nc[i + h] / nc[i]) * 100 if i + h < N and i + h in C[s] else None
    def D(tiers, tech, h):
        o = {}
        for i in range(t0, N):
            v = [x for t in tiers for s in day.get((i, t, tech), []) if (x := f(s, i, h)) is not None]
            if v: o[i] = st.mean(v)
        return o
    for lab, t, k in (("IT 1-2", "A", True), ("IT 2-5", "S", True), ("IT 1-5 (new Semi)", "AS", True), ("IT 5+", "L", True), ("non-IT 1-2", "A", False)):
        o = []
        for h in (20, 60):
            d = D(t, k, h); o += [f"{h}d {p} {st.mean(v):+.2f} ({len(v)}d)" for p, w in P if (v := [x for i, x in d.items() if w(dates[i])])]
        d = D(t, k, 20); print(lab, round(sum(len(day.get((i, x, k), [])) for i in range(t0, N) for x in t) / (N - t0), 1), "/day |", " | ".join(o), {y: round(st.mean(v), 1) for y in YR if (v := [x for i, x in d.items() if dates[i][:4] == y])})
    random.seed(5); R = {p: [] for p, _ in P}   # 隨機對照：同一日喺 1–5 億科技強勢股入面隨機抽同樣隻數
    pool = {i: [x for t in "AS" for s in day.get((i, t, True), []) if (x := f(s, i, 20)) is not None] for i in range(t0, N)}; n = {i: len([s for s in day.get((i, "A", True), []) if f(s, i, 20) is not None]) for i in pool}
    for _ in range(200):
        d = {i: st.mean(random.sample(pool[i], n[i])) for i in pool if n[i]}
        for p, w in P: R[p].append(st.mean(x for i, x in d.items() if w(dates[i])))
    print("random", {p: f"{sorted(v)[10]:+.2f} to {sorted(v)[-11]:+.2f}" for p, v in R.items()})
if __name__ == "__main__": main()
