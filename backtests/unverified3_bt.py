"""2026-12-20 用戶要求：驗證三樣未回測過嘅嘢。
(3) 突破跟進：近 20 日創 52 週新高嘅股，有幾多仲喺強勢股名單（守住比率）；良好 >=70%、尚可 50-70%、轉差 <50%，連續 2 日先轉評語。
(6) 派發日：QQQ 收市跌 >=0.2% 兼成交量高過前一日，數 25 日內；之後收市高過嗰日 5% 就剔走。
(8) 高 beta 領導股先跌：5 隻領導股入面 beta60 最高 2 隻收穿 EMA21、其餘仲企穩 = 風險胃口收縮。
結果睇 QQQ 之後 20 日：最大跌幅 >5% 嘅機率、20 日回報。揀門檻 2018–21（名單由 2020 先有），驗證 2022 至今，逐年列。
資料：CHURN PIT（tool-results 入面嘅 Pine 結果，只有收市價，名單 = 當日按現行規則重建）、regime_data/QQQ.json（有成交量）。
限制：股票池係今日回看（倖存者偏差）；Liquid 冇 PIT，用「之前 120 日入過名單」代替；領導股用名單內 20 日升幅頭 5 隻代替。
用法：py -I unverified3_bt.py <tool-results 資料夾>
"""
import sys, os, json, math, statistics as st, datetime as dt
B = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, B)
from churn_bt import load
uni = json.load(open(os.path.join(B, "churn_universe.json"), encoding="utf-8"))
q, qd, mem, close, seen = load(sys.argv[1], os.path.join(B, "regime_data", "QQQ.json"), uni)
n = len(qd); Q = [q[d] for d in qd]
j = json.load(open(os.path.join(B, "regime_data", "QQQ.json"), encoding="utf-8"))["bars"]
V = {dt.datetime.fromtimestamp(t, dt.timezone.utc).date(): v for t, v in zip(j["t"], j["v"])}
QV = [V.get(d) for d in qd]
H = 20
fdd = lambda i: min(Q[i + 1:i + H + 1]) / Q[i] - 1
fret = lambda i: Q[i + H] / Q[i] - 1
P1 = lambda d: d.year < 2022
P2 = lambda d: d.year >= 2022
def summ(ix):
    if len(ix) < 20: return f"n={len(ix)}（太少）"
    return f"n={len(ix)} 跌>5% {sum(fdd(i) < -.05 for i in ix) / len(ix) * 100:.0f}% 20日回報 {st.mean(map(fret, ix)) * 100:+.1f}%"
def byyear(groups):
    out = []
    for y in range(2018, 2027):
        cells = []
        for name, ix in groups:
            v = [i for i in ix if qd[i].year == y]
            cells.append(f"{name} {sum(fdd(i) < -.05 for i in v) / len(v) * 100:.0f}%({len(v)})" if len(v) >= 10 else f"{name} -")
        out.append(f"  {y}: " + " ".join(cells))
    return "\n".join(out)
idx = list(range(60, n - H))
base = lambda fp: [i for i in idx if fp(qd[i])]
print(f"{qd[0]}..{qd[-1]}；基準 QQQ 任何一日：2018–21 {summ(base(P1))} | 2022– {summ(base(P2))}")

# 每隻股對齊 qd
S = {s: [close[s].get(d) for d in qd] for s in close}
M = {s: [bool(mem.get(s, {}).get(d)) for d in qd] for s in close}
def ema(xs, p=21):
    k, e, o = 2 / (p + 1), None, []
    for x in xs:
        if x is None: o.append(None); continue
        e = x if e is None else x * k + e * (1 - k); o.append(e)
    return o
E21 = {s: ema(v) for s, v in S.items()}

ONLY8 = len(sys.argv) > 2 and sys.argv[2] == "8"
# ---------- (3) 突破跟進 ----------
if not ONLY8: print("\n# (3) 突破跟進")
ratio = [None] * n
for i in (range(0) if ONLY8 else range(260, n)):
    rh = hold = 0
    for s, c in S.items():
        if c[i] is None or not any(M[s][max(0, i - 120):i + 1]): continue
        w = [x for x in c[i - 251:i + 1] if x is not None]
        if len(w) < 200: continue
        hi = max(w); k = max(t for t in range(i - 251, i + 1) if c[t] == hi)
        if i - k <= 20:
            rh += 1; hold += M[s][i]
    ratio[i] = hold / rh if rh >= 5 else None
def verdict(lo, hi):
    v, cur, prev = [None] * n, None, None
    for i in range(n):
        r = ratio[i]
        b = None if r is None else 2 if r >= hi else 1 if r >= lo else 0
        if b is not None and b == prev and b != cur: cur = b
        if cur is None and b is not None: cur = b
        prev = b; v[i] = cur if r is not None else None
    return v
for lo, hi in (() if ONLY8 else ((0.5, 0.7), (0.4, 0.6), (0.6, 0.8), (0.3, 0.5))):
    v = verdict(lo, hi); tag = "（現行）" if (lo, hi) == (0.5, 0.7) else ""
    print(f"\n門檻 尚可 {lo:.0%} / 良好 {hi:.0%}{tag}")
    for p, fp in (("2020–21", P1), ("2022–", P2)):
        g = {b: [i for i in idx if fp(qd[i]) and v[i] == b] for b in (2, 1, 0)}
        print(f"  {p}: 良好 {summ(g[2])} | 尚可 {summ(g[1])} | 轉差 {summ(g[0])}")
    if tag: print(byyear([(nm, [i for i in idx if v[i] == b]) for nm, b in (("良好", 2), ("尚可", 1), ("轉差", 0))]))

# ---------- (6) 派發日 ----------
print("\n# (6) 派發日（QQQ）")
dist = [False] * n
for i in range(1, n):
    if QV[i] and QV[i - 1] and Q[i] / Q[i - 1] - 1 <= -0.002 and QV[i] > QV[i - 1]: dist[i] = True
cnt = [0] * n
for i in range(25, n):
    c = 0
    for k in range(i - 24, i + 1):
        if dist[k] and max(Q[k:i + 1]) < Q[k] * 1.05: c += 1
    cnt[i] = c
for p, fp in (() if ONLY8 else (("2018–21", P1), ("2022–", P2))):
    cells = []
    for lo, hi in ((0, 2), (3, 4), (5, 6), (7, 99)):
        cells.append(f"{lo}-{hi if hi < 99 else '+'} 日：{summ([i for i in idx if fp(qd[i]) and lo <= cnt[i] <= hi])}")
    print(f"  {p}: " + " | ".join(cells))
for th in (() if ONLY8 else (4, 5, 6, 7)):
    print(f"  門檻 >= {th}：" + " | ".join(f"{p} 有 {summ([i for i in idx if fp(qd[i]) and cnt[i] >= th])} vs 冇 {summ([i for i in idx if fp(qd[i]) and cnt[i] < th])}" for p, fp in (("2018–21", P1), ("2022–", P2))))
if not ONLY8: print(byyear([(">=5",[i for i in idx if cnt[i] >= 5]), ("<5", [i for i in idx if cnt[i] < 5])]))

# ---------- (8) 高 beta 領導股先跌 ----------
print("\n# (8) 高 beta 領導股先跌")
qr = [None] + [Q[i] / Q[i - 1] - 1 for i in range(1, n)]
def beta(s, i):
    c = S[s]; xs, ys = [], []
    for t in range(i - 59, i + 1):
        if c[t] is None or c[t - 1] is None: continue
        xs.append(qr[t]); ys.append(c[t] / c[t - 1] - 1)
    if len(xs) < 50: return None
    mx, my = st.mean(xs), st.mean(ys)
    vx = sum((x - mx) ** 2 for x in xs)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / vx if vx else None
sigA, sigB, sigC, have = [False] * n, [False] * n, [False] * n, [False] * n
for i in range(260, n):
    # 名單本身要求企喺線上，當日成員好少跌穿 EMA21；改用「近 10 日入過名單」嘅股做領導股池，先睇到佢哋跌穿
    mbr = [s for s in S if any(M[s][i - 9:i + 1]) and S[s][i] is not None and S[s][i - 20] and E21[s][i]]
    if len(mbr) < 5: continue
    L = sorted(mbr, key=lambda s: S[s][i] / S[s][i - 20], reverse=True)[:5]
    bl = [(beta(s, i), s) for s in L]
    if any(b is None for b, _ in bl): continue
    bl.sort(reverse=True); hb = [s for _, s in bl[:2]]; lb = [s for _, s in bl[2:]]
    below = lambda s: S[s][i] < E21[s][i]
    have[i] = True
    nb = sum(map(below, L))
    sigA[i] = all(map(below, hb)) and sum(map(below, lb)) <= 1
    sigB[i] = nb >= 2
    sigC[i] = sum(map(below, lb)) >= 2 and not any(map(below, hb))
for p, fp in (("2020–21", P1), ("2022–", P2)):
    h = [i for i in idx if fp(qd[i]) and have[i]]
    print(f"  {p}: 有領導股日子 {summ(h)}")
    print(f"     高 beta 2 隻先跌、低 beta 企穩 {summ([i for i in h if sigA[i]])}")
    print(f"     5 隻有 >=2 隻跌穿（淨數） {summ([i for i in h if sigB[i]])}")
    print(f"     低 beta 跌、高 beta 企穩（對照） {summ([i for i in h if sigC[i]])}")
    print(f"     冇訊號 {summ([i for i in h if not sigB[i]])}")
print(byyear([("高beta先跌", [i for i in idx if sigA[i]]), ("淨數>=2", [i for i in idx if sigB[i]]), ("冇", [i for i in idx if have[i] and not sigB[i]])]))
