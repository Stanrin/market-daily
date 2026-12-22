"""2026-12-22 用戶邏輯：先睇 Liquid 有冇 group move，樂觀先去 Semi-Liquid 搵資訊科技股。
驗證：Liquid 資訊科技有 group move 嗰日，Semi-Liquid 資訊科技強勢股之後 20 日（同 60 日）跑贏 NDX 幾多，同冇 group move 嗰日比。
group move = Liquid 強勢名單入面，同一個 Nasdaq industry 有 K 隻或以上，而且 20 日升幅中位數高過 NDX G 或以上（掃 K、G）。
usage: py -I semi_tech_bt.py <ydata2> <members.json> <nasdaq_sec.json>
限制：今日股票池同今日行業分類（倖存者偏差）、冇財務條件；每日重疊，唔係獨立樣本。"""
import json, os, statistics as st, sys
from collections import defaultdict
Y, MF, SF = sys.argv[1:4]
J = json.load(open(MF)); dates = J["dates"]; ix = {d: i for i, d in enumerate(dates)}; N = len(dates)
info = {x["symbol"].replace("/", "."): (x["sector"], x["industry"]) for x in json.load(open(SF, encoding="utf-8"))["data"]["rows"]}
nc = [r[4] for r in json.load(open(Y + r"\INDEX_NDX.json"))]; t0 = next(i for i, d in enumerate(dates) if d >= "2018-01-02")
C, band = {}, defaultdict(list)
for f in os.listdir(Y):
    if f == "INDEX_NDX.json": continue
    s = f[:-5].replace("_", ":", 1); b = [x for x in json.load(open(Y + "\\" + f)) if x[0] in ix]
    C[s] = {ix[x[0]]: x[4] for x in b}
    if info.get(s.split(":")[1], ("",))[0] != "Technology": continue
    q = [x[4] * x[5] for x in b]; run = 0
    for k, x in enumerate(b):
        run += q[k] - (q[k - 30] if k >= 30 else 0)
        if k >= 200 and 2e8 <= run / 30 < 5e8 and x[4] >= 10: band[ix[x[0]]].append(s)
L, S = defaultdict(list), defaultdict(list)
for s, m in J["M"].items():
    for d, t in m.items(): (S if t == "S" else L)[ix[d]].append(s)
sec = lambda s: info.get(s.split(":")[1], ("?", "?"))
ex = lambda s, i, h: (C[s][i + h] / C[s][i] - nc[i + h] / nc[i]) * 100 if i in C[s] and i + h in C[s] else None
def avg(l, i, h):
    v = [x for x in (ex(s, i, h) for s in l) if x is not None]; return st.mean(v) if v else None
def groups(i):
    g = defaultdict(list)
    for s in L[i]:
        if sec(s)[0] == "Technology" and i - 20 in C[s]: g[sec(s)[1]].append((C[s][i] / C[s][i - 20] - nc[i] / nc[i - 20]) * 100)
    return [(len(v), st.median(v)) for v in g.values()]
D = []
for i in range(t0, N - 20):
    T = [s for s in S[i] if sec(s)[0] == "Technology"]; O = [s for s in S[i] if sec(s)[0] not in ("Technology", "?")]; LT = [s for s in L[i] if sec(s)[0] == "Technology"]
    r = dict(i=i, y=dates[i][:4], g=groups(i), n=len(T))
    for h in (20, 60):
        if i + h < N:
            for k, l in (("T", T), ("O", O), ("L", LT), ("R", [s for s in band[i] if s not in set(T)])): r[k, h] = avg(l, i, h)
    D.append(r)
def show(name, rows, ks=("T", "R", "O", "L"), h=20):
    o = []
    for k in ks:
        v = [r[k, h] for r in rows if r.get((k, h)) is not None]; o.append(f"{k} {st.mean(v):+.2f} (win {100 * sum(x > 0 for x in v) / len(v):.0f}%, {len(v)})" if len(v) >= 20 else f"{k} --")
    print(f"{name:<26}", " | ".join(o))
P = {"18-21": lambda r: r["y"] < "2022", "22-26": lambda r: r["y"] >= "2022"}
print("T = Semi tech strong, R = Semi-size tech not on the list (random pick), O = Semi strong non-tech, L = Liquid tech strong; % vs NDX, daily average")
for h in (20, 60):
    print(f"\n== next {h} days, every day")
    for p, f in P.items(): show(p, [r for r in D if f(r)], h=h)
    for K in (2, 3, 4):
        for G in (0, 5, 10, 15):
            hit = lambda r: any(n >= K and m >= G for n, m in r["g"])
            for p, f in P.items():
                a = [r for r in D if f(r) and hit(r)]; b = [r for r in D if f(r) and not hit(r)]
                va, vb = ([r["T", h] for r in x if r.get(("T", h)) is not None] for x in (a, b))
                ra, rb = ([r["R", h] for r in x if r.get(("R", h)) is not None] for x in (a, b)); la, lb = ([r["L", h] for r in x if r.get(("L", h)) is not None] for x in (a, b))
                m = lambda v: f"{st.mean(v):+.2f}" if len(v) >= 20 else "--"
                print(f"K>={K} G>={G:<3}{p} days {len(va)}/{len(vb)}  T yes {m(va)} no {m(vb)} | R yes {m(ra)} no {m(rb)} | L yes {m(la)} no {m(lb)}")
print("\n== by year, next 20 days, K>=3 G>=10 (page-like)")
for y in sorted({r["y"] for r in D}):
    hit = lambda r: any(n >= 3 and m >= 10 for n, m in r["g"]); Z = [r for r in D if r["y"] == y]
    f = lambda k, w: (lambda v: f"{st.mean(v):+.2f} ({len(v)})" if len(v) >= 5 else "--")([r[k, 20] for r in Z if hit(r) == w and r.get((k, 20)) is not None])
    print(y, "T yes", f("T", True), "no", f("T", False), "| O yes", f("O", True), "no", f("O", False), "| L yes", f("L", True), "| list size", st.median(r["n"] for r in Z))
