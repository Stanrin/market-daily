import json, os, re, sys, datetime
# 前領導股觀察區 (2026-12-12, the user's request; rules picked by backtest, backtests/2026-12-12-exleaders.md).
# Former leaders = names that were on the Panel filter list for 10 or more runs in a row and dropped off within the last 40 runs
# (not on today's list). All of them (the user, 2026-12-12: show every former leader; was at most 8). Rows are sorted by
# distance to the 52-week high, closest first (the user, 2026-12-12; was longest streak first); d52h = last close vs the
# highest high of the last 252 bars, so fetch each name with count 260. 反抽遇阻 is shown on the page as 轉勢失敗 (the user, 2026-12-12); the key stays "resist".
# Membership = data.json "history" (real lists, from 2026-11-27) plus history/filter_seed.json (lists rebuilt with the
# CHURN PIT script, only for dates before the real history starts).
# usage:
#   python3 tools/leaders.py fetchlist <data.json>                  -> prints the symbols, one per line (fetch each with count 260)
#   python3 tools/leaders.py build <ohlcv dir> <data.json> <lastClosedT of NDX>  -> writes data.json "exLeaders" in place
# Per name (closes of the last closed bars): 底 = the lowest close since the drop; EMA10;
#   反抽遇阻 = since the drop it has never closed above EMA10 and once closed 3% or more below it; on some day the previous close
#   was within 1% below EMA10 and that day closed lower (backtest: 20-day chance of closing under the 底 about 75-100% a year,
#   against 53-72% for all such names; returns mixed). Shown when it happened in the last 5 bars and still no close above EMA10.
#   急跌未破底 = a day that fell 2x its 20-day average daily move or more but closed above the 底 so far (description only:
#   backtest found 急跌唔破底 then back above EMA10 no better than simply back above EMA10).
SEED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "history", "filter_seed.json")
STREAK, WINDOW, CAP, N, COUNT = 10, 40, None, 10, 260  # CAP None = no limit


def safe(s): return re.sub(r"[^A-Za-z0-9.]", "_", s)
def day(t): return datetime.datetime.fromtimestamp(t + 7200, datetime.timezone.utc).strftime("%Y-%m-%d")


def members(data):
    days = {}
    try:
        days.update(json.load(open(SEED, encoding="utf-8"))["days"])
    except Exception as ex:
        print("leaders: no seed:", ex)
    real = {e["date"]: e["symbols"] for e in data.get("history", [])}
    if real:
        first = min(real)
        days = {d: v for d, v in days.items() if d < first}
        days.update(real)
    dates = sorted(days)
    return dates, [set(days[d]) for d in dates]


def candidates(data):
    dates, sets = members(data)
    if not sets: return []
    today = sets[-1]; out = []
    for s in set().union(*sets):
        if s in today: continue
        last = max(i for i, S in enumerate(sets) if s in S)
        run, j = 0, last
        while j >= 0 and s in sets[j]: run += 1; j -= 1
        off = last + 1
        if run >= STREAK and len(dates) - off <= WINDOW:
            out.append({"s": s, "streak": run, "onFrom": dates[j + 1], "dropped": dates[off]})
    out.sort(key=lambda x: x["dropped"], reverse=True)
    out.sort(key=lambda x: -x["streak"])
    return out[:CAP], len(out)


def bars(folder, sym, last):
    f = os.path.join(folder, safe(sym) + "__%d.json" % COUNT)
    if not os.path.exists(f): return None
    j = json.load(open(f, encoding="utf-8"))
    b = j.get("bars", j)
    if isinstance(b, list):
        b = {k: [x.get(k) for x in b] for k in ("t", "c", "h")}
    hs = b.get("h") or b["c"]
    return [(day(t), c, h if h is not None else c) for t, c, h in zip(b["t"], b["c"], hs) if c is not None and day(t) <= last]


def ema(x, n):
    k, e, out = 2 / (n + 1), None, []
    for v in x:
        e = v if e is None else v * k + e * (1 - k); out.append(e)
    return out


def analyse(c0, b, last):
    dates = [x[0] for x in b]; c = [x[1] for x in b]; hi = [x[2] for x in b]; e = ema(c, N)
    if dates[-1] != last: return dict(c0, missing=True)
    i0 = next((i for i, d in enumerate(dates) if d >= c0["dropped"]), None)
    if i0 is None or i0 < 21: return dict(c0, missing=True)
    low = c[i0]; lowD = dates[i0]; below3 = False; above = False; resist = None; crash = None
    for i in range(i0, len(c)):
        prev = low
        if c[i] > e[i]: above = True
        if c[i] < e[i] * 0.97: below3 = True
        if not above and below3 and i > i0 and e[i - 1] * 0.99 <= c[i - 1] < e[i - 1] and c[i] < c[i - 1]:
            resist = i
        avg = sum(abs(c[k] / c[k - 1] - 1) for k in range(i - 20, i)) / 20
        if i > i0 and c[i] / c[i - 1] - 1 <= -2 * avg and c[i] > prev:
            crash = i
        if c[i] < low: low, lowD = c[i], dates[i]
    if crash is not None and min(c[crash:]) < min(c[i0:crash]): crash = None
    n = len(c) - 1
    r = dict(c0, close=round(c[-1], 4), sinceDrop=round((c[-1] / c[i0 - 1] - 1) * 100, 2), low=round(low, 4), lowDate=lowD,
             vsLow=round((c[-1] / low - 1) * 100, 2), vsEma=round((c[-1] / e[-1] - 1) * 100, 2), aboveEma=c[-1] > e[-1],
             reclaimed=above, resist=dates[resist] if resist is not None and n - resist < 5 and not above else None,
             crash=dates[crash] if crash is not None else None, days=n - i0 + 1, newLow=lowD == last and n - i0 >= 4,
             d52h=round((c[-1] / max(hi[-252:]) - 1) * 100, 2))
    return r


D52_MIN = -20.0


def main():
    if sys.argv[1] == "fetchlist":
        for x in candidates(json.load(open(sys.argv[2], encoding="utf-8")))[0]: print(x["s"])
        return
    folder, path, last_t = sys.argv[2], sys.argv[3], int(sys.argv[4])
    last = day(last_t)
    data = json.load(open(path, encoding="utf-8"))
    cand, total = candidates(data)
    rows = []
    for c0 in cand:
        b = bars(folder, c0["s"], last)
        rows.append(dict(c0, missing=True) if not b else analyse(c0, b, last))
    rows.sort(key=lambda r: -r["d52h"] if r.get("d52h") is not None else 1e9)
    # 2026-12-15 the user: names 20% or more below their 52-week high are no longer shown (same line as Filter rule 2)
    far = [r for r in rows if r.get("d52h") is not None and r["d52h"] <= D52_MIN]
    rows = [r for r in rows if not (r.get("d52h") is not None and r["d52h"] <= D52_MIN)]
    ok = [r for r in rows if not r.get("missing")]
    data["exLeaders"] = {"asOf": last, "total": len(rows), "far": len(far), "rule": {"streak": STREAK, "window": WINDOW, "ema": N, "sort": "d52h", "d52hMin": D52_MIN}, "n": len(ok),
                         "resist": sum(bool(r["resist"]) for r in ok), "above": sum(r["aboveEma"] for r in ok), "rows": rows}
    json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("leaders", last, "candidates", total, "shown", len(rows), "resist", data["exLeaders"]["resist"], "aboveEMA10", data["exLeaders"]["above"])


if __name__ == "__main__":
    main()
