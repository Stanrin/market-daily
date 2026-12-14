# 2026-12-14 user: 板塊 ETF table - is the 10-day or the 20-day vol-adjusted figure more accurate?
# Signal (same as tools/gauge.py etfRel): adjN = (ETF N-day % - NDX N-day %) / ETF ATR14 % (Wilder), N = 10 or 20.
# "Accurate" = does it point at what keeps beating NDX afterwards? For each day and each N, over the next H = 10 / 20 days:
#   A. top ETF (highest adjN): how often it beats NDX, average gap vs NDX; bottom ETF the same; top minus bottom
#   B. 亮眼 (adjN >= +1): how often it beats NDX afterwards, against all ETF-days
#   C. rank agreement: Spearman correlation across the 6 ETFs between adjN and the next H-day gap vs NDX (divided by ATR%)
# Data: history/etf_ohlc/*.json (TradingView daily bars 2017-09 to 2026-12-11). Every day used, so windows overlap.
# Run: py -I backtests/etf_win_bt.py history/etf_ohlc
import json, os, sys, datetime, statistics as st
D = sys.argv[1]
K = ["RSPT", "SMH", "IGV", "XLP", "XLV", "XLU"]
def load(k):
    b = json.load(open(os.path.join(D, k + ".json"), encoding="utf-8"))["bars"]
    return {datetime.datetime.fromtimestamp(t + 7200, datetime.timezone.utc).strftime("%Y-%m-%d"): (h, l, c) for t, h, l, c in zip(b["t"], b["h"], b["l"], b["c"])}
P = {k: load(k) for k in K + ["NDX"]}
days = sorted(set.intersection(*[set(v) for v in P.values()]))
C = {k: [P[k][d][2] for d in days] for k in P}
def atrp(k):
    h = [P[k][d][0] for d in days]; l = [P[k][d][1] for d in days]; c = C[k]; o = [None] * len(days); a = None
    for i in range(1, len(days)):
        tr = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
        if i < 14: a = (a or 0) + tr / 14
        else: a = (a * 13 + tr) / 14
        if i >= 14: o[i] = a / c[i] * 100
    return o
A = {k: atrp(k) for k in K}
ret = lambda k, i, n: (C[k][i] / C[k][i - n] - 1) * 100
fwd = lambda k, i, n: (C[k][i + n] / C[k][i] - 1) * 100
def spear(x, y):
    rx = {v: r for r, v in enumerate(sorted(range(len(x)), key=lambda j: x[j]))}; ry = {v: r for r, v in enumerate(sorted(range(len(y)), key=lambda j: y[j]))}
    n = len(x); return 1 - 6 * sum((rx[j] - ry[j]) ** 2 for j in range(n)) / (n * (n * n - 1))
start = days.index(next(d for d in days if d >= "2018-01-01"))
R = {}  # (N, H, year) -> lists
for i in range(start, len(days)):
    y = days[i][:4]
    for N in (10, 20):
        adj = {k: (ret(k, i, N) - ret("NDX", i, N)) / A[k][i] for k in K}
        for H in (10, 20):
            if i + H >= len(days): continue
            g = {k: fwd(k, i, H) - fwd("NDX", i, H) for k in K}
            top = max(K, key=lambda k: adj[k]); bot = min(K, key=lambda k: adj[k])
            r = R.setdefault((N, H, y), {"top": [], "bot": [], "hot": [], "all": [], "rho": []})
            r["top"].append(g[top]); r["bot"].append(g[bot]); r["all"] += [g[k] for k in K]
            r["hot"] += [g[k] for k in K if adj[k] >= 1]
            r["rho"].append(spear([adj[k] for k in K], [g[k] / A[k][i] for k in K]))
def summ(L):
    if not L: return "—"
    return f"{sum(1 for x in L if x > 0) / len(L) * 100:.0f}% / {st.mean(L):+.2f}% (n {len(L)})"
years = sorted({y for (_, _, y) in R})
for H in (10, 20):
    print(f"\n### 之後 {H} 日")
    for lab, ys in [("2018-21 揀", [y for y in years if y <= "2021"]), ("2022 至今 驗證", [y for y in years if y >= "2022"]), ("全期", years)] + [(y, [y]) for y in years]:
        line = [lab]
        for N in (10, 20):
            m = {x: sum((R[(N, H, y)][x] for y in ys if (N, H, y) in R), []) for x in ("top", "bot", "hot", "all", "rho")}
            line.append(f"{N}日: 排頭 {summ(m['top'])} | 包尾 {summ(m['bot'])} | 頭減尾 {st.mean(m['top']) - st.mean(m['bot']):+.2f}% | 亮眼 {summ(m['hot'])} | 全部 {sum(1 for x in m['all'] if x > 0) / len(m['all']) * 100:.0f}% | 排名相關 {st.mean(m['rho']):+.3f}")
        print(" || ".join(line))
