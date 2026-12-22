import json, sys, math, random, bisect, csv, statistics as st
# 2026-12-22 (user): check and improve the Mega 8 composite score with the same methods as the gauge check
# (unseen years, random shifts, remove each part, threshold sweep, equal-volatility comparison, block bootstrap).
# Score = page magScore: MA position 40 + distance from 52W high 20 + 1 month vs QQQ (NDX here) 20 + RSI 20, group average.
# usage: mega8_bt.py mega8.json etf_daily.csv
random.seed(7)
RAW = json.load(open(sys.argv[1])); cl = lambda x, a, b: max(a, min(b, x))
NOW = ["AAPL", "MSFT", "NVDA", "AMZN", "META", "GOOG", "TSLA"]        # today's names, chosen with hindsight
OLD = ["AAPL", "MSFT", "GOOG", "CSCO", "INTC", "ORCL", "QCOM", "IBM"]  # biggest tech names already in 2008, no hindsight
def ema(x, p):
    e, o = None, []
    for v in x: e = v if e is None else v * 2 / (p + 1) + e * (p - 1) / (p + 1); o.append(e)
    return o
def sma(x, p):
    o, s = [], 0
    for i, v in enumerate(x):
        s += v
        if i >= p: s -= x[i - p]
        o.append(s / p if i >= p - 1 else None)
    return o
def rsi(c, p=14):
    o, ag, al = [50], 0, 0
    for i in range(1, len(c)):
        d = c[i] - c[i - 1]; g, l = max(d, 0), max(-d, 0)
        if i <= p: ag += g / p; al += l / p
        else: ag = (ag * (p - 1) + g) / p; al = (al * (p - 1) + l) / p
        o.append(50 if i < p else 100 - 100 / (1 + ag / al) if al else 100)
    return o
nd = {r[0]: r[3] for r in RAW["NDX"]}; D = sorted(nd); N = [nd[d] for d in D]; n = len(D); POS = {d: i for i, d in enumerate(D)}
def parts(rows):
    rows = [r for r in rows if r[0] in POS]; d = [r[0] for r in rows]; h = [r[1] for r in rows]; c = [r[3] for r in rows]; m = len(c)
    P, V = [0], [0]
    for r in rows: P.append(P[-1] + (r[1] + r[2] + r[3]) / 3 * r[4]); V.append(V[-1] + r[4])
    vw = lambda a, i: (P[i + 1] - P[a]) / (V[i + 1] - V[a]) if V[i + 1] > V[a] else None
    lo = [r[2] for r in rows]; E = {p: ema(c, p) for p in (9, 10, 15, 21, 30, 40, 50)}; s50, s200, R = sma(c, 50), sma(c, 200), rsi(c)
    ys, y0 = [0] * m, 0
    for i in range(m):
        if i and d[i][:4] != d[i - 1][:4]: y0 = i
        ys[i] = y0
    o = {}
    for i in range(252, m):
        a = ys[i]; yav = vw(ys[a - 1], a - 1) if i - a < 10 and a else vw(a, i)
        w = range(i - 251, i + 1); hi = max(w, key=h.__getitem__); li = min(w, key=lo.__getitem__); x = c[i]; k = POS[d[i]]
        up = lambda z: z is not None and x > z
        fast = 4 * up(E[9][i]) + 5 * up(E[21][i]); mid = 7 * up(s50[i]) + 8 * up(s200[i]); anch = 5 * up(vw(hi, i)) + 5 * up(vw(li, i))
        rel = (x / c[i - 20] - N[k] / N[k - 20]) * 100 if k >= 20 else 0
        o[k] = {"ma": fast + mid + anch + 6 * up(yav), "ma252": fast + mid + anch + 6 * up(vw(i - 251, i)), "hi": round(cl(((x / h[hi] - 1) * 100 + 25) / 25, 0, 1) * 20),
                "rs": round(cl((rel + 10) / 20, 0, 1) * 20), "rsi": round(cl((R[i] - 30) / 25, 0, 1) * 20), "s50": 100 * up(s50[i]), "s200": 100 * up(s200[i]), "e21": 100 * up(E[21][i]),
                "d52": (x / h[hi] - 1) * 100, "p20": (x / c[i - 20] - 1) * 100, "c": x}
    return o
ALL = {k: parts(v) for k, v in RAW.items()}
def group(names, f):  # average over the names that already have a year of data
    o = [None] * n
    for i in range(n):
        v = [f(ALL[k][i]) for k in names if i in ALL[k]]
        if len(v) >= 4 or (names == ["NDX"] and v): o[i] = st.mean(v)
    return o
live = lambda p: p["ma"] + p["hi"] + p["rs"] + p["rsi"]
ret = [0] + [N[i] / N[i - 1] - 1 for i in range(1, n)]
rv = [st.pstdev(ret[i - 19:i + 1]) * 1587 if i >= 20 else None for i in range(n)]
fmin = [min(N[i + 1:i + 21]) / N[i] - 1 if i + 20 < n else None for i in range(n)]
Y = [None if f is None else f < -.05 for f in fmin]; f20 = [N[i + 20] / N[i] - 1 if i + 20 < n else None for i in range(n)]
fv = [st.pstdev(ret[i + 1:i + 21]) * 1587 if i + 20 < n else None for i in range(n)]
PER = [("2008-11*", "2008", "2012"), ("2012-17", "2012", "2018"), ("2018-21", "2018", "2022"), ("2022+", "2022", "2028")]
IX = {p: [i for i in range(n - 20) if a <= D[i] < b] for p, a, b in PER}
def auc(s, I):  # 50 = no use; above 50 = low score comes before a >5% drop
    I = [i for i in I if s[i] is not None]; o = sorted(I, key=lambda i: s[i]); r, k = {}, 0
    while k < len(o):
        j = k
        while j + 1 < len(o) and s[o[j + 1]] == s[o[k]]: j += 1
        for z in range(k, j + 1): r[o[z]] = (k + j) / 2 + 1
        k = j + 1
    a = [r[i] for i in I if not Y[i]]; b = len(I) - len(a)
    return 100 * (sum(a) - len(a) * (len(a) + 1) / 2) / (len(a) * b) if a and b else float("nan")
def aucv(s, I):  # same, inside thirds of the past 20-day volatility
    o = sorted((i for i in I if s[i] is not None), key=lambda i: rv[i]); t = len(o) // 3; q = [auc(s, o[:t]), auc(s, o[t:2 * t]), auc(s, o[2 * t:])]
    q = [x for x in q if x == x]; return st.mean(q)
def cell(I):
    return "na" if len(I) < 15 else f"{100*sum(Y[i] for i in I)/len(I):3.0f}% v{st.mean(fv[i] for i in I):2.0f} r{100*st.mean(f20[i] for i in I):+4.1f} n{len(I)}"
def bands(s, name, lo=50, hi=60):
    for p in IX:
        I = [i for i in IX[p] if s[i] is not None]; e = [s[i] < lo for i in I]; z = [0 if round(s[i]) < lo else 2 if round(s[i]) >= hi else 1 for i in I]
        print(f"  {name:10s} {p:9s} low {cell([i for i, k in zip(I, z) if k == 0])} | mid {cell([i for i, k in zip(I, z) if k == 1])} | high {cell([i for i, k in zip(I, z) if k == 2])} | all {cell(I)} | changes {sum(a != b for a, b in zip(z, z[1:]))/(len(I)/252):.0f}/yr")
def show(name, s): print(f"  {name:34s}", " ".join(f"{auc(s, IX[p]):5.1f}/{aucv(s, IX[p]):4.1f}" for p in IX))
L = group(NOW, live); LO = group(OLD, live); LN = group(["NDX"], live)
print("data", D[0], D[-1], "last score", round(L[-1], 1), "| NDX own", LN[-1])
print("== A live score, page bands <50 / 50-59 / 60+: drop>5% in 20d, vol, return, days"); bands(L, "7 names"); bands(LO, "2008 names"); bands(LN, "NDX alone")
print("== B auc / auc at equal volatility:", *IX)
show("live, today's 7", L); show("live, 2008 names", LO); show("NDX's own live score", LN); show("low 20d volatility (benchmark)", [None if v is None else -v for v in rv])
sm = {p: sma(N, p) for p in (50, 200)}; show("NDX % above SMA50", [None if m is None else N[i] / m - 1 for i, m in enumerate(sm[50])]); show("NDX % above SMA200", [None if m is None else N[i] / m - 1 for i, m in enumerate(sm[200])])
print("== C each part alone, and the score without it")
for k in ("ma", "hi", "rs", "rsi"): show("only " + k, group(NOW, lambda p: p[k]))
for k, w in (("ma", 40), ("hi", 20), ("rs", 20), ("rsi", 20)): show("without " + k, group(NOW, lambda p: (live(p) - p[k]) * 100 / (100 - w)))
for k in NOW: show("without " + k, group([z for z in NOW if z != k], live))
print("== D other ways to score")
CAND = {"rolling 252d VWAP (from 2027)": group(NOW, lambda p: p["ma252"] + p["hi"] + p["rs"] + p["rsi"]), "% above SMA50": group(NOW, lambda p: p["s50"]), "% above SMA200": group(NOW, lambda p: p["s200"]), "% above EMA21": group(NOW, lambda p: p["e21"]),
        "% above 21/50/200 averaged": group(NOW, lambda p: (p["e21"] + p["s50"] + p["s200"]) / 3), "ma+hi only": group(NOW, lambda p: (p["ma"] + p["hi"]) / .6), "without rs": group(NOW, lambda p: (live(p) - p["rs"]) / .8), "without rs, rsi half": group(NOW, lambda p: (p["ma"] + p["hi"] + p["rsi"] / 2) / .7)}
def smooth(s, k): return [None if i < k or s[i - k + 1] is None else st.mean(s[i - k + 1:i + 1]) for i in range(n)]
for k in (3, 5, 10, 21): CAND[f"live, {k}-day average"] = smooth(L, k)
CAND["without rs, 5-day average"] = smooth(CAND["without rs"], 5); CAND["without rs, 10-day average"] = smooth(CAND["without rs"], 10); CAND["live + NDX own"] = [None if a is None or b is None else (a + b) / 2 for a, b in zip(L, LN)]
for k, s in CAND.items(): show(k, s)
print("== E 500 random shifts of the live score: share at least as good (auc)")
for p in IX:
    I = [i for i in IX[p] if L[i] is not None]; b = auc(L, I); v = [L[i] for i in I]; c = 0
    for _ in range(500):
        k = random.randrange(60, len(I) - 60); s = dict(zip(I, v[k:] + v[:k])); c += auc(s, I) >= b
    print(" ", p, f"{b:.1f}", c / 500)
print("== F threshold sweep, live: drop% below / at or above, gap")
for t in range(30, 85, 5):
    o = []
    for p in IX:
        a = [i for i in IX[p] if L[i] is not None and round(L[i]) < t]; b = [i for i in IX[p] if L[i] is not None and round(L[i]) >= t]
        o.append("     na     " if min(len(a), len(b)) < 40 else f"{100*st.mean(Y[i] for i in a):3.0f}/{100*st.mean(Y[i] for i in b):3.0f} {100*(st.mean(Y[i] for i in a)-st.mean(Y[i] for i in b)):+4.0f}")
    print("  ", t, " | ".join(o))
print("== G block bootstrap (60 days): candidate minus live, auc: 5% / median / 95% / share>0")
for k in ("without rs", "ma+hi only", "live, 5-day average", "live, 10-day average", "without rs, 10-day average", "% above 21/50/200 averaged"):
    s = CAND[k]; o = []
    for p in IX:
        I = [i for i in IX[p] if s[i] is not None and L[i] is not None]; bl = [I[z:z + 60] for z in range(0, len(I), 60)]; d = []
        for _ in range(300):
            J = [i for b in random.choices(bl, k=len(bl)) for i in b]; x = [s[i] for i in J]; y = [L[i] for i in J]; yy = [Y[i] for i in J]
            def A(v):
                hi = sorted(a for a, q in zip(v, yy) if not q); lo = [a for a, q in zip(v, yy) if q]
                return 100 * sum(len(hi) - (bisect.bisect_left(hi, a) + bisect.bisect_right(hi, a)) / 2 for a in lo) / (len(hi) * len(lo)) if hi and lo else 50
            d.append(A(x) - A(y))
        d.sort(); o.append(f"{d[15]:+.1f}/{d[150]:+.1f}/{d[285]:+.1f}/{sum(z > 0 for z in d)/300:.2f}")
    print(f"  {k:30s}", " | ".join(o))
print("== H does it add to the risk gauge? (avg18, page closes)")
R = [r for r in csv.DictReader(open(sys.argv[2], encoding="utf-8")) if r["NDX"] and r["date"] >= "2016-06"]; K = "HYG IEF CPER GLD DXY MOVE VIX VIX3M XLY XLP SPHB SPLV IWM SPY RSP RSPT SMH IGV XLV XLU NDX SPX".split(); last = {}; G = []; C = {k: [] for k in K}
for r in R:
    v = {k: float(r[k]) if r.get(k) else last.get(k) if k in ("MOVE", "DXY") else None for k in K}; last.update({k: x for k, x in v.items() if x})
    if None not in v.values(): G.append(r["date"]); [C[k].append(v[k]) for k in K]
def read(r, inv=0):
    s = [0] * len(r)
    for p in (10, 15, 21, 30, 40, 50):
        side = [(x <= m) if inv else (x > m) for x, m in zip(r, ema(r, p))]
        for d in (3, 5, 8):
            t = run = 0
            for j, z in enumerate(side):
                run = run + 1 if j and z == side[j - 1] else 1
                if run >= d: t = 1 if z else -1
                s[j] += t / 18
    return s
def idx(ks):
    r = [0] + [sum(C[k][i] / C[k][i - 1] - 1 for k in ks) / len(ks) for i in range(1, len(G))]; x, o = 100, []
    for i in range(len(G)):
        if i > 20: x *= 1 + r[i] * .01 / st.pstdev(r[i - 20:i])
        o.append(x)
    return o
q = lambda a, b: [x / y for x, y in zip(C[a], C[b])]
B = [read(q("HYG", "IEF")), read(q("CPER", "GLD")), read(C["DXY"], 1), read(C["MOVE"], 1), read(q("VIX", "VIX3M"), 1)]
F = [read(q(a, b)) for a, b in (("XLY", "XLP"), ("SPHB", "SPLV"), ("IWM", "SPY"), ("RSP", "SPY"), ("NDX", "SPX"))] + [read([x / y for x, y in zip(idx(["RSPT", "SMH", "IGV"]), idx(["XLP", "XLV", "XLU"]))])]
g = [None] * n
for j, d in enumerate(G):
    if d in POS: g[POS[d]] = round(1.5 * sum(s[j] for s in B) + sum(s[j] for s in F), 1)
show("gauge", [x if x is not None else None for x in g]) if all(g[i] is not None for i in IX["2018-21"]) else None
for p in ("2018-21", "2022+"):
    I = [i for i in IX[p] if g[i] is not None and L[i] is not None]
    print(" ", p, "auc gauge", round(auc(g, I), 1), "score", round(auc(L, I), 1), "both", round(auc([None if g[i] is None or L[i] is None else g[i] / 13.5 * 50 + 50 + L[i] for i in range(n)], I), 1))
    for nm, J in (("gauge def", [i for i in I if g[i] <= -7]), ("gauge mid", [i for i in I if -7 < g[i] < 7]), ("gauge off", [i for i in I if g[i] >= 7])):
        print("   ", nm, "| score<50", cell([i for i in J if round(L[i]) < 50]), "| 50-59", cell([i for i in J if 50 <= round(L[i]) < 60]), "| 60+", cell([i for i in J if round(L[i]) >= 60]))
print("== I ranking the 7 against each other: mean rank correlation with next 20d return, top3 minus bottom3 (%), every 5th day")
for nm, f in (("live score", live), ("distance from 52W high (page order)", lambda p: p["d52"]), ("1-month return", lambda p: p["p20"])):
    o = []
    for p in IX:
        a, b = [], []
        for i in IX[p][::5]:
            k = [z for z in NOW if i in ALL[z] and i + 20 in ALL[z]]
            if len(k) < 6: continue
            x = {z: f(ALL[z][i]) for z in k}; r = {z: ALL[z][i + 20]["c"] / ALL[z][i]["c"] - 1 for z in k}; rx = sorted(k, key=x.get); rr = sorted(k, key=r.get); m = len(k)
            a.append(1 - 6 * sum((rx.index(z) - rr.index(z)) ** 2 for z in k) / (m * (m * m - 1))); b.append(100 * (st.mean(r[z] for z in rx[-3:]) - st.mean(r[z] for z in rx[:3])))
        o.append(f"{st.mean(a):+.2f} {st.mean(b):+.1f}" if a else "na")
    print(f"  {nm:36s}", " | ".join(o))
print("== J by year, live: drop% below 50 / 60+ (days)")
print("  ", " ".join(f"{y}:" + "/".join("-" if len(J) < 15 else f"{100*sum(Y[i] for i in J)/len(J):.0f}({len(J)})" for J in ([i for i in range(n - 20) if D[i][:4] == str(y) and L[i] is not None and round(L[i]) < 50], [i for i in range(n - 20) if D[i][:4] == str(y) and L[i] is not None and round(L[i]) >= 60])) for y in range(2018, 2027)))
