"""2026-12-22 用戶問：Liquid 都只睇資訊科技，再用大市／溫度計／板塊 ETF 決定追唔追，係咪合理啲？
(1) Liquid 強勢股：科技對其他行業；(2) 邊啲「大市環境」條件分得開 Liquid 科技強勢股之後 20 日；(3) 其他行業嘅資料有冇額外用處。
usage: py -I liquid_tech_bt.py <ydata2> <members.json> <nasdaq_sec.json> <etf_daily.csv>
限制：今日股票池同今日行業（倖存者偏差）、冇財務條件、每日重疊；冇測溫度計（冇 2018 年起逐日溫度計紀錄喺呢個程式）。"""
import csv, json, os, random, statistics as st, sys
from collections import defaultdict
Y, MF, SF, EF = sys.argv[1:5]
J = json.load(open(MF)); dates = J["dates"]; ix = {d: i for i, d in enumerate(dates)}; N = len(dates)
info = {x["symbol"].replace("/", "."): x["sector"] for x in json.load(open(SF, encoding="utf-8"))["data"]["rows"]}
sec = lambda s: info.get(s.split(":")[1], "?")
def ema(v, n):
    e, o = v[0], []
    for x in v: e += (x - e) * 2 / (n + 1); o.append(e)
    return o
L = defaultdict(list)
for s, m in J["M"].items():
    for d, t in m.items():
        if t == "L": L[ix[d]].append(s)
C, UP = {}, {}
for s in {s for v in L.values() for s in v}:
    b = [x for x in json.load(open(Y + "\\" + s.replace(":", "_") + ".json")) if x[0] in ix]; c = [x[4] for x in b]; e = ema(c, 21)
    C[s] = {ix[x[0]]: x[4] for x in b}; UP[s] = {ix[x[0]]: x[4] > y for x, y in zip(b, e)}
nc = [r[4] for r in json.load(open(Y + r"\INDEX_NDX.json"))]; ne = ema(nc, 21); sma = lambda i, n: sum(nc[i - n + 1:i + 1]) / n if i >= n - 1 else None
E = {r["date"]: r for r in csv.DictReader(open(EF))}
def ev(k, i):
    try: return float(E[dates[i]][k])
    except (KeyError, ValueError): return None
def rel(k, i, n=20, b="SPY"):
    v = [ev(k, i), ev(k, i - n), ev(b, i), ev(b, i - n)]; return None if None in v else (v[0] / v[1] - v[2] / v[3]) * 100
seen, D = {}, []
for i in range(N):
    for s in L[i]: seen[s] = i
    if dates[i] < "2018-01-02" or i + 20 >= N: continue
    r = {"y": dates[i][:4], "i": i}
    for k, f in (("T", lambda s: sec(s) == "Technology"), ("O", lambda s: sec(s) not in ("Technology", "?"))):
        g = [C[s][i + 20] / C[s][i] - 1 for s in L[i] if f(s) and i in C[s] and i + 20 in C[s]]
        r[k] = st.mean(g) * 100 if g else None; r[k + "n"] = sum(f(s) for s in L[i])
        b = [UP[s][i] for s, z in seen.items() if i - z < 20 and f(s) and i in UP[s]]; r[k + "b"] = 100 * sum(b) / len(b) if len(b) >= 5 else None
    b = [UP[s][i] for s, z in seen.items() if i - z < 20 and i in UP[s]]; r["Ab"] = 100 * sum(b) / len(b) if len(b) >= 5 else None
    r["ndx"] = (nc[i + 20] / nc[i] - 1) * 100
    r.update({f"NDX>{n}": (lambda m: None if m is None else nc[i] > m)(sma(i, n)) for n in (50, 200)}); r["NDX>E21"] = nc[i] > ne[i]
    for k in ("RSPT", "XSW", "SMH", "IGV"): x = rel(k, i); r[k] = x
    D.append(r)
P = (("18-21", lambda r: r["y"] < "2022"), ("22-26", lambda r: r["y"] >= "2022"))
def line(n, f):
    out = []
    for p, w in P:
        for lab, z in (("yes", True), ("no", False)):
            g = [r for r in D if w(r) and r["T"] is not None and f(r) is z]
            out.append(f"{lab} {st.mean(r['T'] for r in g):+.2f} vsNDX {st.mean(r['T'] - r['ndx'] for r in g):+.2f} bad {100 * sum(r['T'] < -5 for r in g) / len(g):.0f}% ({len(g)})" if len(g) >= 20 else f"{lab} -- ({len(g)})")
        out.append("||")
    print(f"{n:<22}", " | ".join(out))
print("T = Liquid tech strong, O = Liquid strong non-tech, next 20 days %; bad = days where the T average fell more than 5%")
for p, w in P + tuple((y, (lambda y: lambda r: r["y"] == y)(y)) for y in sorted({r["y"] for r in D})):
    f = lambda k: (lambda v: f"{st.mean(v):+.2f} ({len(v)})" if v else "--")([r[k] - r["ndx"] for r in D if w(r) and r[k] is not None])
    print(p, "vs NDX: T", f("T"), "O", f("O"))
print("\ncondition on the day | 2018-21 || 2022-26")
line("every day", lambda r: True)
for k in ("NDX>E21", "NDX>50", "NDX>200"): line(k, lambda r: r[k])
for k in ("RSPT", "XSW", "SMH", "IGV"):
    for th in (-2, 0, 2, 4): line(f"{k} 20d vs SPY >{th}", lambda r: None if r[k] is None else r[k] > th)
for k, n in (("Ab", "breadth all"), ("Tb", "breadth tech only"), ("Ob", "breadth non-tech")):
    for th in (40, 50, 60, 70): line(f"{n} >={th}", lambda r: None if r[k] is None else r[k] >= th)
print("\nextra use of non-tech: days split by non-tech breadth inside tech breadth >= 60")
for th in (40, 50, 60, 70): line(f"non-tech >={th}", lambda r: None if r["Tb"] is None or r["Ob"] is None or r["Tb"] < 60 else r["Ob"] >= th)
random.seed(1); print("\nrandom control: yes-minus-no gap in T for random 100-day blocks (5% to 95%)")
for p, w in P:
    X = [r for r in D if w(r) and r["T"] is not None]; g = []
    for _ in range(500):
        on = {}; [on.setdefault(r["i"] // 100, random.random() < .5) for r in X]
        a = [r["T"] for r in X if on[r["i"] // 100]]; b = [r["T"] for r in X if not on[r["i"] // 100]]
        if a and b: g.append(st.mean(a) - st.mean(b))
    g.sort(); print(p, f"{g[len(g) // 20]:+.2f} to {g[-len(g) // 20]:+.2f}")
