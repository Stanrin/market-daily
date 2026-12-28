import json, sys, os, datetime
# usage: python3 gauge.py <folder with <TICKER>.json get_ohlcv responses> <lastClosedT of NDX (QQQ before 2026-12-14)> <out.json>
src, last_t, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
# 2026-12-08 (the user's design; backtests/2026-12-08-gauge11-layered.md): readings in two layers,
# 底層結構 (slow, weight 1.5) and 表層風險偏好 (fast, weight 1).
# 2026-12-14 (user): QQQ/VOO replaced by the indexes NDX/SPX (NDX.json, SPX.json); the 2026-12-10 backtest was rechecked on them.
# 2026-12-22 (user; backtests/2026-12-22-gauge-video-check.md): every reading is now the average of 18 settings (EMA 10/15/21/30/40/50 x
# 3/5/8 days in a row to turn) instead of EMA21 x 5 days only: s = -1 (all 防守) .. +1 (all 進攻), k = how many of the 18 say 進攻,
# s5 = s five days ago, st = 進攻 / 防守 when at least 12 of the 18 agree, else 中性, tdays = trading days in that state; net = 1.5 x sum of base s + sum of surface s.
# The dollar is DXY, not UUP: UUP drops about 3% on its yearly December dividend, which read as a falling dollar.
# Until 2026-12-21 (v 3):
# 2026-12-10 (user; backtests/2026-12-10-gauge12-qqq-persist.md): QQQ/VOO back in the surface layer (11 readings), and a trend now
# holds until 5 trading days in a row on the other side of its EMA21 (a short dip no longer resets it to 震盪). Each reading is 進攻
# or 防守; tdays = trading days since that trend began; against = days in a row it now sits on the wrong side (0 if none).
# net = 1.5 x (base 進攻 - base 防守) + (surface 進攻 - surface 防守); 進攻 when net >= 7, 防守 when net <= -7, else 中性.
# (a, b, name, meaning, inverted, layer): b None = the series itself; inverted = below its EMA21 counts as 進取
PAIRS = [("HYG","IEF","垃圾債 vs 國債","信貸市場有冇擔心",False,"base"),
         ("CPER","GLD","銅 vs 金","經濟增長 vs 避險",False,"base"),
         ("DXY",None,"美元","美元升，計入防守",True,"base"),
         ("MOVE",None,"債市波動 MOVE","國債市場驚唔驚",True,"base"),
         ("VIX","VIX3M","VIX 期限結構","短期恐慌高過 3 個月＝市場驚",True,"base"),
         ("XLY","XLP","非必需 vs 必需消費","非必需消費股跑唔跑贏必需消費股",False,"surf"),
         ("SPHB","SPLV","高 beta vs 低波幅","高波幅股跑唔跑贏低波幅股",False,"surf"),
         ("IWM","SPY","細價股 vs 大型股","風險胃口有幾闊",False,"surf"),
         ("RSP","SPY","等權重 vs 市值加權","升跌係咪靠少數大股",False,"surf"),
         ("TECHDEF",None,"科技 vs 防守","波幅調整後，科技 ETF 跑贏防守 ETF = 進攻",False,"surf"),
         ("NDX","SPX","動力股環境","NDX 跑贏 SPX = 科技成長股較強",False,"surf")]
W = {"base": 1.5, "surf": 1.0}
TH, EMAS, RUNS, BARS = 7, (10, 15, 21, 30, 40, 50), (3, 5, 8), 300  # BARS: enough history for EMA50 to settle
# TECHDEF = equal-weight daily return of each side, scaled to 1% daily volatility by the stdev of its previous 20 daily returns,
# compounded into an index; the reading is tech index / defensive index
VOLADJ = {"TECHDEF": (["RSPT", "SMH", "IGV"], ["XLP", "XLV", "XLU"])}
PAIRLBL = {"TECHDEF": "RSPT+SMH+IGV / XLP+XLV+XLU"}
FFILL = {"MOVE", "DXY"}  # published late some days: carry its last value forward at most 2 bars
EXTRA = ["US10Y", "S5FI", "NDFI", "R2FI"]  # not scored: US10Y anomaly alert, S5FI / NDFI / R2FI breadth; carried forward at most 2 bars
# +3h: TVC:DXY stamps Monday at 21:00-22:00 UTC on Sunday
def day(t): return datetime.datetime.fromtimestamp(t + 10800, datetime.timezone.utc).strftime("%Y-%m-%d")
# every series is keyed by its session date, not its raw bar time: CBOE:VIX/VIX3M, TVC:US10Y and some indices
# stamp their daily bars at a different time of day from the ETFs (fixed 2026-12-09 after the 12/8 run failed)
def load(k):
    j = json.load(open(os.path.join(src, k + ".json"), encoding="utf-8"))
    bars = j.get("bars", j)
    return {day(t): c for t, c in zip(bars["t"], bars["c"]) if day(t) <= day(last_t) and c is not None}
px = {}
for a, b, _, _, _, _ in PAIRS:
    for k in ((a, b) if a not in VOLADJ else tuple(VOLADJ[a][0] + VOLADJ[a][1])):
        if k is None or k in px: continue
        if k in FFILL and not os.path.exists(os.path.join(src, k + ".json")): continue
        px[k] = load(k)
common = sorted(set.intersection(*[set(v) for k, v in px.items() if k not in FFILL]))[-BARS:]
if len(common) < 70 or common[-1] != day(last_t): sys.exit("gauge: not enough aligned bars or last bar mismatch")
def ffill(raw):
    o, lastv, gap = {}, None, 99
    for t in common:
        if t in raw: lastv, gap = raw[t], 0
        else: gap += 1
        if lastv is not None and gap <= 2: o[t] = lastv
    return o
for k in FFILL:
    if k not in px:
        PAIRS = [x for x in PAIRS if x[0] != k]
        continue
    px[k] = ffill(px[k])
    if common[-1] not in px[k]:
        print("gauge: " + k + " is more than 2 bars stale, left out today")
        PAIRS = [x for x in PAIRS if x[0] != k]
def voladj(keys, n=20, tgt=0.01):
    r = [0.0] + [sum(px[k][common[i]] / px[k][common[i - 1]] - 1 for k in keys) / len(keys) for i in range(1, len(common))]
    x, o = 100.0, {}
    for i, t in enumerate(common):
        if i > n:
            w = r[i - n:i]; m = sum(w) / n; s = (sum((y - m) ** 2 for y in w) / n) ** 0.5
            if s > 0: x *= 1 + r[i] * tgt / s
        o[t] = x
    return o
for k, (ta, da) in VOLADJ.items():
    ia, ib = voladj(ta), voladj(da)
    px[k] = {t: ia[t] / ib[t] for t in common}
N = 45
ratios, tot = [], {}  # tot: day -> weighted sum of every reading, for the risk label below
lay = {"base": {"up": 0, "dn": 0, "chop": 0}, "surf": {"up": 0, "dn": 0, "chop": 0}}
for a, b, name, mean, inv, layer in PAIRS:
    r = [px[a][t] / px[b][t] if b else px[a][t] for t in common if t in px[a]]
    def emas(p):
        e, o = None, []
        for x in r: e = x if e is None else x * 2 / (p + 1) + e * (p - 1) / (p + 1); o.append(e)
        return o
    ema = emas(21)
    i = len(r) - 1
    rt = [t for t in common if t in px[a]]
    good = [(x <= m) if inv else (x > m) for x, m in zip(r, ema)]  # True = on the risk-on side of its EMA21 today
    on, days = good[i], 1
    while i - days >= 0 and good[i - days] == on: days += 1
    s, k = [0] * len(r), 0
    for p in EMAS:
        side = [(x <= m) if inv else (x > m) for x, m in zip(r, emas(p))]
        for d in RUNS:
            t, run = 0, 0
            for j, z in enumerate(side):
                run = run + 1 if j and z == side[j - 1] else 1
                if run >= d: t = 1 if z else -1
                s[j] += t
            k += t == 1
    n18 = len(EMAS) * len(RUNS)
    sgn = [1 if 3 * v >= n18 else -1 if 3 * v <= -n18 else 0 for v in s]  # a side needs at least 12 of the 18, else 中性
    st = "進攻" if sgn[i] > 0 else "防守" if sgn[i] < 0 else "中性"
    tdays = 1
    while i - tdays >= 0 and sgn[i - tdays] == sgn[i]: tdays += 1
    lay[layer]["up" if st == "進攻" else "dn" if st == "防守" else "chop"] += 1
    lay[layer]["sum"] = lay[layer].get("sum", 0) + s[i] / n18
    for t, v in zip(rt, s): tot[t] = tot.get(t, 0) + W[layer] * v / n18
    base = r[-N]
    ratios.append({"pair": PAIRLBL.get(a, a + (" / " + b if b else "")), "name": name, "mean": mean, "on": on, "inv": inv, "days": days,
                   "tdays": tdays, "s": round(s[i] / n18, 2), "s5": round(s[i - 5] / n18, 2), "k": k, "layer": layer, "w": W[layer], "st": st,
                   "chg20": round((r[i] / r[i - 20] - 1) * 100, 2),
                   "r": [round(x / base * 100, 2) for x in r[-N:]],
                   "ma": [round(x / base * 100, 2) for x in ema[-N:]]})
for L in lay: lay[L].update(net=round(lay[L].pop("sum", 0), 2), w=W[L], n=sum(1 for x in ratios if x["layer"] == L))
net = round(sum(W[L] * lay[L]["net"] for L in lay), 1)
of = round(sum(W[L] * lay[L]["n"] for L in lay), 1)
env = "進攻" if net >= TH else "防守" if net <= -TH else "中性"
# 2026-12-28 (user): the 歷史名單 rows show the total score of each day; every day here is worked out with today's formula, so old and new days compare
net_hist = [[t, net if t == common[-1] else round(tot[t], 1) + 0.0] for t in common[60:][-120:]]  # the first 60 bars only settle the averages
g = {"asOf": day(last_t), "v": 4, "rule": "avg18", "score": net, "net": net, "of": of, "th": TH, "netHist": net_hist, "env": env, "label": env, "layers": lay, "ratios": ratios,
     "us10y": None, "s5fi": None, "ndfi": None, "r2fi": None}
# US10Y anomaly alert (not scored): 5-day change in the yield against its normal swing = stdev of the previous 60 daily changes x sqrt(5)
# z >= 2 = 失控急升, z <= -2 = 恐慌急插 (backtests/2026-12-08-gauge11-layered.md)
try:
    y = ffill(load("US10Y"))
    ys = [y.get(t) for t in common]
    if None in ys[-66:]: raise ValueError("gap")
    d = [ys[j] - ys[j - 1] for j in range(len(ys) - 61, len(ys) - 1)]
    m = sum(d) / len(d); sd = (sum((x - m) ** 2 for x in d) / len(d)) ** 0.5
    ch5 = ys[-1] - ys[-6]; z = ch5 / (sd * 5 ** 0.5) if sd > 0 else None
    g["us10y"] = {"v": round(ys[-1], 3), "chg5bp": round(ch5 * 100, 1), "z": None if z is None else round(z, 2), "th": 2,
                  "alert": None if z is None else "失控急升" if z >= 2 else "恐慌急插" if z <= -2 else None,
                  "r": [round(x, 3) for x in ys[-N:]]}
except Exception as ex:
    print("gauge: US10Y left out:", ex)
# breadth, shown and not scored: share of stocks above their 50-day average. S5FI = S&P 500; NDFI = Nasdaq-100 (2026-12-20, user);
# R2FI = Russell 2000, called IWM on the page (2026-12-23, user). d = the day of the reading: TradingView publishes these late some days
# (12/22 was still missing at noon HKT on 12/23), then v is the previous day's reading and d says so
for k in ("S5FI", "NDFI", "R2FI"):
    try:
        raw = load(k); s = ffill(raw)
        if common[-1] not in s or common[-6] not in s: raise ValueError("stale")
        g[k.lower()] = {"v": round(s[common[-1]], 2), "wk": round(s[common[-6]], 2), "d": max(t for t in raw if t <= common[-1])}
    except Exception as ex:
        print("gauge: " + k + " left out:", ex)
# 2026-12-23 (user): both breadth charts show the last two months, so the page gets every series day by day (d oldest first; null = no reading that day, never carried forward)
try:
    _bh, _bd = {}, common[-46:]
    for k in ("S5FI", "NDFI", "R2FI"):
        if os.path.exists(os.path.join(src, k + ".json")): _bh[k.lower()] = load(k)
    if _bh: g["brHist"] = dict({"d": _bd}, **{k: [round(v[t], 1) if t in v else None for t in _bd] for k, v in _bh.items()})
except Exception as ex:
    print("gauge: breadth history left out:", ex)
# 2026-12-12 (user; backtests/2026-12-12-group-sync.md round 7): VIX term structure shown on the page, not scored.
# inv = VIX above VIX3M today; invDays = days in a row inverted; last = latest day VIX went back below VIX3M after >= 3 days
# inverted, with since = trading days from then to today. Since 2018-12 all 10 such recoveries had QQQ higher 40 days later;
# the 2 in 2018 failed.
try:
    vx, v3 = px["VIX"], px["VIX3M"]
    ts = [t for t in common if t in vx and t in v3]
    if ts[-1] != common[-1]: raise ValueError("stale")
    inv = [vx[t] > v3[t] for t in ts]
    run = 0
    while run < len(inv) and inv[-1 - run]: run += 1
    last = None
    for j in range(3, len(inv)):
        if not inv[j] and inv[j - 1] and inv[j - 2] and inv[j - 3]:
            k = j - 1
            while k >= 0 and inv[k]: k -= 1
            last = {"date": ts[j], "since": len(ts) - 1 - j, "invLen": j - 1 - k}
    g["vixts"] = {"vix": round(vx[ts[-1]], 2), "vix3m": round(v3[ts[-1]], 2), "inv": inv[-1], "invDays": run, "last": last}
except Exception as ex:
    print("gauge: VIX term structure left out:", ex)
# 2026-12-14 (user): own section after Mag 7 on the page = the six ETFs behind 科技 vs 防守, each against NDX, strongest first,
# laid out like the sector table (今日 / 20 日對 NDX / 波幅調整 / EMA21). Same formulas as the rest of the page:
# perf20 = close vs 20 bars ago, atrp = ATR14 (Wilder) % of close, adj20 = (ETF 20-day % - NDX 20-day %) / ETF ATR%.
# 2026-12-14 (user, second pass): keep the sector-table formula; page shows 今日 / 10 日 / 20 日波幅調整 only;
# adj10 = same with 10 bars; tech ETFs first, then defensive, each side strongest (adj20) first.
# 2026-12-15 (user): "I only want to see which sector holds up best, and they have different natural volatility" ->
# adjN = (ETF N-day % / ETF ATR%) - (NDX N-day % / NDX ATR%): each one measured in its own daily swings, NDX on the same scale
# (above 0 = held up better than NDX for its own volatility). The old (ETF% - NDX%) / ETF ATR% added |NDX%| / ETF ATR% when NDX
# fell, so quiet defensive ETFs rose to the top automatically (backtests/2026-12-15-etf-rank.md).
# 2026-12-27 (user): the tech rows are the three sub-sectors SMH, IGV and CIBR; RSPT left the table but stays in the 科技 vs 防守 reading above,
# which does not take CIBR (backtests/2026-12-27-gauge-overlap.md). An ETF without usable bars loses only its own row.
ETFREL = [("SMH", "半導體", "科技"), ("IGV", "軟件", "科技"), ("CIBR", "網安", "科技"),
          ("XLP", "必需消費", "防守"), ("XLV", "醫療保健", "防守"), ("XLU", "公用事業", "防守")]
def etfstat(k):
    j = json.load(open(os.path.join(src, k + ".json"), encoding="utf-8")); b = j.get("bars", j)
    o = {day(t): (h, l, c) for t, h, l, c in zip(b["t"], b["h"], b["l"], b["c"]) if day(t) <= day(last_t) and None not in (h, l, c)}
    ds = sorted(o); x = [o[t] for t in ds]; c = [v[2] for v in x]
    if not ds or ds[-1] != day(last_t) or len(c) < 60: raise ValueError(k + " stale or short")
    tr = [max(x[i][0] - x[i][1], abs(x[i][0] - c[i - 1]), abs(x[i][1] - c[i - 1])) for i in range(1, len(c))]
    a = sum(tr[:14]) / 14
    for y in tr[14:]: a = (a * 13 + y) / 14
    e, ema = None, []
    for y in c: e = y if e is None else y * 2 / 22 + e * 20 / 22; ema.append(e)
    return {"chg": (c[-1] / c[-2] - 1) * 100, "perf20": (c[-1] / c[-21] - 1) * 100, "perf10": (c[-1] / c[-11] - 1) * 100, "atrp": a / c[-1] * 100,
            "vsE21": (c[-1] / ema[-1] - 1) * 100, "vsE21WeekAgo": (c[-6] / ema[-6] - 1) * 100}
try:
    bn, rows = etfstat("NDX"), []
    for k, nm, side in ETFREL:
        try: s = etfstat(k)
        except Exception as ex: print("gauge: ETF table row left out:", k, ex); continue
        rows.append({"s": k, "name": nm, "side": side, "chg": round(s["chg"], 2), "vs20": round(s["perf20"] - bn["perf20"], 2),
                     "adj20": round(s["perf20"] / s["atrp"] - bn["perf20"] / bn["atrp"], 2) + 0.0, "adj10": round(s["perf10"] / s["atrp"] - bn["perf10"] / bn["atrp"], 2) + 0.0,
                     "own20": round(s["perf20"] / s["atrp"], 2) + 0.0, "own10": round(s["perf10"] / s["atrp"], 2) + 0.0, "perf20": round(s["perf20"], 2), "perf10": round(s["perf10"], 2), "atrp": round(s["atrp"], 2),
                     "vsE21": round(s["vsE21"], 2), "vsE21WeekAgo": round(s["vsE21WeekAgo"], 2)})
    if not rows: raise ValueError("no rows")
    rows.sort(key=lambda r: (r["side"] != "科技", -r["adj20"]))
    g["etfRel"] = {"bench": "NDX", "method": "own", "benchPerf20": round(bn["perf20"], 2), "benchPerf10": round(bn["perf10"], 2), "benchChg": round(bn["chg"], 2),
                    "benchAtrp": round(bn["atrp"], 4), "benchOwn20": round(bn["perf20"] / bn["atrp"], 2), "benchOwn10": round(bn["perf10"] / bn["atrp"], 2), "rows": rows}
except Exception as ex:
    print("gauge: ETF table left out:", ex)
# 2026-12-23 (user; backtests/2026-12-23-risk-on-off-rule.md): the page's Risk On / 中性 / Off label, a fixed rule beside the 進取／試探／防守 judgement.
# score 0..1 = mean of the gauge (net -of..+of put on 0..1), 1 - rank of VIX in its last 252 closes, and R2FI / 100 (left out if stale).
# <= 0.40 off, >= 0.60 on, else mid; the label turns after 3 closes in a row at the new level. raw / run = today's level and its closes in a row.
try:
    v, r2 = [px["VIX"][t] for t in common], ffill(load("R2FI")) if os.path.exists(os.path.join(src, "R2FI.json")) else {}
    lv, cur, run, prev, since = [], None, 0, None, None
    for j in range(251, len(common)):
        t = common[j]; w = v[j - 251:j + 1]; below = sum(x <= v[j] for x in w) / 252
        p = [(tot[t] / of + 1) / 2, 1 - below] + ([r2[t] / 100] if t in r2 else [])
        z = sum(p) / len(p); raw = "off" if z <= .4 else "on" if z >= .6 else "mid"
        run = run + 1 if raw == prev else 1; prev = raw
        if run >= 3 and raw != cur: cur, since = raw, t; lv.append([t, raw])  # lv: every change in this window; the trade journal looks up the level of a past day (2026-12-27)
    if cur is None: raise ValueError("no level held three days")
    g["risk"] = {"level": cur, "since": since, "raw": raw, "run": run, "score": round(z, 2), "gauge": env, "vix": round(v[-1], 2), "vixPct": round(100 * below),
                 "r2fi": (g["r2fi"] or {}).get("v"), "r2d": (g["r2fi"] or {}).get("d"), "hist": lv}
except Exception as ex:
    print("gauge: risk label left out:", ex)
json.dump(g, open(out, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("gauge", g["asOf"], "net", net, "of", of, env, "base", lay["base"], "surf", lay["surf"], "us10y", g["us10y"] and {k: g["us10y"][k] for k in ("v", "chg5bp", "z", "alert")}, "s5fi", g["s5fi"], "ndfi", g["ndfi"], "r2fi", g["r2fi"], "risk", g.get("risk"),
      [(x["name"], x["st"], x["tdays"], x["s"], x["s5"]) for x in ratios],
      "etfRel", g.get("etfRel") and [(r["s"], r["adj10"], r["adj20"]) for r in g["etfRel"]["rows"]])
