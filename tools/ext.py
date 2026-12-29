# 延伸程度 levels per symbol (2026-12-23, the user's own indicator "ATR% Multiple from 50 SMA (自動學習 swing 位)", daily settings).
#   python3 tools/ext.py <NDX lastClosedT> LIST [charts dir] [merge]     (run after charts.py; run /tmp/tvx.py first)
# LIST = JSON list of EXCHANGE:TICKER, or a file holding it. merge = update only these symbols and keep all the others (Bitcoin routine). No TradingView call of its own: every symbol goes on from the state saved yesterday with the
# new bars of charts/<SAFE>.json. Only a symbol without a usable state (new name, split, long gap) needs its full history:
# /tmp/tv/ohlcv/<SAFE>__8000.json (or __3000.json, which charts.py has just used), else it is printed on the NEED_HIST line.
# Writes ext.json (read by the page): {"date", "x": {symbol: [common high, extreme high, common low, extreme low, day-high multiple, day-low multiple, bar day]}}
# plus "lv" (2026-12-29, the 留意 box: how far a listed stock is from dropping out): {symbol: [this year's opening price, EMA200, 30-week average,
# closes in a row at or below EMA21, 1 = the opening price is last year's]}, from charts/<SAFE>.json alone; null = not enough history,
# and history/ext_state.json (only for this script). Levels: 50th and 90th percentile of the multiples at past swing highs,
# 50th and 20th percentile at past swing lows, learned separately above and below the 200-day line. null = not enough history.
import datetime, json, os, re, sys
TV = os.environ.get("TVX_OUT", "/tmp/tv")
LEN, ATR, PL, PR, MAXN, MINN, REG, REGWK, MINFB = 50, 14, 10, 5, 150, 10, 200, 2, 50
PMID, PHI, PLO = 50, 90, 80
safe = lambda s: re.sub(r"[^A-Za-z0-9.]", "_", s)
day = lambda t: datetime.datetime.fromtimestamp(int(t) + 7200, datetime.timezone.utc).date()   # +2h: gold bars open the evening before

def new():
    return dict(t=0, n=0, atr=None, reg=0, pend=None, pw=0, wk=False, side=0, sw=[], mh=[], ml=[], ph=[], pl=[],
                **{k: [] for k in ("hi", "lo", "hu", "lu", "hd", "ld")})   # hu/lu = above the 200-day line, hd/ld = below

def step(s, b, i, week_end):
    c, h, l, t = b["c"], b["h"], b["l"], b["t"]
    tr = h[i] - l[i] if i == 0 else max(h[i] - l[i], abs(h[i] - c[i-1]), abs(l[i] - c[i-1]))
    s["n"] += 1; n = s["n"]
    if n < ATR: s["atr"] = (s["atr"] or 0) + tr
    elif n == ATR: s["atr"] = ((s["atr"] or 0) + tr) / ATR
    else: s["atr"] = (s["atr"] * (ATR - 1) + tr) / ATR
    sma = sum(c[i-LEN+1:i+1]) / LEN if n >= LEN else None
    f = lambda p: (p / sma - 1) / (s["atr"] / p) if sma and n >= ATR and s["atr"] > 0 else None
    mh, ml = f(h[i]), f(l[i])
    s["mh"] = (s["mh"] + [mh])[-PR-1:]; s["ml"] = (s["ml"] + [ml])[-PR-1:]
    # regime: which side of the 200-day line, confirmed at the second weekly close
    side = 0
    if n >= REG:
        m = sum(c[i-REG+1:i+1]) / REG; side = 1 if c[i] > m else -1
    move = None
    def turn(sd):
        if sd != s["reg"]:
            s["reg"] = sd; s["sw"] = (s["sw"] + [[s["pend"], sd]])[-8:]; mv = s["pend"]
        else: mv = None
        s["pend"] = None
        return mv
    if i > 0 and day(t[i]).isocalendar()[:2] != day(t[i-1]).isocalendar()[:2]:
        if not s["wk"] and s["pend"] is not None and s["side"] != 0:
            s["pw"] += 1
            if s["pw"] >= REGWK: move = turn(s["side"])
        s["wk"] = False
    if side != 0:
        if s["reg"] == 0: s["reg"] = side; s["sw"].append([t[i], side])
        elif s["pend"] is None and side != s["reg"]: s["pend"] = t[i]; s["pw"] = 0
        if day(t[i]).weekday() == week_end:
            if s["pend"] is not None:
                s["pw"] += 1
                if s["pw"] >= REGWK:
                    mv = turn(side); move = mv if mv is not None else move
            s["wk"] = True
    s["side"] = side
    if move is not None:
        for a, z in ((("hd", "hu"), ("ld", "lu")) if s["reg"] == 1 else (("hu", "hd"), ("lu", "ld"))):
            k = len(s[a])
            while k and s[a][k-1][0] >= move: k -= 1
            s[z] = (s[z] + s[a][k:])[-MAXN:]; s[a] = s[a][:k]
    # swings, confirmed PR bars later
    j = i - PR
    if j - PL >= 0 and n > PL + PR:
        rg = next((v for bt, v in reversed(s["sw"]) if bt <= t[j]), 0)
        for hl, cmp, m, arr, up, dn, ok in ((h, 1, s["mh"][0], "hi", "hu", "hd", 1), (l, -1, s["ml"][0], "lo", "lu", "ld", -1)):
            x = hl[j] * cmp
            if all(hl[k] * cmp <= x for k in range(j-PL, j)) and all(hl[k] * cmp < x for k in range(j+1, i+1)) and m is not None and m * ok > 0:
                e = [t[j], round(m, 5)]
                s[arr] = (s[arr] + [e])[-MAXN:]
                if rg: k2 = up if rg == 1 else dn; s[k2] = (s[k2] + [e])[-MAXN:]
    # fallback sample (every day's multiple), kept only while the swings are too few
    if len(s["hi"]) >= MINN: s["ph"] = []
    elif mh is not None and mh > 0: s["ph"].append(round(mh, 5))
    if len(s["lo"]) >= MINN: s["pl"] = []
    elif ml is not None and ml < 0: s["pl"].append(round(ml, 5))
    s["t"] = t[i]

def pct(a, p):
    a = sorted(a); k = p / 100 * len(a) - 0.5   # Pine's percentile_linear_interpolation
    if k <= 0: return a[0]
    if k >= len(a) - 1: return a[-1]
    f = int(k); return a[f] + (a[f+1] - a[f]) * (k - f)

def levels(s):
    out = []
    for arr, up, dn, fb, ps in (("hi", "hu", "hd", "ph", (PMID, PHI)), ("lo", "lu", "ld", "pl", (100 - PMID, 100 - PLO))):
        use = [v for _, v in s[arr]]
        if s["n"] >= REG:
            own = s[up] if s["reg"] == 1 else s[dn]
            if len(own) >= MINN: use = [v for _, v in own]
        if len(use) < MINN: use = s[fb] if len(s[fb]) >= MINFB else []
        out += [round(pct(use, p), 2) for p in ps] if use else [None, None]
    r = lambda x: None if x is None else round(x, 2)
    return out + [r(s["mh"][-1]) if s["mh"] else None, r(s["ml"][-1]) if s["ml"] else None]

def bars(p):
    try: j = json.load(open(p, encoding="utf-8")); b = j.get("bars", j)
    except Exception: return None
    if isinstance(b, list): b = {k: [x.get(k) for x in b] for k in ("t", "h", "l", "c")}
    return b if b.get("t") else None

def hard(b, last_t):
    """prices a listed stock must close above (screening conditions 6 and 8) that data.json does not carry; conditions 1, 2, 4 and SMA200 are in data.json"""
    n = sum(day(t) <= day(last_t) for t in b["t"]); d = [day(t) for t in b["t"][:n]]; c = b["c"][:n]
    if not n or not b.get("o"): return None
    this = [i for i in range(n) if d[i].year == d[-1].year]; prev = [i for i in range(n) if d[i].year == d[-1].year - 1]
    old = len(this) <= 20 and bool(prev)   # the first 20 trading days of a year use last year's opening price
    e = None
    if n >= 200:
        e = sum(c[:200]) / 200
        for x in c[200:]: e += (x - e) * 2 / 201
    w = {}
    for x, y in zip(d, c): w[x.isocalendar()[:2]] = y
    w = list(w.values()); k, f = 0, c[0]
    for x in c:
        f += (x - f) * 2 / 22; k = k + 1 if x <= f else 0
    r = lambda x: None if x is None else round(x, 4)
    return [r(b["o"][(prev if old else this)[0]]), r(e), r(sum(w[-30:]) / 30) if len(w) >= 30 else None, k, int(old)]

def run(sym, b, last_t, s=None):
    we = 6 if sym.startswith(("COINBASE:", "BINANCE:", "BITSTAMP:")) else 4
    s = s or new()
    for i in range(len(b["t"])):
        if s["t"] < b["t"][i] and day(b["t"][i]) <= day(last_t): step(s, b, i, we)
    return s

if __name__ == "__main__":
    last_t, a = int(sys.argv[1]), sys.argv[2]
    syms = list(dict.fromkeys(json.loads(a) if a.startswith("[") else json.load(open(a, encoding="utf-8"))))
    merge = "merge" in sys.argv[4:]
    ch = sys.argv[3] if len(sys.argv) > 3 else "charts"
    SP = "history/ext_state.json"
    try: old = json.load(open(SP, encoding="utf-8"))
    except Exception: old = {}
    st, x, lv, need, date = {}, {}, {}, [], str(day(last_t))
    if merge:
        j = json.load(open("ext.json", encoding="utf-8")); st, x, lv, date = dict(old), j["x"], j.get("lv") or {}, j["date"]
    for sym in syms:
        c, s = bars(f"{ch}/{safe(sym)}.json"), old.get(sym)
        h = hard(c, last_t) if c else None
        if h: lv[sym] = h
        # a state is usable when its last bar is in the chart file with the same close, and enough bars stand before it
        if c and s and s["t"] in c["t"] and s.get("c") == c["c"][c["t"].index(s["t"])] and (c["t"].index(s["t"]) >= REG or s["n"] <= len(c["t"])):
            s = run(sym, c, last_t, s)
        else:
            f = bars(f"{TV}/ohlcv/{safe(sym)}__8000.json") or bars(f"{TV}/ohlcv/{safe(sym)}__3000.json")
            if not f and c and len(c["t"]) < 520: f = c      # the chart file already holds everything since the listing
            if not f: need.append(sym); continue
            s = run(sym, f, last_t); c = f
        if not s["t"]: continue      # listed after this day
        s["c"] = c["c"][c["t"].index(s["t"])]
        st[sym] = s; x[sym] = levels(s) + [str(day(s["t"]))]
    os.makedirs("history", exist_ok=True)
    json.dump(st, open(SP, "w", encoding="utf-8"), separators=(",", ":"))
    json.dump({"date": date, "x": x, "lv": lv}, open("ext.json", "w", encoding="utf-8"), separators=(",", ":"))
    print(f"EXT {sum(s in x for s in syms)} of {len(syms)}, LV {sum(s in lv for s in syms)}")
    print("NEED_HIST", json.dumps(need))
