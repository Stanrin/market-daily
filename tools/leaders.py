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
# Per name (closes of the last closed bars): 底 = the lowest close since the drop; EMA9 (EMA10 until 2026-12-19; the backtest below used EMA10);
#   反抽遇阻 = since the drop it has never closed above EMA10 and once closed 3% or more below it; on some day the previous close
#   was within 1% below EMA10 and that day closed lower (backtest: 20-day chance of closing under the 底 about 75-100% a year,
#   against 53-72% for all such names; returns mixed). Shown when it happened in the last 5 bars and still no close above EMA10.
#   急跌未破底 = a day that fell 2x its 20-day average daily move or more but closed above the 底 so far (description only:
#   backtest found 急跌唔破底 then back above EMA10 no better than simply back above EMA10).
#
# 領導股生命週期 + 新舊交接 (2026-12-17, the user's request). A leader episode = 10 or more runs in a row on the filter list
# (same line as STREAK). Per episode, from closes: 入榜 = close on the first day on the list; 第 10 日 = close on the 10th day
# (the first day it counts as a leader); 最高 = highest close while on the list; 跌出 = close on the last day on the list;
# 跌出後 20 日 = close 20 bars after the last day on the list. Finished episodes (20 bars after the drop are known) are kept in
# history/leader_life.json for good, so they survive the 120-run limit of data.json "history". The real daily lists are also
# kept in history/filter_days.json for the same reason. Episodes before 2026-12-17 were seeded once with Yahoo closes
# (checked against TradingView: largest gap 0.024% over 60 days of ANET). Writes data.json "leaderLife".
# fetchlist also prints the current leaders (on today's list 10 or more runs in a row), so build has their bars.
#
# Semi-Liquid (2026-12-22, the user: the same two blocks for the Semi-Liquid strong list; backtests/2026-12-22-semi-leaders.md):
#   python3 tools/leaders.py fetchlist <data.json> semi      and      python3 tools/leaders.py build <ohlcv dir> <data.json> <lastClosedT> semi
# Same rules, own files (history/semi_*.json); lists = smallCap.hist plus history/semi_seed.json (rebuilt from prices, 2026-08-28 to 12-18).
# A strong name that moves up to the filter list (its turnover grew) counts as still on, so moving up is never shown as a drop.
# Writes smallCap.exLeaders, smallCap.leaderLife and smallCap.days (the last 14 lists, for the 焦點板塊 day count). Nothing else changes.
SEMI = len(sys.argv) > 2 and sys.argv[-1] == "semi"
HIST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "history")
SEED = os.path.join(HIST, "semi_seed.json" if SEMI else "filter_seed.json")
ARCH = os.path.join(HIST, "semi_days.json" if SEMI else "filter_days.json")
LIFE = os.path.join(HIST, "semi_life.json" if SEMI else "leader_life.json")
# 2026-12-21 (user): the page no longer counts names back above EMA9 (backtest found no extra value in it); it counts names that
# made a new closing low since the drop in the last LOWDAYS bars (lowRecent): former leaders still breaking lower.
LOWDAYS = 5
STREAK, WINDOW, CAP, N, COUNT = 10, 40, None, 9, 260  # CAP None = no limit; N = EMA length (2026-12-19: 10 -> 9, the user uses EMA9 everywhere else)
AFTER, SERIES = 20, 60
EX_ON = False  # 2026-12-22 the user removed 前連榜股觀察區 from both pages: fetchlist prints nothing and build only keeps the day archives (and smallCap.days); True = compute it again
LIFE_ON = False  # 2026-12-22 the user removed 連榜股生命週期 from both pages (backtest: the day count says nothing about what follows); True = compute it again


def safe(s): return re.sub(r"[^A-Za-z0-9.]", "_", s)
def day(t): return datetime.datetime.fromtimestamp(t + 7200, datetime.timezone.utc).strftime("%Y-%m-%d")


def real_days(data):
    if SEMI: return {e["date"]: e["pass"] for e in (data.get("smallCap") or {}).get("hist") or []}
    return {e["date"]: e["symbols"] for e in data.get("history", [])}


def filter_sets(data):
    """the filter list of each day, for the semi mode"""
    out = {}
    for f in ("filter_seed.json", "filter_days.json"):
        try: x = json.load(open(os.path.join(HIST, f), encoding="utf-8"))["days"]
        except Exception: continue
        if f == "filter_days.json" and x: out = {d: v for d, v in out.items() if d < min(x)}
        out.update(x)
    out.update({e["date"]: e["symbols"] for e in data.get("history", [])})
    return {d: set(v) for d, v in out.items()}


def members(data):
    dates, sets = own_members(data)
    if SEMI:
        F = filter_sets(data)
        for i in range(1, len(sets)): sets[i] = sets[i] | (sets[i - 1] & F.get(dates[i], set()))
    return dates, sets


def own_members(data):
    days = {}
    try:
        days.update(json.load(open(SEED, encoding="utf-8"))["days"])
    except Exception as ex:
        print("leaders: no seed:", ex)
    real = {}
    try:
        real.update(json.load(open(ARCH, encoding="utf-8"))["days"])
    except Exception:
        pass
    real.update(real_days(data))
    if real:
        first = min(real)
        days = {d: v for d, v in days.items() if d < first}
        days.update(real)
    dates = sorted(days)
    return dates, [set(days[d]) for d in dates]


def candidates(data):
    dates, sets = members(data)
    if not sets: return [], 0
    today = sets[-1] | (filter_sets(data).get(dates[-1], set()) if SEMI else set()); out = []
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
    low = c[i0]; lowD = dates[i0]; lowI = i0; below3 = False; above = False; resist = None; crash = None
    for i in range(i0, len(c)):
        prev = low
        if c[i] > e[i]: above = True
        if c[i] < e[i] * 0.97: below3 = True
        if not above and below3 and i > i0 and e[i - 1] * 0.99 <= c[i - 1] < e[i - 1] and c[i] < c[i - 1]:
            resist = i
        avg = sum(abs(c[k] / c[k - 1] - 1) for k in range(i - 20, i)) / 20
        if i > i0 and c[i] / c[i - 1] - 1 <= -2 * avg and c[i] > prev:
            crash = i
        if c[i] < low: low, lowD, lowI = c[i], dates[i], i
    if crash is not None and min(c[crash:]) < min(c[i0:crash]): crash = None
    n = len(c) - 1
    r = dict(c0, close=round(c[-1], 4), sinceDrop=round((c[-1] / c[i0 - 1] - 1) * 100, 2), low=round(low, 4), lowDate=lowD,
             vsLow=round((c[-1] / low - 1) * 100, 2), vsEma=round((c[-1] / e[-1] - 1) * 100, 2), aboveEma=c[-1] > e[-1],
             reclaimed=above, resist=dates[resist] if resist is not None and n - resist < 5 and not above else None,
             crash=dates[crash] if crash is not None else None, days=n - i0 + 1, newLow=lowD == last and n - i0 >= 4, lowRecent=lowI > i0 and n - lowI < LOWDAYS,
             d52h=round((c[-1] / max(hi[-252:]) - 1) * 100, 2))
    return r


D52_MIN = -20.0


def episodes(dates, sets):
    out = []
    for s in sorted(set().union(*sets)) if sets else []:
        i = 0
        while i < len(dates):
            if s not in sets[i]: i += 1; continue
            j = i
            while j + 1 < len(dates) and s in sets[j + 1]: j += 1
            if j - i + 1 >= STREAK:
                out.append({"s": s, "onFrom": dates[i], "end": dates[j], "days": j - i + 1, "active": j == len(dates) - 1})
            i = j + 1
    return out


def life_metrics(ep, closes):
    """closes = list of (date, close), last closed bar last. None when a needed bar is missing."""
    ix = {d: k for k, (d, _) in enumerate(closes)}; c = [x[1] for x in closes]
    i0, i1 = ix.get(ep["onFrom"]), ix.get(ep["end"])
    if i0 is None or i1 is None or i1 - i0 + 1 < STREAK: return None
    # 跌出 = close on the first day off the list (the earliest close at which the drop is known); still a leader = latest close
    ie = i1 + 1 if not ep["active"] else i1
    if ie >= len(c): return None
    seg = c[i0:i1 + 1]; pk = max(range(len(seg)), key=seg.__getitem__); i10 = i0 + STREAK - 1
    pc = lambda a, b: round((a / b - 1) * 100, 2)
    m = {"s": ep["s"], "onFrom": ep["onFrom"], "end": ep["end"], "days": ep["days"], "active": ep["active"],
         "maxGain": pc(seg[pk], c[i0]), "peakDay": pk + 1, "endGain": pc(c[ie], c[i0]),
         "from10": pc(c[ie], c[i10]), "max10": pc(max(c[i10:i1 + 1]), c[i10]), "fromPeak": pc(c[ie], seg[pk])}
    if not ep["active"]:
        m["after20"] = pc(c[ie + AFTER], c[ie]) if ie + AFTER < len(c) else None
        m["final"] = m["after20"] is not None
    return m


def med(xs):
    s = sorted(x for x in xs if x is not None)
    if not s: return None
    k = len(s) // 2
    return round(s[k] if len(s) % 2 else (s[k - 1] + s[k]) / 2, 2)


def life(data, folder, last, price=None):
    """Updates history/leader_life.json and returns data.json "leaderLife". price(sym) -> closes, defaults to the fetched bars."""
    dates, sets = members(data)
    eps = episodes(dates, sets)
    try:
        cache = json.load(open(LIFE, encoding="utf-8"))
    except Exception:
        cache = {"note": "領導股生命週期 (tools/leaders.py); finished episodes kept for good", "episodes": {}}
    E = cache["episodes"]
    for ep in eps:
        k = ep["s"] + "|" + ep["onFrom"]
        if k in E and E[k].get("final") and E[k]["end"] == ep["end"]: continue
        b = price(ep["s"]) if price else [(d, c) for d, c, _ in (bars(folder, ep["s"], last) or [])]
        m = life_metrics(ep, b) if b else None
        if m: E[k] = m
        elif k in E and E[k]["end"] != ep["end"]: del E[k]  # stale entry of a run that grew
    json.dump(cache, open(LIFE, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    now = [E.get(ep["s"] + "|" + ep["onFrom"]) for ep in eps]
    act = [m for m in now if m and m["active"]]
    done = [m for m in now if m and not m["active"]]
    fin = [m for m in done if m.get("after20") is not None]
    again = sum(any(ep["s"] == m["s"] and ep["onFrom"] > m["end"] for ep in eps) for m in done)
    stats = {"n": len(done), "days": med(m["days"] for m in done), "maxGain": med(m["maxGain"] for m in done),
             "peakDay": med(m["peakDay"] for m in done), "endGain": med(m["endGain"] for m in done),
             "from10": med(m["from10"] for m in done), "from10Up": sum(m["from10"] > 0 for m in done),
             "fromPeak": med(m["fromPeak"] for m in done), "nAfter": len(fin), "after20": med(m["after20"] for m in fin),
             "after20Up": sum(m["after20"] > 0 for m in fin), "again": again, "since": dates[0] if dates else None,
             "missing": sum(1 for m in now if not m)}
    # 新舊交接: per run, how many names are leaders (10+ in a row), rising (5-9 in a row) and dropped leaders (left within the last 20 runs)
    up = filter_sets(data) if SEMI else {}
    act = [m for m in act if m["s"] not in up.get(dates[-1], ())]
    run, series = {}, []
    endIx = {}
    for ep in eps:
        if not ep["active"]: endIx.setdefault(dates.index(ep["end"]), []).append(ep["s"])
    for k, S in enumerate(sets):
        run = {s: run.get(s, 0) + 1 for s in S}
        if k >= len(sets) - SERIES:
            dropped = sum(len(endIx.get(j, [])) for j in range(max(0, k - AFTER), k))
            cnt = [v for s, v in run.items() if s not in up.get(dates[k], ())]
            series.append({"date": dates[k], "lead": sum(v >= STREAK for v in cnt), "rise": sum(5 <= v < STREAK for v in cnt), "out": dropped})
    # every finished episode that dropped within the last WINDOW runs (the page puts its numbers on the 前領導 rows)
    cut = dates[-WINDOW - 1] if len(dates) > WINDOW else ""
    recent = sorted((m for m in done if m["end"] >= cut), key=lambda m: m["end"], reverse=True)
    # 冒起中: names on the list 5-9 runs in a row today, gain from the close of their first day on the list (same base as leaders)
    rising = []
    for s, v in sorted(run.items(), key=lambda x: (-x[1], x[0])):
        if not 5 <= v < STREAK or s in up.get(dates[-1], ()): continue
        r = {"s": s, "days": v, "onFrom": dates[-v]}
        b = price(s) if price else [(d, c) for d, c, _ in (bars(folder, s, last) or [])]
        cm = dict(b or [])
        seg = [cm[d] for d in dates[-v:] if d in cm]
        if dates[-v] in cm and dates[-1] in cm and seg:
            r["gain"] = round((cm[dates[-1]] / cm[dates[-v]] - 1) * 100, 2)
            r["maxGain"] = round((max(seg) / cm[dates[-v]] - 1) * 100, 2)
        rising.append(r)
    return {"asOf": last, "rule": {"streak": STREAK, "after": AFTER}, "stats": stats,
            "active": sorted(act, key=lambda m: -m["days"]), "rising": rising, "recent": recent, "series": series}


def archive(data):
    try:
        a = json.load(open(ARCH, encoding="utf-8"))
    except Exception:
        a = {"note": "real daily filter lists (data.json history), kept beyond its 120-run limit", "days": {}}
    a["days"].update(real_days(data))
    a["days"] = dict(sorted(a["days"].items()))
    json.dump(a, open(ARCH, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


def main():
    if sys.argv[1] == "fetchlist":
        data = json.load(open(sys.argv[2], encoding="utf-8"))
        out = [x["s"] for x in candidates(data)[0]] if EX_ON else []
        dates, sets = members(data) if LIFE_ON else ([], [])
        up = filter_sets(data).get(dates[-1], set()) if SEMI and dates else set()
        out += [] if not LIFE_ON else [ep["s"] for ep in episodes(dates, sets) if ep["active"] and ep["s"] not in out and ep["s"] not in up]
        for s in out: print(s)
        return
    folder, path, last_t = sys.argv[2], sys.argv[3], int(sys.argv[4])
    last = day(last_t)
    data = json.load(open(path, encoding="utf-8"))
    if SEMI and not data.get("smallCap"): print("leaders semi: no smallCap, nothing to do"); return
    out = data["smallCap"] if SEMI else data
    if EX_ON:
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
        out["exLeaders"] = {"asOf": last, "total": len(rows), "far": len(far), "rule": {"streak": STREAK, "window": WINDOW, "ema": N, "sort": "d52h", "d52hMin": D52_MIN, "lowDays": LOWDAYS}, "n": len(ok), "lowRecent": sum(bool(r.get("lowRecent")) for r in ok),
                             "resist": sum(bool(r["resist"]) for r in ok), "above": sum(r["aboveEma"] for r in ok), "rows": rows}
    else:
        out.pop("exLeaders", None)
    try:
        archive(data)
        out.pop("leaderLife", None)
        if LIFE_ON:
            out["leaderLife"] = life(data, folder, last)
            st = out["leaderLife"]["stats"]
            print("leaderLife episodes", st["n"], "active", len(out["leaderLife"]["active"]), "no bars", st["missing"])
    except Exception as ex:
        out.pop("leaderLife", None)
        print("day archive failed:", ex)
    if SEMI:
        dd, ss = own_members(data)
        if out.get("leaderLife"): out["leaderLife"].pop("recent", None)  # not shown on the page
        out["days"] = [{"date": d, "pass": sorted(s)} for d, s in list(zip(dd, ss))[-14:][::-1]]
    json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    if not EX_ON: print("leaders", last, "day archive only"); return
    print("leaders", last, "candidates", total, "shown", len(rows), "resist", out["exLeaders"]["resist"], "aboveEMA", out["exLeaders"]["above"])


if __name__ == "__main__":
    main()
