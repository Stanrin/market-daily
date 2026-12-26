# 2026-12-23 (user): gap.html = US stocks that gapped up on heavy trading and kept going, one table per trading day.
# Conditions (user): 30-day average traded value >= 100M USD, market cap >= 1B USD, close >= 10 USD;
#   open above the previous day's high, close above the open, close in the top half of the day's range (user 12/23), traded value (close x volume) >= 2x its 50-day average.
# Run by prompts/8-gap.md. TradingView results are saved by /tmp/tvx.py into /tmp/tv/ (screener, ohlcv, pine).
#   python3 tools/gap.py date                 -> prints the US trading day to look at, or STOP if gap.json already has it
#   python3 tools/gap.py pick                 -> /tmp/tv/gap_cand.json and the ohlcv list to fetch (count 60 each, AMEX:SPY first; the stocks already on the page come last)
#   python3 tools/gap.py check DATE           -> /tmp/tv/gap_keep.json and the stocks that pass (need the Pine helper + news next)
#   python3 tools/gap.py peers                -> prints BATCH lines: each KEEP stock + its peers (from gap_info.json), for mcp-tv-get-symbol-data-batch
#   python3 tools/gap.py build DATE gap.json  -> adds the day to gap.json (reads /tmp/tv/gap_info.json written by the routine)
#     and writes gapcharts/<SAFE>.json (the big chart, same format as charts/) from get-ohlcv count 520; removes charts no longer listed
import json, os, re, sys, datetime as dt
OUT = os.environ.get("TVX_OUT", "/tmp/tv")
COLS = ["close", "high", "low", "gap", "change", "change_from_open", "Value.Traded", "AvgValue.Traded_30d", "AvgValue.Traded_60d"]
SCR = OUT + "/screener/" + "_".join(re.sub(r"[^A-Za-z0-9.]", "_", c) for c in COLS) + ".json"
HOL = {"2026-12-25", "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31", "2027-06-18", "2027-07-05", "2027-09-06", "2027-11-25",
       "2027-12-24", "2028-01-17", "2028-02-21", "2028-04-14", "2028-05-29", "2028-06-19", "2028-07-04", "2028-09-04", "2028-11-23", "2028-12-25"}
PRE, MULT, MCAP, MAXC, KEEP = 1.5, 2.0, 1.0, 50, 5  # MAXC 50: user OK with 50-100 TradingView calls a day (12/23); KEEP 5 trading days (user 12/23)
# Peers (user 12/24): Claude picks 5-8 stocks with the same main business; only those with 30-day average traded value >= PEERV count.
#   Group Move = GN or more peers whose change that day >= GK x their own ATR(14) % (user picked 12/24 after backtests/2026-12-24-gap-peer-group.md:
#   no threshold predicted later returns, so the tag only describes the day). Data: /tmp/tv/batch.json (columns close, change, Perf.1M, AvgValue.Traded_30d, ATR).
PEERV, GN, GK = 2e7, 3, 0.5
safe = lambda s: re.sub(r"[^A-Za-z0-9.]", "_", s)
load = lambda p: json.load(open(p, encoding="utf-8"))
def ohlcv(s, n=60):
    p = f"{OUT}/ohlcv/{safe(s)}__{n}.json"
    if not os.path.exists(p): return None
    b = load(p)["bars"]
    if isinstance(b, dict): b = [dict(t=t, o=o, h=h, l=l, c=c, v=v) for t, o, h, l, c, v in zip(b["t"], b["o"], b["h"], b["l"], b["c"], b["v"])]
    for x in b: x["d"] = (dt.datetime.fromtimestamp(x["t"], dt.timezone.utc) - dt.timedelta(hours=5)).strftime("%Y-%m-%d")
    return b, load(p).get("description") or ""
def peers(r, i, bat, bad):
    ps = i.get("peers")
    if not ps: bad.append(r["s"] + " (no peers)"); return None, None
    me = bat.get(r["s"]) or {}
    if not me.get("close") or abs(me["close"] / r["close"] - 1) > 0.005: bad.append(r["s"] + " (peer data not for this day)"); return None, None
    out = [{"s": s, "chg": round(bat[s]["change"], 1), "m1": None if bat[s].get("Perf.1M") is None else round(bat[s]["Perf.1M"], 1), "atr": round(bat[s]["ATR"] / bat[s]["close"] * 100, 1)}
           for s in dict.fromkeys(ps) if s != r["s"] and (bat.get(s) or {}).get("change") is not None and bat[s].get("ATR") and bat[s].get("close") and (bat[s].get("AvgValue.Traded_30d") or 0) >= PEERV]
    out.sort(key=lambda p: -p["chg"]); used = {p["s"] for p in out}
    r["peerout"] = [s for s in dict.fromkeys(ps) if s != r["s"] and s not in used]  # picked but not counted: traded value too low or no data (shown on the card)
    return out, sum(p["chg"] >= GK * p["atr"] for p in out) >= GN
def levels(r, b, D):  # 2026-12-26 (user): first-day low and the AVWAP anchored at the gap day D, from daily bars ((h+l+c)/3 x volume) up to the newest close; brk = first later day that traded below that low = the setup is over (已失效), then no AVWAP any more (user 12/26) and it is not fetched again
    x = [p for p in b if p["d"] >= D]; v = sum(p["v"] or 0 for p in x)
    if not x or x[0]["d"] != D or not v: return False
    r.update(low=round(x[0]["l"], 2), avw=round(sum((p["h"] + p["l"] + p["c"]) / 3 * (p["v"] or 0) for p in x) / v, 2), avwd=x[-1]["d"], brk=next((p["d"] for p in x[1:] if p["l"] < x[0]["l"]), None))
    if r["brk"]: r.update(avw=None, avwd=None)
    return True
def older(D):  # the stocks of the earlier days that stay on the page together with day D
    g = load("gap.json") if os.path.exists("gap.json") else {"days": []}
    return [r["s"] for d in [x for x in g["days"] if x["date"] < D][:KEEP - 1] for r in d["rows"] if not r.get("brk")]
def tday():  # the last NYSE trading day before today's Hong Kong date
    d = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=8)).date() - dt.timedelta(days=1)
    while d.weekday() > 4 or d.isoformat() in HOL: d -= dt.timedelta(days=1)
    return d.isoformat()
def main(a):
    if a[0] == "date":
        g = load("gap.json") if os.path.exists("gap.json") else {"days": []}
        d = tday(); print("STOP gap.json already has " + d if any(x["date"] == d for x in g["days"]) else d)
    elif a[0] == "pick":
        rows = load(SCR)["data"]["rows"]; c = []
        for r in rows:
            base = r.get("AvgValue.Traded_60d") or r.get("AvgValue.Traded_30d")
            if base and r.get("Value.Traded") and r["Value.Traded"] >= PRE * base and (r.get("close") or 0) >= 10: c.append((r["Value.Traded"] / base, r["symbol"]))
        c = [s for _, s in sorted(c, reverse=True)]
        if len(c) > MAXC: print("NOTE", len(c), "candidates, only the", MAXC, "with the biggest traded value multiple are checked")
        c = c[:MAXC]; json.dump(c, open(OUT + "/gap_cand.json", "w"))
        print("screener rows", len(rows), "candidates", len(c)); print("OHLCV count 60:", json.dumps(list(dict.fromkeys(["AMEX:SPY"] + c + older(tday())))))
    elif a[0] == "check":
        D = a[1]; spy = ohlcv("AMEX:SPY")
        if not spy or spy[0][-1]["d"] != D: print("PROBLEM SPY's last bar is", spy and spy[0][-1]["d"], "not", D, "- TradingView not updated yet; nothing written"); sys.exit(1)
        keep, miss = [], []
        for s in load(OUT + "/gap_cand.json"):
            x = ohlcv(s)
            if not x or x[0][-1]["d"] != D: miss.append(s); continue
            b, name = x; t, y = b[-1], b[-2]; prev = b[-51:-1] if len(b) >= 51 else b[:-1]
            avg = sum(p["c"] * p["v"] for p in prev) / len(prev) if len(prev) >= 10 else None
            val = t["c"] * t["v"]
            if avg and t["o"] > y["h"] and t["c"] > t["o"] and t["h"] > t["l"] and (t["c"] - t["l"]) >= 0.5 * (t["h"] - t["l"]) and val >= MULT * avg:
                keep.append({"s": s, "name": name, "high": round(t["h"], 2), "close": round(t["c"], 2), "gap": round((t["o"] / y["c"] - 1) * 100, 1), "gapl": round((t["l"] / y["h"] - 1) * 100, 1), "chg": round((t["c"] / y["c"] - 1) * 100, 1),
                             "fromOpen": round((t["c"] / t["o"] - 1) * 100, 1), "mult": round(val / avg, 1), "val": round(val / 1e8, 1), "short": len(prev) < 50})
        keep.sort(key=lambda r: -r["chg"]); json.dump(keep, open(OUT + "/gap_keep.json", "w"), ensure_ascii=False)
        if miss: print("PROBLEM no", D, "bar for", " ".join(miss))
        print("KEEP", json.dumps([r["s"] for r in keep]))
    elif a[0] == "peers":
        info = load(OUT + "/gap_info.json") if os.path.exists(OUT + "/gap_info.json") else {}; syms = []
        for r in load(OUT + "/gap_keep.json"):
            for s in [r["s"]] + list((info.get(r["s"]) or {}).get("peers") or []):
                if s not in syms: syms.append(s)
        for k in range(0, len(syms), 50): print("BATCH", json.dumps(syms[k:k + 50]))
    elif a[0] == "build":
        D, path = a[1], a[2]; keep = load(OUT + "/gap_keep.json"); info = load(OUT + "/gap_info.json") if os.path.exists(OUT + "/gap_info.json") else {}
        rows, bad = [], []
        bat = load(OUT + "/batch.json") if os.path.exists(OUT + "/batch.json") else {}
        CD = os.path.join(os.path.dirname(os.path.abspath(path)), "gapcharts"); os.makedirs(CD, exist_ok=True)
        for r in keep:
            p = f"{OUT}/pine/{safe(r['s'])}.json"; cap = None
            pl = (load(p).get("last_values") or {}).get("plots", {}) if os.path.exists(p) else {}; cap = pl.get("plot_5"); d52 = pl.get("plot_1")
            if cap is None: bad.append(r["s"] + " (no market cap)"); continue
            if cap < MCAP: continue
            i = info.get(r["s"]) or {}
            if not i.get("why"): bad.append(r["s"] + " (no gap_info)")
            b = ohlcv(r["s"], 520)
            if not b: bad.append(r["s"] + " (no chart)")
            else:
                b = [x for x in b[0] if x["d"] <= D]
                json.dump({"s": r["s"], **{k: [x[k] for x in b] for k in ("t", "o", "h", "l", "c", "v")}}, open(f"{CD}/{safe(r['s'])}.json", "w"), separators=(",", ":"))
            x = ohlcv(r["s"])
            if not x or not levels(r, [p for p in x[0] if p["d"] <= D], D): bad.append(r["s"] + " (AVWAP not updated)")
            pr, grp = peers(r, i, bat, bad)
            rows.append(dict(r, peers=pr, grp=grp, cap=round(cap, 1), d52h=None if d52 is None else round(d52, 1), sector=i.get("sector", ""), sub=i.get("sub", ""), why=i.get("why", ""), src=(i.get("src") or [])[:2]))
        g = load(path) if os.path.exists(path) else {"days": []}
        g["days"] = sorted([x for x in g["days"] if x["date"] != D] + [{"date": D, "rows": rows}], key=lambda x: x["date"], reverse=True)[:KEEP]
        for d in g["days"]:  # the earlier days' stocks: AVWAP up to D
            for r in [q for q in d["rows"] if d["date"] < D and not q.get("brk")]:
                x = ohlcv(r["s"]); b = [p for p in x[0] if p["d"] <= D] if x else []
                if not b or b[-1]["d"] != D or not levels(r, b, d["date"]): bad.append(r["s"] + " (AVWAP not updated)")
        g["updated"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        json.dump(g, open(path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        want = {safe(r["s"]) + ".json" for d in g["days"] for r in d["rows"]}
        for f in os.listdir(CD):
            if f.endswith(".json") and f not in want: os.remove(f"{CD}/{f}")
        if bad: print("PROBLEM", "; ".join(bad))
        print("gap", D, len(rows), "rows:", " ".join(r["s"] for r in rows))
if __name__ == "__main__": main(sys.argv[1:])
