"""2026-12-22 用戶問：只收 GICS 資訊科技，會唔會錯過 META／AMZN／GEV／HOOD 呢類泛科技主線或者其他成長股線？
每日強勢股沿用 semi_life_bt.py 重建嘅名單（成交額 >= 5 億 = Liquid）。結果 = 之後 20／60 日升跌減 NDX，每日先平均，再取所有日子平均。
客觀規則（當日已知）：之前 120 日同 NDX 嘅相關、同 SMH 嘅相關、60 日升幅贏 NDX。揀數 2018–21，驗證 2022 起。
usage: py -I broad_tech_bt.py <ydata2> <members.json> <nasdaq_sec.json> <it_names.json>"""
import json, os, random, statistics as st, sys
from collections import defaultdict
Y, MF, SF, IT = sys.argv[1:5]
J = json.load(open(MF)); dates = J["dates"]; ix = {d: i for i, d in enumerate(dates)}; N = len(dates)
info = {x["symbol"].replace("/", "."): x for x in json.load(open(SF, encoding="utf-8"))["data"]["rows"]}
raw = json.load(open(IT, encoding="utf-8")); itm = {**{k.split(":")[1]: True for k in raw["it"]}, **{k.split(":")[1]: False for k in raw["other"]}}   # 真正 GICS 行業（人手分）
isit = lambda s: itm.get(s.split(":")[1], False)
MAG = {"META", "AMZN", "GOOGL", "TSLA"}
WIDE = {t for t, v in itm.items() if not v and info.get(t, {}).get("sector") == "Technology"}   # GICS 唔係科技、但 Nasdaq 分類當科技 = 客觀嘅「泛科技」
def load(s):
    p = os.path.join(Y, s.replace(":", "_") + ".json"); return {ix[r[0]]: r[4] for r in json.load(open(p)) if r[0] in ix} if os.path.exists(p) else {}
nc = load("INDEX:NDX"); smh = load("NASDAQ:SMH") or load("AMEX:SMH")
def ret(c): return {i: c[i] / c[i - 1] - 1 for i in c if i - 1 in c}
rn = ret(nc)
def corr(rs, i, rb, n=120):
    p = [(rs[k], rb[k]) for k in range(i - n + 1, i + 1) if k in rs and k in rb]
    if len(p) < 100: return None
    a, b = zip(*p); ma, mb = sum(a) / len(a), sum(b) / len(b); sa = sum((x - ma) ** 2 for x in a); sb = sum((x - mb) ** 2 for x in b)
    return sum((x - ma) * (y - mb) for x, y in p) / (sa * sb) ** .5 if sa and sb else None
t0 = ix[next(d for d in dates if d >= "2018-01-02")]; R = []; nm = {}
for s, m in J["M"].items():
    c = load(s); rs = ret(c); it = isit(s)
    for d, t in m.items():
        i = ix[d]
        if i < t0 or i not in c: continue
        f = {h: (c[i + h] / c[i] - nc[i + h] / nc[i]) * 100 if i + h in c and i + h in nc else None for h in (20, 60)}
        R.append(dict(s=s.split(":")[1], i=i, t=t, it=it, f=f, cn=None if it else corr(rs, i, rn), rs60=(c[i] / c[i - 60] - nc[i] / nc[i - 60]) * 100 if i - 60 in c else None))
P = [("18-21", lambda y: y < "2022"), ("22-26", lambda y: y >= "2022")]
YR = sorted({dates[r["i"]][:4] for r in R})
def daily(X, h=20):
    g = defaultdict(list)
    for r in X:
        if r["f"][h] is not None: g[r["i"]].append(r["f"][h])
    return {i: st.mean(v) for i, v in g.items()}
def show(lab, X, yr=False):
    out = []
    for h in (20, 60):
        d = daily(X, h)
        for p, w in P:
            v = [x for i, x in d.items() if w(dates[i][:4])]; out.append(f"{h}d {p} {st.mean(v):+.2f} ({len(v)}d)" if len(v) >= 20 else f"{h}d {p} --")
    n = len(X) / (N - t0); print(f"{lab:<30} {n:5.1f}/day |", " | ".join(out))
    if yr:
        d = daily(X); print(" " * 20, {y: round(st.mean(v), 1) for y in YR if (v := [x for i, x in d.items() if dates[i][:4] == y])})
L = [r for r in R if r["t"] == "L"]; T = [r for r in L if r["it"]]; O = [r for r in L if not r["it"]]
print("it_names", len(itm), "rows", len(R)); show("IT", T, True); show("non-IT (remove the condition)", O, True); show("IT + non-IT", L)
print("WIDE", len(WIDE), sorted(WIDE & {r["s"] for r in L}))
show("WIDE (Nasdaq says tech)", [r for r in O if r["s"] in WIDE], True); show("WIDE without Mag 7", [r for r in O if r["s"] in WIDE - MAG], True)
show("non-IT, neither WIDE nor Mag 7", [r for r in O if r["s"] not in WIDE | MAG], True); show("IT + WIDE", [r for r in L if r["it"] or r["s"] in WIDE], True)
show("Semi-Liquid IT", [r for r in R if r["t"] == "S" and r["it"]]); show("Semi-Liquid WIDE", [r for r in R if r["t"] == "S" and r["s"] in WIDE], True)
for th in (.3, .4, .5, .6, .7): show(f"non-IT corr NDX >= {th}", [r for r in O if r["cn"] is not None and r["cn"] >= th], th in (.5, .6))
for th in (0, 10, 20, 30, 50): show(f"non-IT 60d vs NDX >= {th}", [r for r in O if r["rs60"] is not None and r["rs60"] >= th], th in (20, 30))
for th in (0, 10, 20, 30, 50): show(f"IT 60d vs NDX >= {th}", [r for r in T if r["rs60"] is not None and r["rs60"] >= th])
for a in (.4, .5):
    for b in (10, 20, 30): show(f"non-IT corr>={a} rs60>={b}", [r for r in O if r["cn"] is not None and r["cn"] >= a and r["rs60"] is not None and r["rs60"] >= b])
random.seed(3); by = defaultdict(list)
for r in O: by[r["i"]].append(r)
for lab, f in (("WIDE", lambda r: r["s"] in WIDE), ("corr>=.5", lambda r: r["cn"] is not None and r["cn"] >= .5), ("rs60>=20", lambda r: r["rs60"] is not None and r["rs60"] >= 20)):
    res = {p: [] for p, _ in P}
    for _ in range(200):
        X = []
        for i, l in by.items():
            k = sum(map(f, l))
            if k: X += random.sample(l, k)
        d = daily(X)
        for p, w in P: res[p].append(st.mean(x for i, x in d.items() if w(dates[i][:4])))
    print("random same count,", lab, {p: f"{sorted(v)[10]:+.2f} to {sorted(v)[-11]:+.2f}" for p, v in res.items()})
print("\nnames the user gave, and other widely followed non-IT growth names (picked with hindsight)")
for g in (["META", "AMZN", "GEV", "HOOD"], ["GOOGL", "TSLA", "NFLX", "VRT", "RDDT", "SPOT", "UBER", "COIN", "CEG", "VST", "RKLB", "AXON", "LLY", "RBLX", "DASH", "CVNA"]):
    for t in g:
        X = [r for r in R if r["s"] == t]; v = [r["f"][20] for r in X if r["f"][20] is not None]
        print(t, "IT" if any(r["it"] for r in X) else "", "days", len(X), "by year", {y: k for y in YR if (k := sum(dates[r["i"]][:4] == y for r in X))}, "20d vs NDX", round(st.mean(v), 1) if v else None)
    show("group, all", [r for r in R if r["s"] in g], True)
last = N - 1
for t in "LS": print("\non the rebuilt list", dates[last], t, "non-IT:", [(r["s"], info.get(r["s"], {}).get("sector"), round(r["rs60"] or 0)) for r in sorted(R, key=lambda r: -(r["rs60"] or 0)) if r["i"] == last and r["t"] == t and not r["it"]])
print("IT L", [r["s"] for r in R if r["i"] == last and r["t"] == "L" and r["it"]])
X = [r for r in O if r["s"] in WIDE and r["f"][60] is not None and dates[r["i"]] >= "2022"]; by = defaultdict(list); [by[r["s"]].append(r["f"][60]) for r in X]
print("WIDE 2022+, 60d by name", sorted(((k, len(v), round(st.mean(v))) for k, v in by.items() if len(v) >= 40), key=lambda x: -x[1] * x[2]))
for drop in (1, 2, 3, 5):
    top = {k for k, v in sorted(by.items(), key=lambda kv: -sum(kv[1]))[:drop]}; show(f"WIDE without its top {drop} names", [r for r in O if r["s"] in WIDE - top])
print("IT share of Liquid strong names by year", {y: round(100 * sum(dates[r["i"]][:4] == y for r in T) / max(1, sum(dates[r["i"]][:4] == y for r in L))) for y in YR})
