import sys, os
# 2026-12-22: can the Mega 8 label (受壓 <50, 中性 50-59, 健康 60+) flip less without losing information?  usage: mega8_label_bt.py mega8.json
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "mega8_bt.py"), encoding="utf-8").read().split('print("data"')[0]
exec(src)
S = [None if x is None else round(x) for x in L]
lab = lambda v, lo=50, hi=60: 0 if v < lo else 2 if v >= hi else 1
def buf(b, lo=50, hi=60):  # leave a band only when the score is b points past the line
    o, z = [], None
    for v in S:
        if v is None: o.append(None); continue
        if z is None: z = lab(v, lo, hi)
        elif lab(v, lo, hi) > z: z = max(z, lab(v - b, lo, hi))
        elif lab(v, lo, hi) < z: z = min(z, lab(v + b, lo, hi))
        o.append(z)
    return o
def conf(k, lo=50, hi=60):  # change only after k days in a row in the same new band
    o, z, c, r = [], None, None, 0
    for v in S:
        if v is None: o.append(None); continue
        w = lab(v, lo, hi); r = r + 1 if w == c else 1; c = w
        if z is None or (w != z and r >= k): z = w
        o.append(z)
    return o
def line(nm, z):
    o = []
    for p in IX:
        I = [i for i in IX[p] if z[i] is not None]; a, m, b = ([i for i in I if z[i] == k] for k in (0, 1, 2)); q = lambda J: 100 * st.mean(Y[i] for i in J) if len(J) >= 15 else float("nan")
        lag = sum(z[i] != z[j] for j, i in zip(I, I[1:])) / (len(I) / 252)
        o.append(f"{q(a):3.0f}/{q(m):3.0f}/{q(b):3.0f} gap{q(a)-q(b):+4.0f} v{st.mean(fv[i] for i in a)/st.mean(fv[i] for i in b):.2f} {lag:2.0f}x")
    print(f"  {nm:22s}", " | ".join(o))
print("low/mid/high drop%, gap, vol ratio, changes a year:", *IX)
line("live", conf(1))
for b in (2, 3, 4, 5, 6, 8, 10): line(f"buffer {b}", buf(b))
for k in (2, 3, 4, 5, 8): line(f"{k} days in a row", conf(k))
print("other lines with buffer 5"); [line(f"{lo}/{hi} buffer 5", buf(5, lo, hi)) for lo, hi in ((40, 55), (45, 55), (45, 60), (50, 65), (50, 70), (55, 65))]
W = [("ema9", 4), ("ema21", 5), ("sma50", 7), ("sma200", 8), ("yav", 6), ("hav", 5), ("lav", 5)]
if len(sys.argv) > 2:  # today's page numbers: SPCX has no SMA200 yet
    d = json.load(open(sys.argv[2], encoding="utf-8")); it = d["mag7"]; m = {x["s"]: x["perf20"] for x in d["market"]}; print({k: v for k, v in m.items() if "NDX" in k or "QQQ" in k}); q = d.get("bench", {}).get("perf20") or m.get("NASDAQ:NDX")
    def pg(x, fair):
        have = [(k, w) for k, w in W if x[k] is not None]; ma = sum(w for k, w in have if x["close"] > x[k]); ma = ma * 40 / sum(w for _, w in have) if fair else ma
        return ma + round(cl((x["d52h"] + 25) / 25, 0, 1) * 20) + round(cl((x["perf20"] - q + 10) / 20, 0, 1) * 20) + round(cl((x["rsi"] - 30) / 25, 0, 1) * 20)
    for fair in (0, 1): v = [pg(x, fair) for x in it]; print("fair" if fair else "live", round(st.mean(v), 2), dict(zip([x["s"][7:] for x in it], v)))
