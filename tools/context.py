import json, sys, os, datetime
# usage: python3 context.py <data.json> <liq.json> <old data.json or -> <charts folder>
dpath, lpath, opath, cdir = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
d = json.load(open(dpath, encoding="utf-8"))
liq = json.load(open(lpath, encoding="utf-8"))
old = json.load(open(opath, encoding="utf-8")) if opath != "-" and os.path.exists(opath) else {}
td = d["tradingDate"]
R = lambda x: None if x is None else round(x, 2)

def pct(a, b):
    return None if a is None or b in (None, 0) else (a / b - 1) * 100

# 2026-12-14 (user): the indexes are now NDX, SPX, DJI (index tickers with dollar volume) plus IWM; QQQ/VOO only as a fallback
# for an older data.json. BENCH = the index every "vs" number is measured against (NDX; QQQ before 2026-12-14).
IDX = ("NDX", "SPX", "DJI", "IWM", "QQQ", "VOO")
BENCH = next((x for x in d.get("market", []) if x.get("label") == "NDX"), None) or next((x for x in d.get("market", []) if x.get("label") == "QQQ"), {})
def cfile(s): return "".join(ch if ch.isalnum() or ch == "." else "_" for ch in s) + ".json"
# VOLUME SKIP DAYS (2026-12-21, user): volume on these days is mechanical (options/futures expiry and index-fund rebalancing,
# Russell reconstitution, half-day sessions), so it never makes a 派發日 or a 跟進日, and the next day's volume is compared with the
# last normal day before it. Same list in index.html (volSkip) and prompts/5-opus.md.
def _easter(y):
    a, b, c = y % 19, y // 100, y % 100; d, e = b // 4, b % 4; f = (b + 8) // 25; g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30; i, k = c // 4, c % 4; l = (32 + 2 * e + 2 * i - h - k) % 7; m = (a + 11 * h + 22 * l) // 451
    return datetime.date(y, (h + l - 7 * m + 114) // 31, (h + l - 7 * m + 114) % 31 + 1)
def vol_skip(ds):
    y, m, dd = int(ds[:4]), int(ds[5:7]), int(ds[8:10]); x = datetime.date(y, m, dd); wd = x.weekday()  # Mon 0 .. Fri 4
    hol = lambda z: z == _easter(z.year) - datetime.timedelta(days=2) or (z.month == 6 and z.day == 19 and z.year >= 2022)
    if wd == 4 and 15 <= dd <= 21 and not hol(x): return "期權結算日"  # 3rd Friday: monthly expiry; Mar/Jun/Sep/Dec also index rebalancing
    nx = x + datetime.timedelta(days=1)
    if wd == 3 and 15 <= nx.day <= 21 and hol(nx): return "期權結算日"  # 3rd Friday is a holiday: expiry moves to Thursday
    if m == 6 and wd == 4 and dd + 7 > 30: return "Russell 重組日"  # last Friday of June
    if m == 12 and y >= 2026 and wd == 4 and 8 <= dd <= 14: return "Russell 重組日"  # second Friday of December, from 2026
    if m == 11 and wd == 4 and 23 <= dd <= 29: return "半日市"  # day after Thanksgiving
    if (m == 12 and dd == 24 and wd <= 4) or (m == 7 and dd == 3 and wd <= 3): return "半日市"
    return None
def _ds(ts): return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%Y-%m-%d")
def vol_up(t, v, i):
    """volume of bar i above the last normal day's volume before it; False on a skip day"""
    if vol_skip(_ds(t[i])) or not v[i]: return False
    j = i - 1
    while j >= 0 and vol_skip(_ds(t[j])): j -= 1
    return j >= 0 and bool(v[j]) and v[i] > v[j]
IDXF = [(cfile(it["s"]), it["label"]) for it in d.get("market", []) if it.get("label") in IDX]
# 1. index key levels (NDX, SPX, DJI, IWM)
levels = []
for it in d.get("market", []):
    if it.get("label") not in IDX: continue
    c = it.get("close")
    lines = [("EMA9", it.get("ema9")), ("EMA21", it.get("ema21")), ("SMA50", it.get("sma50")), ("SMA200", it.get("sma200")), ("年線", it.get("yav"))]
    fn = os.path.join(cdir, "".join(ch if ch.isalnum() or ch == "." else "_" for ch in it["s"]) + ".json")
    if os.path.exists(fn):
        ch = json.load(open(fn, encoding="utf-8"))
        days = [datetime.datetime.fromtimestamp(t, datetime.timezone.utc).date() for t in ch["t"]]
        last = days[-1]
        mo = next((o for dd, o in zip(days, ch["o"]) if (dd.year, dd.month) == (last.year, last.month)), None)
        qo = next((o for dd, o in zip(days, ch["o"]) if (dd.year, (dd.month - 1) // 3) == (last.year, (last.month - 1) // 3)), None)
        lines += [("MO", mo), ("QO", qo)]
    rows = [{"name": n, "v": round(v, 4), "dist": R(pct(c, v))} for n, v in lines if v is not None and c is not None]
    # 2026-12-18 用戶：MO／QO 唔算支持或阻力，只係短線值得留意嘅位；支持／阻力只用均線
    ma = [x for x in rows if x["name"] not in ("MO", "QO")]
    below = [x for x in ma if x["v"] <= c]
    above = [x for x in ma if x["v"] > c]
    levels.append({"s": it["s"], "label": it["label"], "close": c, "lines": sorted(rows, key=lambda x: -x["v"]),
                   "support": max(below, key=lambda x: x["v"]) if below else None,
                   "resistance": min(above, key=lambda x: x["v"]) if above else None,
                   "supportsBelow": len(below), "linesAbove": len(above)})
d["keyLevels"] = levels

# 2. breadth (領導股廣度). Since 2026-12-10 (the user) on a rolling list: every stock in the Liquid list on any of the last
#    20 trading days (/tmp/liqseen.json from ROLL), so names that drop out of Liquid still count for 20 days; names no longer in
#    Liquid take close, EMA21 and SMA50 from the STEP 4D screener file. If any of them is missing, fall back to today's Liquid list.
import os
seen = json.load(open("/tmp/liqseen.json", encoding="utf-8")) if os.path.exists("/tmp/liqseen.json") else {}
bpx = {s: liq[s] for s in d.get("liquid", []) if s in liq}
spath = "/tmp/tv/screener/name_close_EMA21_SMA50.json"
if os.path.exists(spath):
    for r in json.load(open(spath, encoding="utf-8"))["data"]["rows"]:
        if r.get("symbol") in seen and r["symbol"] not in bpx:
            bpx[r["symbol"]] = {"close": r.get("close"), "ema21": r.get("EMA21"), "sma50": r.get("SMA50")}
liqn = len([s for s in d.get("liquid", []) if s in liq])
if seen and all(s in bpx for s in seen):
    uni, basis = list(seen), "roll20"
    d["liqSeen"] = seen
else:
    uni, basis = [s for s in d.get("liquid", []) if s in liq], "liquid"
    if seen: print("breadth: rolling list incomplete, missing", [s for s in seen if s not in bpx])
    if old.get("liqSeen"): d["liqSeen"] = old["liqSeen"]
# 2026-12-11 fix: uni (rolling list) is ONLY for breadth; names that left Liquid have no liq.json values, so sector strength
# and the daily record use today's Liquid list (luni). Using uni there raised KeyError NASDAQ:ENTG on the first roll20 day.
luni = [s for s in d.get("liquid", []) if s in liq]
e21 = [s for s in uni if bpx[s].get("close") is not None and bpx[s].get("ema21") is not None]
s50 = [s for s in uni if bpx[s].get("close") is not None and bpx[s].get("sma50") is not None]
ae = sum(1 for s in e21 if bpx[s]["close"] > bpx[s]["ema21"])
asm = sum(1 for s in s50 if bpx[s]["close"] > bpx[s]["sma50"])
today = {"date": td, "basis": basis, "n": len(uni), "liqN": liqn, "e21": ae, "e21n": len(e21), "s50": asm, "s50n": len(s50),
         "pctE21": R(ae / len(e21) * 100) if e21 else None, "pctS50": R(asm / len(s50) * 100) if s50 else None}
s5 = (d.get("gauge") or {}).get("s5fi") or {}  # 全市場廣度 INDEX:S5FI (2026-12-08)
today["s5fi"] = s5.get("v")
n1 = (d.get("gauge") or {}).get("ndfi") or {}  # NQ 廣度 INDEX:NDFI (2026-12-22: was never written to the daily record)
if n1.get("v") is not None: today["ndfi"] = n1["v"]
r2 = (d.get("gauge") or {}).get("r2fi") or {}  # IWM 廣度 INDEX:R2FI (2026-12-23, the user)
if r2.get("v") is not None: today["r2fi"] = r2["v"]
# 2b. Semi-Liquid breadth (2026-12-21, the user): same rule as Liquid - every name in the Semi-Liquid list on any of the last
#     20 trading days (data.json semiSeen), share above EMA21. Prices come from the STEP 4F screener file. Skipped (no number)
#     when no smallCap or when fewer than 90% of the names have prices.
semi_obj = None
_sc = d.get("smallCap") or {}
_snow = list(_sc.get("pass", [])) + list(_sc.get("rest", []))
if _snow:
    _days = [td] + [h["date"] for h in old.get("breadthHist", []) if h.get("date") != td][:19]
    sseen = {s: v for s, v in (old.get("semiSeen") or {}).items() if v in _days}
    for s in _snow: sseen[s] = td
    d["semiSeen"] = sseen
    _sp = "/tmp/tv/screener/name_close_EMA21_SMA50_EMA9.json"
    _px = {r.get("symbol"): r for r in json.load(open(_sp, encoding="utf-8"))["data"]["rows"]} if os.path.exists(_sp) else {}
    _ok = [s for s in sseen if s in _px and _px[s].get("close") is not None and _px[s].get("EMA21") is not None]
    if _ok and len(_ok) >= 0.9 * len(sseen):
        _up = sum(1 for s in _ok if _px[s]["close"] > _px[s]["EMA21"])
        today["semi"] = R(_up / len(_ok) * 100)
        semi_obj = {"pct": today["semi"], "e21": _up, "e21n": len(_ok), "n": len(sseen)}
    else:
        print("semi breadth skipped:", len(_ok), "of", len(sseen), "have prices")
elif old.get("semiSeen"):
    d["semiSeen"] = old["semiSeen"]
hist = [today] + [h for h in old.get("breadthHist", []) if h.get("date") != td]
hist = hist[:60]
d["breadthHist"] = hist
wk = hist[5] if len(hist) > 5 and hist[5].get("basis", "liquid") == basis else None  # never compare across the two bases
d["breadth"] = dict(today, weekAgo=({"date": wk["date"], "pctE21": wk["pctE21"], "pctS50": wk["pctS50"], "n": wk["n"], "liqN": wk.get("liqN", wk["n"])} if wk else None),
                    missing=len(d.get("liquid", [])) - liqn)
d["breadth"]["s5fiWeekAgo"] = s5.get("wk")
if n1.get("v") is not None: d["breadth"]["ndfiWeekAgo"] = n1.get("wk")
if r2.get("v") is not None: d["breadth"]["r2fiWeekAgo"] = r2.get("wk")
d["breadth"].pop("semi", None)
if semi_obj:
    semi_obj["weekAgo"] = hist[5].get("semi") if len(hist) > 5 else None
    d["breadth"]["semi"] = semi_obj
print("semi breadth", semi_obj)

# 3. setup success
h = [set(x["symbols"]) for x in d.get("history", [])]
hd = [x["date"] for x in d.get("history", [])]

def stats(start, win=10):
    if len(h) < start + 2: return None
    ent = keep = fast = 0
    for i in range(start, min(start + win, len(h) - 1)):
        for s in h[i] - h[i + 1]:
            ent += 1
            keep += s in h[start]
            fast += any(s not in h[j] for j in range(max(start, i - 3), i))
    return {"asOf": hd[start], "days": min(win, len(h) - 1 - start), "entered": ent, "stillIn": keep, "failedFast": fast,
            "rate": R(keep / ent * 100) if ent else None}

filt = set(x["s"] for x in d.get("filter", {}).get("items", []))
rh = [s for s in d.get("liquid", []) if s in liq and liq[s].get("barsSinceHigh") is not None and liq[s]["barsSinceHigh"] <= 20]
pb = set(x["s"] for x in d.get("pullbacks", []))
d["setups"] = {"recent": stats(0), "weekAgo": stats(5) if len(h) >= 7 else None,
               "recentHighs": len(rh), "holding": sum(1 for s in rh if s in filt),
               "pulledBack": sum(1 for s in rh if s in pb),
               "otherMiss": sum(1 for s in rh if s not in filt and s not in pb)}
# 4. earnings: NYSE trading days after tradingDate up to the earnings date
HOL = {"2026-01-01","2026-01-19","2026-02-16","2026-04-03","2026-05-25","2026-06-19","2026-07-03","2026-09-07","2026-11-26","2026-12-25",
       "2027-01-01","2027-01-18","2027-02-15","2027-03-26","2027-05-31","2027-06-18","2027-07-05","2027-09-06","2027-11-25","2027-12-24",
       "2028-01-17","2028-02-21","2028-04-14","2028-05-29","2028-06-19","2028-07-04","2028-09-04","2028-11-23","2028-12-25"}
def tdays(a, b):
    a, b = datetime.date.fromisoformat(a), datetime.date.fromisoformat(b)
    if b <= a: return 0
    n, x = 0, a
    while x < b:
        x += datetime.timedelta(days=1)
        if x.weekday() < 5 and x.isoformat() not in HOL: n += 1
    return n
for grp in (d.get("market", []), d.get("portfolio", []), d.get("mag7", []), d.get("filter", {}).get("items", [])):
    for it in grp:
        it["earnTD"] = tdays(td, it["earn"]) if it.get("earn") else None
        it["tight"] = it.get("tr") is not None and it.get("rng10") is not None and it["tr"] <= 0.75 and it["rng10"] <= 3
for it in d.get("filter", {}).get("items", []):
    c = it.get("close")
    it["grace"] = c is not None and it.get("ema21") is not None and c <= it["ema21"]  # 條件 5: EMA21 since 2026-12-24 (EMA9 before); the 52W-high line counts only for entering since 2026-12-26

# 5. distribution days (NDX, SPX, DJI, IWM from their chart files)
def dist(t, c, v, label):
    t, c, v = t[-26:], c[-26:], v[-26:]
    days = []
    for i in range(1, len(c)):
        if c[i - 1] and c[i] / c[i - 1] - 1 <= -0.002 and vol_up(t, v, i):
            if not any(x >= c[i] * 1.05 for x in c[i + 1:]):
                days.append(datetime.datetime.fromtimestamp(t[i], datetime.timezone.utc).strftime("%Y-%m-%d"))
    last = datetime.datetime.fromtimestamp(t[-1], datetime.timezone.utc).strftime("%Y-%m-%d")
    return {"label": label, "count": len(days), "today": bool(days) and days[-1] == last, "dates": days, "asOf": last}
dd = []
for fn, label in IDXF:
    f = os.path.join(cdir, fn)
    if os.path.exists(f):
        q = json.load(open(f, encoding="utf-8")); dd.append(dist(q["t"], q["c"], q["v"], label))
d["distribution"] = dd
_nd = os.path.join(cdir, "NASDAQ_NDX.json")
if os.path.exists(_nd):  # skip days among the last 60 NDX bars, for the text routine
    _t = json.load(open(_nd, encoding="utf-8"))["t"][-60:]
    d["volSkip"] = [{"date": _ds(x), "why": vol_skip(_ds(x))} for x in _t if vol_skip(_ds(x))]

# 6. rank moves: rank = place in the filter list by distance to the 52W high (closest = 1), today vs the OLD data.json
def ranks(items):
    xs = sorted([x for x in items if x.get("d52h") is not None], key=lambda x: -x["d52h"])
    return {x["s"]: (i + 1, x["d52h"]) for i, x in enumerate(xs)}
nowR = ranks(d.get("filter", {}).get("items", []))
oldR = ranks(old.get("filter", {}).get("items", [])) if old.get("tradingDate") != td else {}
mv = [{"s": k, "from": oldR[k][0], "to": v[0], "move": oldR[k][0] - v[0], "d52hFrom": R(oldR[k][1]), "d52hTo": R(v[1])}
      for k, v in nowR.items() if k in oldR]
d["rankMoves"] = {"n": len(nowR), "prevDate": old.get("tradingDate") if oldR else None,
                  "up": sorted([x for x in mv if x["move"] >= 5], key=lambda x: -x["move"])[:3],
                  "down": sorted([x for x in mv if x["move"] <= -5], key=lambda x: x["move"])[:3]}
# 7. market state (backtested 2007-2026 on QQQ; rechecked on NDX 2026-12-14): 升市 / 升市受壓 / 調整中 (rally attempt + follow-through day)
# SEED: on 2026-12-14 the panel moved from QQQ/VOO to NDX/SPX. The state carried on that day is the one QQQ/VOO had
# reached at the 2026-12-11 close, and NDX/SPX bars only move it from the next day on (so "since"/low/rally day keep
# the QQQ/VOO start dates). NDX alone would have read an FTD on 11/30 (volume vs the 11/27 half day) and restarted 12/01.
# 2026-12-14 (user, second request): NDX's seed moved to 2026-12-10 (QQQ's state that day: rally day 13) so 12/11 is judged by
# the PAIR rule below: NDX met the follow-through day on 12/11 (+1.28%, volume up) but QQQ did not (+1.26%, volume down).
SEED = {"NDX": {"asOf": "2026-12-10", "state": "調整中", "since": "2026-11-12", "why": "跌穿 SMA50", "lowDate": "2026-11-20", "rd": 13},
        "SPX": {"asOf": "2026-12-11", "state": "調整中", "since": "2026-11-02", "why": "跌穿 SMA50", "lowDate": "2026-11-20", "rd": 14}}
# PAIR (2026-12-14, user): an NDX follow-through day counts only when NDX AND QQQ both meet it on the same day
# (close up 1.25% or more and volume above the previous day). charts/NASDAQ_QQQ.json is kept by the data routine for this.
# When only one of them meets it, the day is not a follow-through day and "ftdMiss" names the one that fell short.
# 2026-12-19 (user): SPX follows the same pair rule with VOO (charts/AMEX_VOO.json, kept by the data routine from that day).
# Yahoo check: VOO also met it on 2026-12-18 (+1.48%, volume up), so SPX's 12/18 follow-through day stands.
PAIR = {"NDX": ("QQQ", "NASDAQ:QQQ"), "SPX": ("VOO", "AMEX:VOO")}
def ftd_ok(t, c, v):
    D = lambda i: datetime.datetime.fromtimestamp(t[i], datetime.timezone.utc).strftime("%Y-%m-%d")
    return {D(i): bool(c[i - 1] and c[i] / c[i - 1] - 1 >= 0.0125 and vol_up(t, v, i)) for i in range(1, len(c))}
def mstate(t, c, l, v, label, pair=None):
    n = len(c)
    if n < 300: return None
    def sma(x, p): return [sum(x[i - p + 1:i + 1]) / p if i >= p - 1 else None for i in range(len(x))]
    s50, e21, e = sma(c, 50), [], None
    for x in c: e = x if e is None else x * 2 / 22 + e * 20 / 22; e21.append(e)
    def dc(i):
        k = 0
        for j in range(max(1, i - 24), i + 1):
            if c[j] / c[j - 1] - 1 <= -0.002 and vol_up(t, v, j) and max(c[j + 1:i + 1] or [0]) < c[j] * 1.05: k += 1
        return k
    D = lambda i: datetime.datetime.fromtimestamp(t[i], datetime.timezone.utc).strftime("%Y-%m-%d")
    st, low, rd, since, ftd, why, miss = "升市", None, 0, None, None, None, None
    # 2026-12-18 (user, backtests/2026-12-18-ftd-exit.md): rules unchanged, but when a 升市 that began with a follow-through day is
    # undone, "ftdUndone" keeps that FTD date while the rally attempt still runs from the reset day's low (cleared by a new low or
    # by 升市), so the page and the text can say the FTD came but did not hold, instead of "no FTD yet"
    und = None
    pl = PAIR.get(label, (None,))[0]
    start = n - 260
    sd, ix = SEED.get(label), {D(k): k for k in range(n)}
    if sd and sd["asOf"] in ix and sd["since"] in ix and sd["lowDate"] in ix:
        st, why, rd, ftd = sd["state"], sd["why"], sd["rd"], None
        since, low, start = ix[sd["since"]], ix[sd["lowDate"]], ix[sd["asOf"]] + 1
    for i in range(start, n):
        bad = c[i] < s50[i] and e21[i] < s50[i]
        dd = c[i] / max(c[max(0, i - 251):i + 1]) - 1
        if st in ("升市", "升市受壓"):
            if bad or dd <= -0.08:
                und = ftd
                st, low, rd, since, ftd = "調整中", i, 0, i, None
                why = ("跌穿 SMA50" if c[i - 1] >= s50[i - 1] else "低過 SMA50") if bad else "由 52 週高位跌 8%"  # 2026-12-26: a day that was already below did not "fall through" it
            else:
                st = "升市受壓" if dc(i) >= 6 else "升市"
        else:
            if l[i] < l[low]: low, rd, und = i, 0, None
            elif rd == 0 and c[i] > c[i - 1]: rd = 1
            elif rd > 0: rd += 1
            own = c[i] / c[i - 1] - 1 >= 0.0125 and vol_up(t, v, i)
            oth = None if pl is None else (pair or {}).get(D(i))
            need = own if pl is None else bool(own and oth)
            if rd >= 4 and need:
                st, rd, since, ftd = "升市", 0, i, i
            elif rd >= 4 and pl is not None and (own or oth):
                if i == n - 1: miss = (pl + ("（冇數據）" if oth is None else "")) if own else label
            elif c[i] > s50[i] and e21[i] > s50[i]:
                st, rd, since, ftd = "升市", 0, i, None
    i = n - 1
    return {"label": label, "state": st, "since": D(since) if since is not None else None,
            "why": why if st == "調整中" else None,
            "low": round(l[low], 4) if st == "調整中" else None, "lowDate": D(low) if st == "調整中" else None,
            # lowTrue (2026-12-26): is it the lowest price of the last 60 days? False = only the day the count runs from, so never call it a 低位
            "lowTrue": l[low] <= min(l[max(0, low - 60):low + 1]) if st == "調整中" else None,
            "rallyDay": rd if st == "調整中" else None, "ftdToday": ftd == i, "ftdDate": D(ftd) if ftd is not None else None,
            "ftdMiss": miss, "ftdPair": pl,
            "dist": dc(i), "distToday": c[i] / c[i - 1] - 1 <= -0.002 and vol_up(t, v, i), "volSkip": vol_skip(D(i)),
            "vsSma50": R((c[i] / s50[i] - 1) * 100), "ema21AboveSma50": e21[i] > s50[i], "chg": R((c[i] / c[i - 1] - 1) * 100),
            "ftdUndone": D(und) if st == "調整中" and und is not None else None,
            "offHigh": R((c[i] / max(c[max(0, i - 251):i + 1]) - 1) * 100)}
ms = []
for fn, label in IDXF:
    f = os.path.join(cdir, fn)
    if os.path.exists(f):
        q = json.load(open(f, encoding="utf-8"))
        pr = None
        if label in PAIR:
            pf = os.path.join(cdir, cfile(PAIR[label][1]))
            if os.path.exists(pf): pq = json.load(open(pf, encoding="utf-8")); pr = ftd_ok(pq["t"], pq["c"], pq["v"])
            else: print("PROBLEM marketState: " + PAIR[label][1] + " chart missing, " + label + " follow-through day cannot be confirmed")
        m = mstate(q["t"], q["c"], q["l"], q["v"], label, pr)
        if m: ms.append(m)
d["marketState"] = ms

# 9. sector strength across today's Liquid list (median of the members of each sector), vs NDX (keys still named vsQqq*), with history; never breaks the rest
try:
    lsec = d.get("liquidSectors", {})
    qi = BENCH
    def med(v):
        v = sorted(x for x in v if x is not None)
        n = len(v)
        return None if not n else (v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2)
    groups = {}
    for s in luni:
        groups.setdefault(lsec.get(s) or "未分類", []).append(s)
    srows = []
    for k, ss in groups.items():
        e = [s for s in ss if liq[s].get("close") is not None and liq[s].get("ema21") is not None]
        srows.append({"sector": k, "n": len(ss), "inFilter": sum(1 for s in ss if s in filt),
                      "chg": R(med([liq[s].get("chg") for s in ss])), "perf20": R(med([liq[s].get("perf20") for s in ss])),
                      "pctE21": R(sum(1 for s in e if liq[s]["close"] > liq[s]["ema21"]) / len(e) * 100) if e else None})
    qc, qp = qi.get("chg"), qi.get("perf20")
    qa = qi.get("atrp") if (qi.get("atrp") or 0) > 0 else None
    d["sectorPerfMethod"] = "own" if qa else "old"
    shist = [{"date": td, "s": {x["sector"]: [x["chg"], x["perf20"], x["pctE21"]] for x in srows}}] + [h for h in old.get("sectorHist", []) if h.get("date") != td]
    shist = shist[:60]
    d["sectorHist"] = shist
    for x in srows:
        x["vsQqq1"] = R(x["chg"] - qc) if x["chg"] is not None and qc is not None else None
        x["vsQqq20"] = R(x["perf20"] - qp) if x["perf20"] is not None and qp is not None else None
        # 2026-12-10 user: high-volatility sectors (tech) naturally show bigger 20-day gaps; vol-adjusted = median over members
        # of (member 20-day % - NDX 20-day %) / member ATR%, i.e. how many of its own average daily ranges it beat NDX by
        # 2026-12-15 (user): each stock and NDX measured in their own daily swings = member 20-day % / member ATR% minus
        # NDX 20-day % / NDX ATR%; the old form added |NDX%| / member ATR% when NDX fell, lifting quiet sectors (backtests/2026-12-15-etf-rank.md).
        # Falls back to the old form only if NDX's ATR% is missing.
        z = [(liq[s]["perf20"] / liq[s]["atrp"] - qp / qa) if qa else (liq[s]["perf20"] - qp) / liq[s]["atrp"]
             for s in groups[x["sector"]] if qp is not None and liq[s].get("perf20") is not None and (liq[s].get("atrp") or 0) > 0]
        x["rsAdj20"] = R(med(z)) if z else None
        x["atrp"] = R(med([liq[s].get("atrp") for s in groups[x["sector"]]]))
        last5 = [h["s"].get(x["sector"]) for h in shist[:5]]
        x["chg5"] = R(sum(v[0] for v in last5)) if len(last5) == 5 and all(v and v[0] is not None for v in last5) else None
        wk = shist[5]["s"].get(x["sector"]) if len(shist) > 5 else None
        x["pctE21WeekAgo"] = wk[2] if wk else None
    sk = lambda x: x["rsAdj20"] if x.get("rsAdj20") is not None else (x["vsQqq20"] / 3 if x["vsQqq20"] is not None else -999)
    d["sectorPerf"] = sorted(srows, key=lambda x: -sk(x))
    print("sectorPerf", [(x["sector"], x["n"], x["chg"], x["vsQqq20"], x["rsAdj20"], x["atrp"], x["pctE21"]) for x in d["sectorPerf"]])
except Exception as ex:
    print("sectorPerf error (left out):", ex)
# 9b. the same by 細分行業 (tags.json sub), since Liquid takes 資訊科技 only (2026-12-22, the user)
try:
    _sub = json.load(open("tags.json", encoding="utf-8")).get("sub", {}); g2 = {}
    for s in luni: g2.setdefault(_sub.get(s) or "未分類", []).append(s)
    sp = []
    for k, ss in g2.items():
        e = [s for s in ss if liq[s].get("close") is not None and liq[s].get("ema21") is not None]
        c1, p20 = med([liq[s].get("chg") for s in ss]), med([liq[s].get("perf20") for s in ss])
        z = [liq[s]["perf20"] / liq[s]["atrp"] - qp / qa for s in ss if qa and qp is not None and liq[s].get("perf20") is not None and (liq[s].get("atrp") or 0) > 0]
        sp.append({"sub": k, "n": len(ss), "inFilter": sum(1 for s in ss if s in filt), "chg": R(c1), "perf20": R(p20),
                   "pctE21": R(sum(1 for s in e if liq[s]["close"] > liq[s]["ema21"]) / len(e) * 100) if e else None,
                   "vsQqq1": R(c1 - qc) if c1 is not None and qc is not None else None, "vsQqq20": R(p20 - qp) if p20 is not None and qp is not None else None,
                   "rsAdj20": R(med(z)) if z else None})
    d["subPerf"] = sorted(sp, key=lambda x: -(x["rsAdj20"] if x["rsAdj20"] is not None else -999))
except Exception as ex:
    print("subPerf error (left out):", ex)

# 7b. Mega 8 composite score (2026-12-22, user; backtests/2026-12-22-mega8-score-check.md). Same formula as magScore in index.html; lines a new
# listing does not have yet (SPCX: SMA200) are left out and the rest scaled up to 40. The label (受壓 under 50, 中性 50-59, 健康 60+) changes only
# when the score is 5 points past the line, so it does not flip on every small move. "from" = the label of the day before (used on a rerun).
def mega_score(x, qp):
    cl = lambda v, a, b: max(a, min(b, v))
    have = [(x[k], w) for k, w in (("ema9", 4), ("ema21", 5), ("sma50", 7), ("sma200", 8), ("yav", 6), ("hav", 5), ("lav", 5)) if x.get(k) is not None]
    ma = sum(w for v, w in have if x["close"] > v) * 40 / sum(w for _, w in have) if have else 0
    hi = 0 if x.get("d52h") is None else cl((x["d52h"] + 25) / 25, 0, 1) * 20
    rs = 10 if x.get("perf20") is None or qp is None else cl((x["perf20"] - qp + 10) / 20, 0, 1) * 20
    rr = 0 if x.get("rsi") is None else cl((x["rsi"] - 30) / 25, 0, 1) * 20
    return ma + int(hi + .5) + int(rs + .5) + int(rr + .5)
MLAB = ("受壓", "中性", "健康")
def mega_label(score, prev, b=5):
    band = lambda v: 0 if v < 50 else 2 if v >= 60 else 1
    n = band(score)
    if prev not in MLAB: return MLAB[n]
    p = MLAB.index(prev)
    return MLAB[max(p, band(score - b)) if n > p else min(p, band(score + b)) if n < p else p]
try:
    mg = [x for x in d.get("mag7", []) if x.get("close") is not None]
    if mg:
        om = old.get("mega8") or {}; frm = om.get("from") if om.get("date") == td else om.get("label")
        sc = int(sum(mega_score(x, BENCH.get("perf20")) for x in mg) / len(mg) + .5)
        d["mega8"] = {"date": td, "score": sc, "label": mega_label(sc, frm), "from": frm}
        print("mega8", d["mega8"])
except Exception as ex:
    print("mega8 error (left out):", ex)

# 8. daily record for later testing (exit tolerance etc.): every Liquid name's values today
os.makedirs("records", exist_ok=True)
rec = {"date": td, "filter": sorted(filt), "liquid": d.get("liquid", []),
       "market": {m["label"]: m["state"] for m in ms},
       "rows": {s: {k: liq[s].get(k) for k in ("close", "ema9", "ema21", "sma50", "yav", "hav", "lav", "d52h", "barsSinceHigh", "atrp")} for s in luni}}
json.dump(rec, open(os.path.join("records", td + ".json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
json.dump(d, open(dpath, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("marketState", ms)
print("distribution", [(x["label"], x["count"], x["today"]) for x in dd])
print("rankMoves", d["rankMoves"])
print("context", [(x["label"], x["support"], x["resistance"]) for x in levels])
print("breadth", d["breadth"])
print("setups", d["setups"])
