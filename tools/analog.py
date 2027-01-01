#!/usr/bin/env python3
# 歷史對照 (history combination check) for the weekly and monthly reviews. Stdlib only.
#   merge: python3 tools/analog.py merge <tv ohlcv folder> <history csv> <NDX lastClosedT (unix)>
# 2026-12-14 (user): the index for every condition and outcome is NDX (Nasdaq-100 index) and the pair is NDX/SPX, not QQQ/VOO.
#   QQQ and VOO stay in SYMS only so their old columns are kept; they are no longer fetched. Keys named qqq* now hold NDX numbers.
#          adds every bar <= lastClosedT from <folder>/<EX>_<TICKER>__<count>.json to the csv (one row per date).
#   match: python3 tools/analog.py match <history csv> <YYYY-MM-DD> <out.json>
#          describes that day as a set of conditions and lists every earlier episode since 2018-01-02 where the
#          four core conditions (the user chose them on 2026-12-05) were all the same, with what NDX did next.
#   fetchlist: python3 tools/analog.py fetchlist   prints the TradingView symbols to fetch each day, one per line.
# Forward returns only use bars that exist in the csv; nothing after the day is assumed.
import csv, glob, json, os, sys, datetime, statistics as st

SYMS = ["NDX", "SPX", "DJI", "QQQ", "VOO", "SPY", "XLY", "XLP", "SPHB", "SPLV", "IWM", "RSP", "HYG", "IEF", "CPER", "GLD", "UUP", "MOVE",
        "XLU", "XLV", "XLRE", "RSPT", "XSW", "XSD", "ARKK", "SMH", "SOXX", "CIBR", "IGV", "WCLD",
        "VIX", "VIX3M", "US10Y", "S5FI", "DXY"]  # 2026-12-22: DXY replaces UUP (its December dividend read as a falling dollar); UUP stays only to keep its old column. 2026-12-08: gauge VIX/VIX3M, US10Y alert, S5FI breadth (fetched in step 6B)
# growth = tech-related ETFs the market sees as growth (the user's final decision, 2026-12-05: crowd perception,
# must be tech-related; cap-weighted ones such as SMH/SOXX/CIBR/IGV count). Defensive must be tech-unrelated.
GROWTH = {"RSPT": "等權重科技 ETF RSPT", "XSW": "等權重軟件 ETF XSW", "XSD": "等權重半導體 ETF XSD",
          "ARKK": "創新科技 ETF ARKK", "SMH": "半導體 ETF SMH", "SOXX": "半導體 ETF SOXX",
          "CIBR": "網安 ETF CIBR", "IGV": "軟件 ETF IGV", "WCLD": "雲端 ETF WCLD"}
DEFENSIVE = ["XLP", "XLU", "XLV"]  # all tech-unrelated. 2027-01-01 (the user): XLRE taken out, so that 防守 means the same three ETFs everywhere (since 2018 it fell more than SPY in 3 of 5 big drops)
# the ETFs the website routine fetches each day for this check (the gauge symbols come from its own step 6B); AMEX:XLRE only keeps its column going and costs no call (its chart file is made for the 板塊 page)
FETCH = ["DJ:DJI", "AMEX:XLU", "AMEX:XLV", "AMEX:XLRE", "AMEX:RSPT", "AMEX:XSW", "AMEX:XSD", "CBOE:ARKK",
         "NASDAQ:SMH", "NASDAQ:SOXX", "NASDAQ:CIBR", "CBOE:IGV", "NASDAQ:WCLD"]
PAIRS = [("NDX", "SPX", False), ("XLY", "XLP", False), ("SPHB", "SPLV", False), ("IWM", "SPY", False), ("RSP", "SPY", False),
         ("HYG", "IEF", False), ("CPER", "GLD", False), ("DXY", None, True), ("MOVE", None, True)]
FFILL = {"MOVE", "CPER", "DXY"}
START, GAP = "2018-01-02", 20
F1, F2, F3, F4, F5, F6, F7 = ("NDX 失守 SMA50", "NDX 嘅 EMA21 低過 SMA50", "NDX 離 52 週高位超過 8%",
                              "科技成長股 ETF 貼近 52 週高位（3% 內）", "防守板塊 20 日跑贏 SPY",
                              "溫度計 4 分或以下", "溫度計 3 日內跌 4 分或以上")
CORE = [F1, F2, F4, F5]

def day(t): return datetime.datetime.fromtimestamp(int(t), datetime.timezone.utc).strftime("%Y-%m-%d")

def merge(src, path, last_t):
    rows = {}
    if os.path.exists(path):
        with open(path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f): rows[r["date"]] = r
    got = []
    for k in SYMS:
        fs = glob.glob(os.path.join(src, "*_" + k + "__*.json"))
        if not fs: continue
        f = max(fs, key=lambda p: int(p.rsplit("__", 1)[1].split(".")[0]))
        j = json.load(open(f, encoding="utf-8")); b = j.get("bars", j)
        for t, c in zip(b["t"], b["c"]):
            if c is None or int(t) > int(last_t): continue
            # 2026-12-22 +3h, not +2h: TVC:DXY stamps summer Mondays at 21:00 UTC on Sunday
            # TVC:US10Y daily bars start at 00:00 or 23:00 UTC of the day before; stock bars (13:30/14:30 UTC) keep their date
            d = day(int(t) + 10800); rows.setdefault(d, {"date": d})[k] = repr(round(float(c), 4))
        got.append(k)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["date"] + SYMS, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        for d in sorted(rows): w.writerow(rows[d])
    print("analog merge", day(last_t), "symbols", len(got), "missing", [k for k in SYMS if k not in got])

def load(path, last_d):
    with open(path, newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r.get("NDX")]
    dates = [r["date"] for r in rows]
    c = {}
    for k in SYMS:
        xs, last, gap = [], None, 99
        for r in rows:
            x = r.get(k) or ""
            if x: last, gap = float(x), 0
            else: gap += 1
            xs.append(last if last is not None and (gap == 0 or (k in FFILL and gap <= 2)) else None)
        c[k] = xs
    return dates, c

def ema(xs, p):
    k, e, out = 2 / (p + 1), None, []
    for x in xs:
        if x is not None: e = x if e is None else x * k + e * (1 - k)
        out.append(e)
    return out

def sma(xs, p):
    return [sum(xs[i - p + 1:i + 1]) / p if i >= p - 1 and None not in xs[i - p + 1:i + 1] else None for i in range(len(xs))]

def ret(xs, i, h):
    return None if i + h >= len(xs) or xs[i] is None or xs[i + h] is None else xs[i + h] / xs[i] - 1

def side(a):
    return None if not a else {"n": len(a), "up": sum(x > 0 for x in a), "median": round(st.median(a) * 100, 2)}

def match(path, the_day, out):
    dates, c = load(path, the_day)
    if the_day not in dates: sys.exit("analog: " + the_day + " is not in the history csv")
    T = dates.index(the_day); n = T + 1
    dates = dates[:n]; c = {k: v[:n] for k, v in c.items()}
    q, spy = c["NDX"], c["SPY"]
    s50, e21 = sma(q, 50), ema(q, 21)
    def hi(x, i):
        w = [y for y in x[max(0, i - 251):i + 1] if y is not None]
        return max(w) if w else None
    on = []
    for a, b, inv in PAIRS:
        r = [(c[a][i] / c[b][i] if c[a][i] and c[b][i] else None) if b else c[a][i] for i in range(n)]
        m = ema(r, 21)
        on.append([None if r[i] is None or m[i] is None else ((r[i] <= m[i]) if inv else (r[i] > m[i])) for i in range(n)])
    score = [sum(1 for s in on if s[i]) if all(s[i] is not None for s in on) else None for i in range(n)]
    def ex20(k, i):
        if i < 20 or None in (c[k][i], c[k][i - 20], spy[i], spy[i - 20]): return None
        return c[k][i] / c[k][i - 20] - spy[i] / spy[i - 20]
    def feats(i):
        if s50[i] is None or i < 252 or score[i] is None: return None
        near = [k for k in GROWTH if c[k][i] and hi(c[k], i) and c[k][i] / hi(c[k], i) - 1 > -0.03]
        dx = [x for x in (ex20(k, i) for k in DEFENSIVE) if x is not None]
        qd = q[i] / hi(q, i) - 1
        f = {F1: q[i] < s50[i], F2: e21[i] < s50[i], F3: qd < -0.08, F4: bool(near), F5: bool(dx) and sum(dx) / len(dx) > 0,
             F6: score[i] <= 4, F7: any(score[i - k] is not None and score[i - k] - score[i] >= 4 for k in (1, 2, 3))}
        return f, near, qd, (sum(dx) / len(dx) if dx else None)
    F = [feats(i) for i in range(n)]
    if F[T] is None: sys.exit("analog: not enough history before " + the_day)
    f0, near0, qd0, dx0 = F[T]
    lo = next(i for i, d in enumerate(dates) if d >= START)
    m = [F[i] is not None and all(F[i][0][k] == f0[k] for k in CORE) for i in range(n)]
    eps, last = [], -10 ** 9
    for i in range(lo, n):
        if m[i]:
            if i - last > GAP: eps.append(i)
            last = i
    if eps and m[T]: eps.pop()          # the episode today belongs to is now, not history
    rows = []
    P = lambda x: None if x is None else round(x * 100, 2)
    for i in eps:
        d20 = min(q[i + 1:i + 21]) / q[i] - 1 if i + 20 < n else None
        u20 = max(q[i + 1:i + 21]) / q[i] - 1 if i + 20 < n else None
        rows.append({"date": dates[i], "nearHigh": [GROWTH[k] for k in F[i][1]], "nearHighCodes": F[i][1],
                     "qqqFromHigh": round(F[i][2] * 100, 2), "gauge": score[i], "defensiveEx20": P(F[i][3]),
                     "fwd5": P(ret(q, i, 5)), "fwd20": P(ret(q, i, 20)), "fwd60": P(ret(q, i, 60)),
                     "maxDrop20": P(d20), "maxUp20": P(u20),
                     "sameOther": [k for k in (F3, F6, F7) if F[i][0][k] == f0[k]]})
    # closest episode (the user asked on 2026-12-05 for the single most similar one): all four core conditions already
    # match; rank by (1) most of the other three conditions the same as today, (2) most of today's near-high growth ETFs
    # also near their high then, (3) smallest gap in NDX's distance from its 52-week high, (4) smallest gauge gap.
    def key(r):
        return (-len(r["sameOther"]), -len(set(r["nearHighCodes"]) & set(near0)),
                abs(r["qqqFromHigh"] - qd0 * 100), abs(r["gauge"] - score[T]))
    closest = None
    if rows:
        c0 = dict(min(rows, key=key))
        c0["sameNearHigh"] = [GROWTH[k] for k in c0["nearHighCodes"] if k in near0]
        c0["qqqFromHighGap"] = round(qd0 * 100 - c0["qqqFromHigh"], 2)
        c0["gaugeGap"] = score[T] - c0["gauge"]
        c0["diffOther"] = [k for k in (F3, F6, F7) if k not in c0["sameOther"]]
        c0["tiedOnConditions"] = sum(1 for r in rows if key(r)[:2] == key(c0)[:2])  # episodes as close on (1) and (2)
        c0["rule"] = "其餘三個條件相同最多 → 同一批成長股 ETF 貼近高位最多 → NDX 離高位最接近 → 溫度計最接近"
        closest = c0
    def summ(key):
        xs = [(r["date"], r[key] / 100) for r in rows if r[key] is not None]
        if not xs: return None
        a = [x for _, x in xs]
        return {"n": len(a), "up": sum(x > 0 for x in a), "median": round(st.median(a) * 100, 2),
                "early": side([x for d, x in xs if d < "2022-01-01"]), "late": side([x for d, x in xs if d >= "2022-01-01"])}

    dd = [r["maxDrop20"] for r in rows if r["maxDrop20"] is not None]
    res = {"asOf": the_day, "since": START, "core": CORE, "today": {k: f0[k] for k in f0},
           "todayNearHigh": [GROWTH[k] for k in near0], "todayQqqFromHigh": round(qd0 * 100, 2), "todayGauge": score[T],
           "todayDefensiveEx20": None if dx0 is None else round(dx0 * 100, 2),
           "coreAllTrue": all(f0[k] for k in CORE), "n": len(rows), "episodes": rows, "closest": closest,
           "fwd20": summ("fwd20"), "fwd60": summ("fwd60"),
           "drop5in20": {"n": len(dd), "k": sum(x < -5 for x in dd), "worst": min(dd) if dd else None},
           "deepestQqqFromHigh": min((r["qqqFromHigh"] for r in rows), default=None)}
    json.dump(res, open(out, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("analog match", the_day, "core", [int(f0[k]) for k in CORE], "episodes", len(rows),
          "closest", closest and (closest["date"], closest["fwd20"], closest["fwd60"], closest["maxDrop20"]))

if __name__ == "__main__":
    if sys.argv[1] == "merge": merge(sys.argv[2], sys.argv[3], int(sys.argv[4]))
    elif sys.argv[1] == "match": match(sys.argv[2], sys.argv[3], sys.argv[4])
    elif sys.argv[1] == "fetchlist": print("\n".join(FETCH))
    else: sys.exit("usage: analog.py merge|match|fetchlist ...")
