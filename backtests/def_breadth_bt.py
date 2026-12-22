"""2026-12-22 用戶問：XLP、XLU、XLV 各自有幾多成個股企喺 EMA9／EMA21 之上，個市會傾向走壞？
廣度 = 成份股收市高過 EMA 嘅比例。走壞 = 之後 20 個交易日 NDX 收市最多跌過 5% 或以上（另列 20 日平均升跌、跌 3%）。
掃 EMA 9／21、門檻 40–95%；揀數 2018–21、驗證 2022 起、逐年；對照 = 每日都計（冇條件）同將訊號日子整段平移（保留連續性）500 次。
usage: py -I def_breadth_bt.py <ydata2> <defetf.json> <it_names.json>
限制：今日成份股（倖存者偏差）、每日重疊。"""
import json, os, random, statistics as st, sys
Y, DF, IT = sys.argv[1:4]
nd = json.load(open(Y + r"\INDEX_NDX.json")); dates = [r[0] for r in nd]; nc = [r[4] for r in nd]; N = len(dates); ix = {d: i for i, d in enumerate(dates)}
files = {f.split("_", 1)[1][:-5]: f for f in os.listdir(Y)}
def above(tks, n):
    up, tot = [0] * N, [0] * N
    for t in tks:
        if t not in files: continue
        b = [r for r in json.load(open(Y + "\\" + files[t])) if r[0] in ix]; e = b[0][4]
        for k, r in enumerate(b):
            e += (r[4] - e) * 2 / (n + 1)
            if k >= 3 * n: tot[ix[r[0]]] += 1; up[ix[r[0]]] += r[4] > e
    return [100 * u / m if m >= 15 else None for u, m in zip(up, tot)]
J = json.load(open(DF)); G = {k: J[k] for k in ("XLP", "XLU", "XLV")}
B = {(k, n): above(v, n) for k, v in G.items() for n in (9, 21)}
for n in (9, 21):
    B["ALL3", n] = [None if None in x else st.mean(x) for x in zip(*(B[k, n] for k in G))]
    B["LOW3", n] = [None if None in x else min(x) for x in zip(*(B[k, n] for k in G))]
    tech = above([s.split(":")[1] for s in json.load(open(IT, encoding="utf-8"))["it"]], n)
    B["ALL3-TECH", n] = [None if a is None or t is None else a - t for a, t in zip(B["ALL3", n], tech)]
e = nc[0]; ne = []
for c in nc: e += (c - e) * 2 / 22; ne.append(e)
t0 = next(i for i, d in enumerate(dates) if d >= "2018-01-02"); D = range(t0, N - 20)
dd = [min(nc[i + 1:i + 21]) / nc[i] - 1 if i + 20 < N else None for i in range(N)]; r20 = [nc[i + 20] / nc[i] - 1 if i + 20 < N else None for i in range(N)]
per = {"18-21": [i for i in D if dates[i] < "2022"], "22-26": [i for i in D if dates[i] >= "2022"]}
def m(I): return (100 * sum(dd[i] <= -.05 for i in I) / len(I), 100 * sum(dd[i] <= -.03 for i in I) / len(I), 100 * st.mean(r20[i] for i in I))
base = {p: m(I) for p, I in per.items()}; print("every day: 5% fall / 3% fall / mean 20d", {p: tuple(round(x, 1) for x in v) for p, v in base.items()})
random.seed(7)
def pv(sig, I):
    """share of circular shifts whose 5%-fall rate is at least as high"""
    s = [sig[i] for i in I]; bad = [dd[i] <= -.05 for i in I]; n = sum(s); real = sum(b for a, b in zip(s, bad) if a) / n; h = 0
    for _ in range(300):
        k = random.randrange(20, len(I) - 20); h += sum(b for a, b in zip(s[k:] + s[:k], bad) if a) / n >= real
    return h / 300
def row(name, sig):
    o, ok = [], True
    for p, I in per.items():
        S = [i for i in I if sig[i]]
        if len(S) < 30: o.append(f"{p} n={len(S)}"); ok = False; continue
        a = m(S); x = pv(sig, I); o.append(f"{p} n={len(S)} fall5 {a[0]:.0f}% ({a[0] - base[p][0]:+.0f}) fall3 {a[1]:.0f}% mean {a[2]:+.1f} shift {x:.2f}"); ok &= a[0] - base[p][0] >= 5
    print(("* " if ok else "  ") + f"{name:<28}", " | ".join(o)); return ok
ok = []
for f, ftxt in ((lambda i: True, ""), (lambda i: nc[i] < ne[i], " & NDX<EMA21"), (lambda i: nc[i] >= ne[i], " & NDX>=EMA21")):
    print("\n==", ftxt or "level only")
    if ftxt: row("only" + ftxt, [f(i) for i in range(N)])
    for (k, n), v in B.items():
        for th in ((0, 10, 20, 30, 40) if k == "ALL3-TECH" else (40, 50, 60, 70, 80, 90)):
            if row(f"{k} EMA{n}>={th}{ftxt}", [x is not None and x >= th and f(i) for i, x in enumerate(v)]): ok.append((k, n, th, ftxt, v, f))
print("\n== opposite: few defensive names above the line")
for (k, n), v in B.items():
    if k != "ALL3-TECH":
        for th in (10, 20, 30, 40): row(f"{k} EMA{n}<={th}", [x is not None and x <= th for x in v])
print("\n== by year, 5% fall rate on signal days (days) vs every day")
for k, n, th, t, v, f in ok[:14]:
    print(k, n, th, t, " ".join(f"{y}:{100 * sum(dd[i] <= -.05 for i in S) / len(S):.0f}%({len(S)})/{m([i for i in D if dates[i][:4] == y])[0]:.0f}%" for y in map(str, range(2018, 2027)) for S in [[i for i in D if dates[i][:4] == y and v[i] is not None and v[i] >= th and f(i)]] if S))
print("today", {k: round(v[-1], 1) for k, v in B.items()})
