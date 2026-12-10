import csv, sys, json, os, datetime, statistics as st
# 2026-12-10 user question: what Mag 7 composite score marks an aggressive / healthy market?
# Score per stock (same as site/index.html magScore): MA position 40 + distance from 52W high 20
#   + 1-month vs QQQ 20 + RSI 20; group score = average of the 7 classic names.
# Outcome = QQQ next 20 trading days: return and worst drawdown from today's close.
# usage: py mag7_score_bt.py <dir with AAPL.json ...> history/etf_daily.csv
DIR, ETF = sys.argv[1], sys.argv[2]
NAMES = ["AAPL", "MSFT", "NVDA", "AMZN", "META", "GOOG", "TSLA"]
def day(t): return datetime.datetime.fromtimestamp(t + 7200, datetime.timezone.utc).strftime("%Y-%m-%d")
qqq = {}
for r in csv.DictReader(open(ETF, encoding="utf-8")):
    try: qqq[r["date"]] = float(r["QQQ"])
    except: pass
def ema(xs, p):
    k, e, o = 2 / (p + 1), None, []
    for x in xs: e = x if e is None else x * k + e * (1 - k); o.append(e)
    return o
def sma(xs, p): return [sum(xs[i - p + 1:i + 1]) / p if i >= p - 1 else None for i in range(len(xs))]
def rsi(c, p=14):
    o, ag, al = [None], None, None
    for i in range(1, len(c)):
        d = c[i] - c[i - 1]; g, l = max(d, 0), max(-d, 0)
        if i <= p:
            ag = (ag or 0) + g / p; al = (al or 0) + l / p; o.append(None if i < p else (100 if al == 0 else 100 - 100 / (1 + ag / al))); continue
        ag = (ag * (p - 1) + g) / p; al = (al * (p - 1) + l) / p; o.append(100 if al == 0 else 100 - 100 / (1 + ag / al))
    return o
def avwap(tp, v, a, i):
    pv = sum(tp[j] * v[j] for j in range(a, i + 1)); vv = sum(v[j] for j in range(a, i + 1))
    return pv / vv if vv else None
def stock(name):
    b = json.load(open(os.path.join(DIR, name + ".json"), encoding="utf-8"))["bars"]
    d = [day(t) for t in b["t"]]; o, h, l, c, v = b["o"], b["h"], b["l"], b["c"], b["v"]
    tp = [(h[i] + l[i] + c[i]) / 3 for i in range(len(c))]
    e9, e21, s50, s200, r = ema(c, 9), ema(c, 21), sma(c, 50), sma(c, 200), rsi(c)
    out = {}
    for i in range(260, len(c)):
        y = d[i][:4]; ys = i
        while ys > 0 and d[ys - 1][:4] == y: ys -= 1
        if i - ys < 10:  # first 10 trading days use last year's line
            py = ys - 1; ps = py
            while ps > 0 and d[ps - 1][:4] == d[py][:4]: ps -= 1
            yav = avwap(tp, v, ps, py)
        else: yav = avwap(tp, v, ys, i)
        w0 = i - 251; hi_i = max(range(w0, i + 1), key=lambda j: h[j]); lo_i = min(range(w0, i + 1), key=lambda j: l[j])
        hav, lav = avwap(tp, v, hi_i, i), avwap(tp, v, lo_i, i)
        d52h = (c[i] / h[hi_i] - 1) * 100
        perf20 = (c[i] / c[i - 20] - 1) * 100
        out[d[i]] = dict(c=c[i], ema9=e9[i], ema21=e21[i], sma50=s50[i], sma200=s200[i], yav=yav, hav=hav, lav=lav, d52h=d52h, perf20=perf20, rsi=r[i])
    return out
S = {n: stock(n) for n in NAMES}
qd = sorted(qqq)
def score(it, qp):
    cl = lambda x, a, b: max(a, min(b, x))
    W = [("ema9", 4), ("ema21", 5), ("sma50", 7), ("sma200", 8), ("yav", 6), ("hav", 5), ("lav", 5)]
    ma = sum(w for k, w in W if it[k] and it["c"] > it[k])
    hi = round(cl((it["d52h"] + 25) / 25, 0, 1) * 20)
    rs = round(cl((it["perf20"] - qp + 10) / 20, 0, 1) * 20)
    rr = round(cl((it["rsi"] - 30) / 25, 0, 1) * 20)
    return ma + hi + rs + rr
rows = []
for i, dt in enumerate(qd):
    if dt < "2018-01-01" or i < 20 or i + 20 >= len(qd): continue
    if not all(dt in S[n] for n in NAMES): continue
    qp = (qqq[dt] / qqq[qd[i - 20]] - 1) * 100
    sc = sum(score(S[n][dt], qp) for n in NAMES) / len(NAMES)
    fw = [qqq[qd[j]] for j in range(i + 1, i + 21)]
    rows.append(dict(d=dt, sc=sc, f20=(fw[-1] / qqq[dt] - 1) * 100, dd=(min(fw) / qqq[dt] - 1) * 100))
BANDS = [(0, 30), (30, 40), (40, 50), (50, 60), (60, 70), (70, 80), (80, 101)]
def table(rs, title):
    print("\n" + title)
    print("band     days  share  QQQ20d_avg  up%   avgDD  DD<-5%")
    for a, b in BANDS:
        x = [r for r in rs if a <= r["sc"] < b]
        if not x: print(f"{a:>2}-{b-1:<3}   0"); continue
        f = [r["f20"] for r in x]; dd = [r["dd"] for r in x]
        print(f"{a:>2}-{b-1:<3} {len(x):>5}  {len(x)/len(rs)*100:4.0f}%  {st.mean(f):+9.2f}%  {sum(v>0 for v in f)/len(f)*100:3.0f}%  {st.mean(dd):+6.2f}%  {sum(v<-5 for v in dd)/len(dd)*100:4.0f}%")
pick = [r for r in rows if r["d"] < "2022-01-01"]; val = [r for r in rows if r["d"] >= "2022-01-01"]
table(pick, "PICK 2018-2021"); table(val, "VALIDATE 2022-now"); table(rows, "ALL 2018-now")
print("\nby year: avg score, % days >=70, % days <40")
for y in sorted({r["d"][:4] for r in rows}):
    x = [r["sc"] for r in rows if r["d"][:4] == y]
    print(y, f"{st.mean(x):5.1f}", f"{sum(v>=70 for v in x)/len(x)*100:4.0f}%", f"{sum(v<40 for v in x)/len(x)*100:4.0f}%")
print("\nlast", rows[-1]["d"], round(rows[-1]["sc"], 1))
