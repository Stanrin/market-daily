"""One-off 2026-12-14: the user switched every QQQ/VOO calculation to the indexes NDX/SPX. Check, year by year from 2018,
how often the rules give the same answer on NDX/SPX as on QQQ/VOO, so the old QQQ backtest numbers can be reused or redone.
usage: python3 -I 2026-12-14-ndx-check.py <folder with NASDAQ_QQQ__2500.json AMEX_VOO__2500.json NASDAQ_NDX__2500.json SP_SPX__2500.json>
Prints only summary numbers (stdlib only)."""
import json, os, sys, datetime

src = sys.argv[1]
def load(name):
    j = json.load(open(os.path.join(src, name), encoding="utf-8")); b = j.get("bars", j)
    out = {}
    for t, o, h, l, c, v in zip(b["t"], b["o"], b["h"], b["l"], b["c"], b["v"]):
        if c is None: continue
        out[datetime.datetime.fromtimestamp(int(t) + 7200, datetime.timezone.utc).strftime("%Y-%m-%d")] = (h, l, c, v)
    return out
Q, V, N, S = (load(x) for x in ("NASDAQ_QQQ__2500.json", "AMEX_VOO__2500.json", "NASDAQ_NDX__2500.json", "SP_SPX__2500.json"))
days = sorted(set(Q) & set(V) & set(N) & set(S))
last = days[-1]
days = [d for d in days if d < last]  # drop the newest bar: it may still be forming
col = lambda X, k: [X[d][k] for d in days]
def sma(x, p): return [sum(x[i - p + 1:i + 1]) / p if i >= p - 1 else None for i in range(len(x))]
def ema(x, p):
    e, o = None, []
    for v in x: e = v if e is None else v * 2 / (p + 1) + e * (p - 1) / (p + 1); o.append(e)
    return o

def states(h, l, c, v):
    n = len(c); s50, e21 = sma(c, 50), ema(c, 21)
    def dc(i):
        k = 0
        for j in range(max(1, i - 24), i + 1):
            if c[j] / c[j - 1] - 1 <= -0.002 and v[j] and v[j - 1] and v[j] > v[j - 1] and max(c[j + 1:i + 1] or [0]) < c[j] * 1.05: k += 1
        return k
    st, low, rd, out, ftds, dcs = "升市", None, 0, [None] * n, set(), [None] * n
    for i in range(260, n):
        bad = c[i] < s50[i] and e21[i] < s50[i]
        dd = c[i] / max(c[max(0, i - 251):i + 1]) - 1
        dcs[i] = dc(i)
        if st in ("升市", "升市受壓"):
            if bad or dd <= -0.08: st, low, rd = "調整中", i, 0
            else: st = "升市受壓" if dcs[i] >= 6 else "升市"
        else:
            if l[i] < l[low]: low, rd = i, 0
            elif rd == 0 and c[i] > c[i - 1]: rd = 1
            elif rd > 0: rd += 1
            if rd >= 4 and c[i] / c[i - 1] - 1 >= 0.0125 and v[i] and v[i - 1] and v[i] > v[i - 1]: st, rd = "升市", 0; ftds.add(i)
            elif c[i] > s50[i] and e21[i] > s50[i]: st, rd = "升市", 0
        out[i] = st
    return out, ftds, dcs

def persist(a, b, days_=5):
    r = [x / y for x, y in zip(a, b)]; m = ema(r, 21); tr, run, side, out = None, 0, None, []
    for i in range(len(r)):
        s = r[i] > m[i]
        run = run + 1 if s == side else 1; side = s
        if i >= 21 and run >= days_: tr = s
        out.append(tr)
    return out

def drop20(c):
    return [None if i + 20 >= len(c) else min(c[i + 1:i + 21]) / c[i] - 1 <= -0.05 for i in range(len(c))]

qs, qf, qd = states(col(Q, 0), col(Q, 1), col(Q, 2), col(Q, 3))
ns, nf, nd = states(col(N, 0), col(N, 1), col(N, 2), col(N, 3))
gq, gn = persist(col(Q, 2), col(V, 2)), persist(col(N, 2), col(S, 2))
dq, dn = drop20(col(Q, 2)), drop20(col(N, 2))
cq, cn = col(Q, 2), col(N, 2)
s50q, s50n, e21q, e21n = sma(cq, 50), sma(cn, 50), ema(cq, 21), ema(cn, 21)
def hi(c, i): return max(c[max(0, i - 251):i + 1])
print("bars", days[0], "to", days[-1], len(days))
print("year | days | 大市狀態同 % | 跟進日 QQQ/NDX | 派發日數差平均 | 動力股環境同 % | 跌穿SMA50同 % | EMA21<SMA50同 % | 離高>8%同 % | 20日跌>5% 比率 QQQ/NDX")
for y in range(2018, int(days[-1][:4]) + 1):
    ix = [i for i, d in enumerate(days) if d[:4] == str(y) and qs[i] is not None]
    if not ix: continue
    same = lambda a, b: round(sum(a[i] == b[i] for i in ix) / len(ix) * 100, 1)
    dav = round(sum(abs(qd[i] - nd[i]) for i in ix) / len(ix), 2)
    b50 = round(sum((cq[i] < s50q[i]) == (cn[i] < s50n[i]) for i in ix) / len(ix) * 100, 1)
    e2 = round(sum((e21q[i] < s50q[i]) == (e21n[i] < s50n[i]) for i in ix) / len(ix) * 100, 1)
    h8 = round(sum((cq[i] / hi(cq, i) - 1 < -0.08) == (cn[i] / hi(cn, i) - 1 < -0.08) for i in ix) / len(ix) * 100, 1)
    jx = [i for i in ix if dq[i] is not None]
    rq = round(sum(dq[i] for i in jx) / len(jx) * 100, 1) if jx else None
    rn = round(sum(dn[i] for i in jx) / len(jx) * 100, 1) if jx else None
    print(y, "|", len(ix), "|", same(qs, ns), "|", sum(i in qf for i in ix), "/", sum(i in nf for i in ix), "|", dav, "|",
          same(gq, gn), "|", b50, "|", e2, "|", h8, "|", rq, "/", rn)
diff = [days[i] for i in range(len(days)) if qs[i] is not None and qs[i] != ns[i]]
print("大市狀態唔同嘅日子", len(diff), "first 15", diff[:15])
print("跟進日只喺 QQQ", [days[i] for i in sorted(qf - nf)][:20])
print("跟進日只喺 NDX", [days[i] for i in sorted(nf - qf)][:20])
print("today", days[-1], "QQQ", qs[-1], qd[-1], "NDX", ns[-1], nd[-1], "gauge QQQ/VOO", gq[-1], "NDX/SPX", gn[-1])
