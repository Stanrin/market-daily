"""One-off 2026-12-14 (the user asked): are follow-through days (跟進日) that land on a Friday, especially the monthly
options-expiry Friday (3rd Friday, volume is naturally bigger), less reliable than other 跟進日?
Same 大市狀態 rules as tools/context.py: 調整中 starts on close < SMA50 with EMA21 < SMA50, or 8% below the 252-day high;
跟進日 = rally day 4 or later, close up >= 1.25% on higher volume than the day before.
Outcome of each 跟進日 (only bars that exist; nothing assumed):
  fail20  = within the next 20 trading days the index closes below the correction low (the rally attempt broke)
  back20  = within the next 20 trading days the state returns to 調整中
  fwd20 / fwd60 = % change of the close 20 / 60 trading days later; dd20 = worst close within 20 days vs the 跟進日 close
  volx = 跟進日 volume / previous day volume; vol50 = 跟進日 volume / average of the 50 days before
usage: python3 -I 2026-12-14-ftd-friday.py <folder with NASDAQ_NDX__2500.json SP_SPX__2500.json NASDAQ_QQQ__2500.json>
Backtest from 2018-01 (the user's rule), listed by year; 2018-21 vs 2022-now also shown. Stdlib only."""
import json, os, sys, datetime, statistics as st

src = sys.argv[1]
def load(name):
    j = json.load(open(os.path.join(src, name), encoding="utf-8")); b = j.get("bars", j)
    rows = [(datetime.datetime.fromtimestamp(int(t) + 7200, datetime.timezone.utc).date(), h, l, c, v)
            for t, h, l, c, v in zip(b["t"], b["h"], b["l"], b["c"], b["v"]) if c is not None]
    return rows[:-1]  # newest bar may still be forming
def sma(x, p): return [sum(x[i - p + 1:i + 1]) / p if i >= p - 1 else None for i in range(len(x))]
def ema(x, p):
    e, o = None, []
    for v in x: e = v if e is None else v * 2 / (p + 1) + e * (p - 1) / (p + 1); o.append(e)
    return o
def third_friday(d): return d.weekday() == 4 and 15 <= d.day <= 21

def run(name):
    R = load(name); D = [r[0] for r in R]; h = [r[1] for r in R]; l = [r[2] for r in R]; c = [r[3] for r in R]; v = [r[4] for r in R]
    n = len(c); s50, e21 = sma(c, 50), ema(c, 21)
    st_, low, rd, state, out = "升市", None, 0, [None] * n, []
    for i in range(260, n):
        bad = c[i] < s50[i] and e21[i] < s50[i]
        dd = c[i] / max(c[max(0, i - 251):i + 1]) - 1
        if st_ != "調整中":
            if bad or dd <= -0.08: st_, low, rd = "調整中", i, 0
            else: st_ = "升市"
        else:
            if l[i] < l[low]: low, rd = i, 0
            elif rd == 0 and c[i] > c[i - 1]: rd = 1
            elif rd > 0: rd += 1
            if rd >= 4 and c[i] / c[i - 1] - 1 >= 0.0125 and v[i] and v[i - 1] and v[i] > v[i - 1]:
                out.append((i, low)); st_, rd = "升市", 0
            elif c[i] > s50[i] and e21[i] > s50[i]: st_, rd = "升市", 0
        state[i] = st_
    rows = []
    for i, lo in out:
        if D[i].year < 2018: continue
        f = lambda k: (c[i + k] / c[i] - 1) * 100 if i + k < n else None
        w = c[i + 1:i + 21]
        rows.append({"d": D[i], "dow": D[i].weekday(), "opex": third_friday(D[i]), "full": i + 20 < n,
                     "fail20": any(x < l[lo] for x in w) if i + 20 < n else None,
                     "back20": any(state[k] == "調整中" for k in range(i + 1, min(n, i + 21))) if i + 20 < n else None,
                     "fwd20": f(20), "fwd60": f(60), "dd20": (min(w) / c[i] - 1) * 100 if len(w) == 20 else None,
                     "volx": v[i] / v[i - 1], "vol50": v[i] / (sum(v[i - 50:i]) / 50)})
    return rows

def summ(rs, label):
    k = [r for r in rs if r["full"]]
    if not rs: print(f"  {label}: 0"); return
    md = lambda key, xs: round(st.median([r[key] for r in xs if r[key] is not None]), 1) if any(r[key] is not None for r in xs) else None
    print(f"  {label}: n={len(rs)} (20日結果齊 {len(k)}) | 20日內跌穿調整低位 {sum(r['fail20'] for r in k)}/{len(k)} | 20日內返調整中 {sum(r['back20'] for r in k)}/{len(k)}"
          f" | 20日中位 {md('fwd20', k)}% | 60日中位 {md('fwd60', [r for r in rs if r['fwd60'] is not None])}% | 20日最大跌中位 {md('dd20', k)}%"
          f" | 量/前日中位 {md('volx', rs)} | 量/50日均中位 {md('vol50', rs)}")

W = ["一", "二", "三", "四", "五"]
for name, lbl in (("NASDAQ_NDX__2500.json", "NDX"), ("SP_SPX__2500.json", "SPX"), ("NASDAQ_QQQ__2500.json", "QQQ")):
    rs = run(name)
    print(f"== {lbl}  跟進日 2018 起共 {len(rs)} 次")
    for r in rs:
        print("  ", r["d"], "星期" + W[r["dow"]], "期權結算日" if r["opex"] else "", "fail20" if r["fail20"] else ("ok20" if r["fail20"] is False else "未夠20日"),
              "返調整中" if r["back20"] else "", "fwd20", None if r["fwd20"] is None else round(r["fwd20"], 1), "dd20", None if r["dd20"] is None else round(r["dd20"], 1),
              "量/前日", round(r["volx"], 2), "量/50日", round(r["vol50"], 2))
    summ([r for r in rs if r["dow"] == 4], "星期五")
    summ([r for r in rs if r["opex"]], "其中每月期權結算日（第三個星期五）")
    summ([r for r in rs if r["dow"] != 4], "星期一至四")
    summ([r for r in rs if r["d"].year <= 2021 and r["dow"] == 4], "2018-21 星期五")
    summ([r for r in rs if r["d"].year <= 2021 and r["dow"] != 4], "2018-21 星期一至四")
    summ([r for r in rs if r["d"].year >= 2022 and r["dow"] == 4], "2022- 星期五")
    summ([r for r in rs if r["d"].year >= 2022 and r["dow"] != 4], "2022- 星期一至四")
