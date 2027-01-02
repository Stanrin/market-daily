# Semi-Liquid page (2026-12-22, the user: Semi-Liquid gets its own page with charts, its strong list, list changes and analysis).
#   python3 tools/semipage.py build data.json OLD_DATA.json charts   (data routine, STEP 7D: after charts.py and context.py)
#   python3 tools/semipage.py facts data.json tags.json              (text routine: the numbers its Semi-Liquid text may use)
#   python3 tools/semipage.py otherlist OLD_DATA.json screen.json OUT.json   (data routine, BATCH RULE: writes and prints the extra symbols that need numbers and a chart)
#   python3 tools/semipage.py others data.json OLD_DATA.json screen.json charts   (data routine, STEP 7D: after build)
# others (2026-12-25, the user: every ticker on the page must open the big chart) adds to data.json "others": {"asOf", "nonIT": [the non-technology names that pass, screen.json "pass"],
# "items": [same fields as a filter item, plus sub, biz and rs]}. items = nonIT plus the names in the 20-day filter history or in today's list changes that are on no list any more.
# build adds to data.json "smallCap": items (one per PASS symbol, same fields as a filter item, plus "rs"), hist (PASS list per day),
# flows (names in and out of PASS per day, with the reason) and text (null until the text routine writes it).
# Values come only from the HELPER results in /tmp/tv/pine and the chart files. Nothing here touches the filter list.
import datetime, json, os, re, sys
TV = os.environ.get("TVX_OUT", "/tmp/tv")
safe = lambda s: re.sub(r"[^A-Za-z0-9.]", "_", s)
rj = lambda p: json.load(open(p, encoding="utf-8"))
KEEP = 60
med = lambda xs: None if not xs else (lambda s: round((s[(len(s) - 1) // 2] + s[len(s) // 2]) / 2, 1))(sorted(xs))

def chart(cdir, s):
    p = os.path.join(cdir, safe(s) + ".json")
    return rj(p) if os.path.exists(p) else None

def bo(ch, skip=()):
    """breakout volume (2026-12-25, the user), one definition for both pages: the FIRST new 52-week closing high after 20 bars without one, when it came in the last 10 bars.
    Later highs of the same climb are not a breakout. skip = mechanical volume days (data.json volSkip): never judged, and left out of the 50-day average."""
    c, v, n = ch["c"], ch["v"], len(ch["c"])
    day = [datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%d") for t in ch["t"]]
    new = lambda i: i > 0 and c[i] > max(c[max(0, i - 251):i])
    for i in range(n - 1, max(n - 11, 50), -1):
        if new(i) and not any(new(k) for k in range(max(1, i - 20), i)):
            b = [v[k] for k in range(i) if day[k] not in skip][-50:]
            if day[i] in skip or len(b) < 50 or not sum(b): return None, None
            return round(v[i] / (sum(b) / 50), 2), day[i]
    return None, None

def bos(dpath, cdir):
    """prints bo and its day for every filter, portfolio and Semi-Liquid strong name (used by the text routine for tags.json)"""
    d = rj(dpath); skip = {x["date"] for x in d.get("volSkip") or []}; o = {}
    for s in dict.fromkeys([i["s"] for i in (d["filter"]["items"] or []) + (d.get("portfolio") or [])] + ((d.get("smallCap") or {}).get("pass") or [])):
        ch = chart(cdir, s)
        if ch: o[s] = dict(zip(("bo", "bod"), bo(ch, skip)))
    print(json.dumps(o))

def rs(ch, nd, item, skip=()):
    """same definitions as prompts/5-opus.md STEP 2B (1)"""
    q = dict(zip(nd["t"], nd["c"]))
    day = lambda t: datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%d")
    qd = {day(t): c for t, c in q.items()}
    a = [(c, qd[day(t)]) for t, c in zip(ch["t"], ch["c"]) if day(t) in qd]
    if len(a) < 21: return None
    chg = lambda k, n: (a[-1][k] / a[-1 - n][k] - 1) * 100
    o = {"rs20": round(chg(0, 20) - chg(1, 20), 1), "rs60": round(chg(0, 60) - chg(1, 60), 1) if len(a) > 60 else None}
    line = [x / y for x, y in a][-251:]
    o["rsNewHigh"] = line[-1] >= max(line)
    # 2026-12-26 (user): "leads" only when the price itself made no new 52-week high today, neither intraday nor on the close
    ph = len(ch["h"]) > 1 and (ch["h"][-1] >= max(ch["h"][-252:-1]) or ch["c"][-1] >= max(ch["c"][-252:-1]))
    o["rsLeads"] = o["rsNewHigh"] and item.get("d52h") is not None and item["d52h"] < -2 and not ph
    o["bo"], o["bod"] = bo(ch, skip)
    v = [x for x, t in zip(ch["v"], ch["t"]) if day(t) not in skip]
    o["dry"] = round((sum(v[-10:]) / 10) / (sum(v[-60:-10]) / 50), 2) if item.get("tight") and len(v) >= 60 and sum(v[-60:-10]) else None
    return o

def items_of(td, names):
    """item(symbol): the same fields as a filter item, from today's HELPER result file"""
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "context.py"), encoding="utf-8").read()
    ns = {"datetime": datetime}; exec(src[src.index("HOL = {"):src.index("for grp in")], ns)  # one NYSE holiday list only
    F4 = dict(close=0, ema9=1, yav=2, hav=4, lav=5, ema21=13, sma50=18, sma200=19)
    F2 = dict(chg=20, rsi=3, d52h=6, vr=7, dv=16, dvAvg=17, atrx=8, dist50=14, atrp=15, perf20=11, tr=23, rng10=24)
    def item(s):
        p = f"{TV}/pine/{safe(s)}.json"
        if not os.path.exists(p): return None
        r = rj(p); lv = r["last_values"]; P = lambda k: lv["plots"].get(f"plot_{k}")
        if P(0) is None: return None
        o = f"{TV}/ohlcv/{safe(s)}__8000.json"   # a new name: its history file carries the company name
        it = {"s": s, "name": r.get("description") or names.get(s) or (rj(o).get("description") if os.path.exists(o) else "") or ""}
        it.update({k: None if P(i) is None else round(P(i), 4) for k, i in F4.items()})
        it.update({k: None if P(i) is None else round(P(i), 2) for k, i in F2.items()})
        it.update(emaFlag=P(9), rsiFlag=P(10), prior=0, barDate=(datetime.datetime.fromtimestamp(lv["t"], datetime.timezone.utc) + datetime.timedelta(hours=6)).strftime("%Y-%m-%d"))
        e = P(22); it["earn"] = (datetime.datetime.fromtimestamp(e / 1000, datetime.timezone.utc) - datetime.timedelta(hours=5)).strftime("%Y-%m-%d") if e else None
        it["earnTD"] = ns["tdays"](td, it["earn"]) if it["earn"] else None
        it["tight"] = it["tr"] is not None and it["rng10"] is not None and it["tr"] <= 0.75 and it["rng10"] <= 3
        it["yo"] = None if P(35) is None else round(P(35), 4)
        return it
    return item

def gone_names(d):
    """names in the 20-day filter history or in today's list changes that are on no list of today"""
    now = {i["s"] for i in d["filter"]["items"] + (d.get("mag7") or []) + (d.get("portfolio") or [])} | set((d.get("smallCap") or {}).get("pass") or [])
    hs = [s for h in (d.get("history") or [])[:20] for s in h["symbols"]]
    for F in (d.get("flows") or [], (d.get("smallCap") or {}).get("flows") or []):
        hs += [x["s"] for f in F[:1] for x in f["added"] + f["removed"]]
    return [s for s in dict.fromkeys(hs) if s not in now]

def vrfix(d, cdir):
    """2027-01-02: dvAvg and vr of every item from its chart file. HELPER's average includes the skip days (expiry, Russell, half days), while the page says they are
    left out (2026-12-21, the user) and the big chart leaves them out; up to 20% apart. BTC and gold stay as they are. Skip days never count in the 50-day average.
    2027-01-02 (the user): NDX, SPX and DJI use share volume, everything else dollar volume (an index level times volume is not money): vol and volAvg in 億股, no dv/dvAvg, vr from volume."""
    skip = {x["date"] for x in d.get("volSkip") or []}; n = 0
    day = lambda t: datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%d")
    for i in (d.get("market") or []) + d["filter"]["items"] + (d.get("mag7") or []) + (d.get("portfolio") or []) + ((d.get("smallCap") or {}).get("items") or []) + ((d.get("others") or {}).get("items") or []):
        ix = i["s"] in ("NASDAQ:NDX", "SP:SPX", "DJ:DJI")
        if ix: [i.pop(k, None) for k in ("dv", "dvAvg", "vol", "volAvg")]; i["vr"] = None  # never leave a dollar figure on an index
        ch = None if i["s"].split(":")[0] in ("COINBASE", "TVC") else chart(cdir, i["s"])
        if not ch or day(ch["t"][-1]) != (i.get("barDate") or d["tradingDate"]): continue
        q = [v if ix else c * v for t, c, v in zip(ch["t"][:-1], ch["c"], ch["v"]) if v and day(t) not in skip][-50:]
        if len(q) < 50 or not ch["v"][-1]: continue
        a = sum(q) / 50; n += 1
        if ix: i["vol"], i["volAvg"], i["vr"] = round(ch["v"][-1] / 1e8, 2), round(a / 1e8, 2), round(ch["v"][-1] / a, 2)
        else: i["dvAvg"], i["vr"] = round(a / 1e9, 2), round(ch["c"][-1] * ch["v"][-1] / a, 2)
    return n

def otherlist(opath, spath, out):
    old = rj(opath) if os.path.exists(opath) else {"filter": {"items": []}}
    l = list(dict.fromkeys(list(rj(spath).get("pass") or {}) + gone_names(old) + [i["s"] for i in old["filter"]["items"]] + ((old.get("smallCap") or {}).get("pass") or [])))
    json.dump(l, open(out, "w")); print(json.dumps(l))

def others(dpath, opath, spath, cdir):
    d = rj(dpath); old = rj(opath) if os.path.exists(opath) else {}; sc = rj(spath); td = d["tradingDate"]; P = sc.get("pass") or {}
    was = {i["s"]: i for i in ((old.get("smallCap") or {}).get("items") or []) + ((old.get("filter") or {}).get("items") or []) + ((old.get("others") or {}).get("items") or [])}
    item = items_of(td, {s: i.get("name") for s, i in was.items()})
    nd = chart(cdir, "NASDAQ:NDX"); skip = {x["date"] for x in d.get("volSkip") or []}
    ap = os.environ.get("ADRP", "/tmp/adrp.json"); adr = rj(ap) if os.path.exists(ap) else {}
    items, miss = [], []
    for s in dict.fromkeys(list(P) + gone_names(d)):
        it = item(s); ch = chart(cdir, s); p = P.get(s) or {}
        if not it or it["barDate"] != td or not ch or abs(ch["c"][-1] - it["close"]) > 0.006: miss.append(s); continue
        c = it["close"]; it.pop("yo")
        it["grace"] = s in P and it["ema21"] is not None and c <= it["ema21"]  # EMA21 only since 2026-12-26
        it["sector"] = p.get("sec") or (was.get(s) or {}).get("sector") or ("未分類" if s in P else "資訊科技")  # both lists take technology names only
        if p: it["sub"], it["biz"] = p.get("sub"), p.get("biz")
        it["rs"] = rs(ch, nd, it, skip) if nd and ch["t"][-1] == nd["t"][-1] else None
        it["adrp"] = adr.get(s); items.append(it)
    d["others"] = {"asOf": sc.get("passDate"), "nonIT": list(P), "items": items}
    pl = sc.get("pool") or {}; d["pool"] = {k: pl.get(k) or {} for k in ("date", "main", "semi")} if pl.get("date") == td else None  # 2026-12-27: how many names each sub-sector had to choose from (tools/pool.py)
    vf = vrfix(d, cdir)
    json.dump(d, open(dpath, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"OTHERS non-IT {sum(i['s'] in P for i in items)} of {len(P)}, off every list {sum(i['s'] not in P for i in items)}, missing {miss}" + ("" if sc.get("passDate") == td else f", LIST IS OLD ({sc.get('passDate')})") + ("" if d["pool"] else ", no pool counts today (the page leaves that line out)") + f", turnover average redone {vf}")

def build(dpath, opath, cdir):
    d = rj(dpath); old = rj(opath) if os.path.exists(opath) else {}
    SC = d.get("smallCap"); td = d["tradingDate"]
    osc = old.get("smallCap") or {}
    if not SC and osc: SC = d["smallCap"] = {k: osc[k] for k in ("asOf", "pass", "rest", "sectors")}  # list not readable today: keep the last one, marked old
    if not SC: print("SEMI no smallCap in data.json, nothing to do"); return
    nd = chart(cdir, "NASDAQ:NDX")
    ndxT = nd["t"][-1] if nd else None
    names = {i["s"]: i.get("name") for i in osc.get("items") or []}
    item = items_of(td, names)
    ap = os.environ.get("ADRP", "/tmp/adrp.json"); adr = rj(ap) if os.path.exists(ap) else {}  # written by the data routine, STEP 4C
    items, miss = [], []
    for s in SC["pass"]:
        it = item(s)
        if not it or it["barDate"] != td: miss.append(s); continue
        c = it["close"]
        it["grace"] = it["ema21"] is not None and c <= it["ema21"]  # 條件 5: EMA21 since 2026-12-24 (EMA9 before); the 52W-high line counts only for entering since 2026-12-26
        it["sector"] = SC["sectors"].get(s) or "未分類"
        ch = chart(cdir, s)
        it["rs"] = rs(ch, nd, it, {x["date"] for x in d.get("volSkip") or []}) if ch and nd and ch["t"][-1] == ndxT and abs(ch["c"][-1] - c) < 0.006 else None
        it["adrp"] = adr.get(s); it.pop("yo"); items.append(it)
    SC["items"] = items; SC["text"] = None
    fresh = SC.get("asOf") == td  # an old watchlist (the screening failed) must not count as a day without changes
    hist = [h for h in osc.get("hist") or ([{"date": osc["asOf"], "pass": osc.get("pass") or []}] if osc.get("asOf") else []) if h["date"] != td or not fresh]
    flows = [f for f in osc.get("flows") or [] if f["date"] != td or not fresh]
    if fresh:
        prev = next((h for h in hist if h["date"] < td), None)
        if prev:
            now, was, lst = set(SC["pass"]), set(prev["pass"]), set(SC["pass"]) | set(SC["rest"])
            wasAll = set(osc.get("pass") or []) | set(osc.get("rest") or [])
            fl = {i["s"] for i in d["filter"]["items"]}; liq = set(d["liquid"]); osec = osc.get("sectors") or {}
            add = [{"s": s, "sector": SC["sectors"].get(s), "fresh": s not in wasAll} for s in SC["pass"] if s not in was]
            rem = []
            for s in prev["pass"]:
                if s in now: continue
                if s in fl: b = ["升上強勢股名單"]
                elif s in liq: b = ["升上 Liquid"]
                elif s not in lst: b = ["跌出 Semi-Liquid"]
                else:
                    i = item(s); b = []
                    if i:
                        c = i["close"]; le = lambda k: i[k] is not None and c <= i[k]
                        b = [n for n, x in (("年線", le("yav")), ("52W高", i["d52h"] is not None and i["d52h"] < -20), ("52W低AVWAP", le("lav")),
                                            ("EMA21", le("ema21")), ("YO", le("yo"))) if x]
                rem.append({"s": s, "sector": SC["sectors"].get(s) or osec.get(s) or (d.get("liquidSectors") or {}).get(s), "broke": b})
            flows.insert(0, {"date": td, "prevDate": prev["date"], "added": add, "removed": rem, "story": None})
        hist.insert(0, {"date": td, "pass": SC["pass"]})
    SC["hist"], SC["flows"] = hist[:KEEP], flows[:KEEP]
    json.dump(d, open(dpath, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    f0 = SC["flows"][0] if SC["flows"] and SC["flows"][0]["date"] == td else None
    print("SEMI adr", sum(x["adrp"] is not None for x in items), "of", len(items))
    print(f"SEMI items {len(items)} of {len(SC['pass'])}, rs {sum(1 for i in items if i['rs'])}, missing {miss}, days {len(SC['hist'])}, "
          + (f"in {len(f0['added'])} out {len(f0['removed'])}" if f0 else "no earlier list to compare") + ("" if fresh else f", LIST IS OLD ({SC.get('asOf')})"))

def facts(dpath, tpath):
    d = rj(dpath); SC = d.get("smallCap") or {}; its = SC.get("items") or []; sub = (rj(tpath) if os.path.exists(tpath) else {}).get("sub") or {}
    if not its: print("SEMI FACTS none"); return
    td = d["tradingDate"]; tk = lambda s: s.split(":")[1]; nm = lambda i: f"{tk(i['s'])}({sub.get(i['s'], '?')})"
    ndx = next(x for x in d["market"] if x["label"] == "NDX"); q = ndx["perf20"]; allS = SC["pass"] + SC["rest"]
    print(f"list asOf {SC['asOf']} tradingDate {td}: strong {len(SC['pass'])} of {len(allS)}; NDX day {ndx['chg']}% 20d {q}%")
    print("sector: strong/all, median 20d % vs NDX, sub-sectors of the strong ones")
    for k in sorted(set(SC["sectors"].values()), key=lambda k: -sum(i["sector"] == k for i in its)):
        g = [i for i in its if i["sector"] == k]; c = {}
        for i in g: c[sub.get(i["s"], "?")] = c.get(sub.get(i["s"], "?"), 0) + 1
        m = med([i["perf20"] - q for i in g if i["perf20"] is not None])
        print(f"  {k}: {len(g)}/{sum(SC['sectors'].get(s) == k for s in allS)}, {m}, {c}")
    c = {}
    for i in its: c.setdefault(sub.get(i["s"], "?"), []).append(i)
    print("焦點板塊 (3 or more strong names in one sub-sector):", "; ".join(f"{k} {len(v)}, median 20d {med([i['perf20'] for i in v if i['perf20'] is not None])}%" for k, v in sorted(c.items(), key=lambda x: -len(x[1])) if len(v) >= 3 and k != "?") or "none")
    L = lambda t, xs: print(f"{t} ({len(xs)}):", "; ".join(xs) or "none")
    by = sorted([i for i in its if i["d52h"] is not None], key=lambda i: -i["d52h"])
    L("within 2% of the 52W high", [f"{nm(i)} {i['d52h']}%" for i in by if i["d52h"] >= -2])
    r = [i for i in its if i.get("rs")]
    L("RS line at a 250-day high (* = price still more than 2% below its high)", [nm(i) + ("*" if i["rs"]["rsLeads"] else "") for i in r if i["rs"]["rsNewHigh"]])
    L("top 5 by 60d vs NDX", [f"{nm(i)} +{i['rs']['rs60']}%" for i in sorted([x for x in r if x["rs"]["rs60"] is not None], key=lambda x: -x["rs"]["rs60"])[:5]])
    L("broke out to a new 52W closing high in the last 10 days on volume 1.4x or more", [f"{nm(i)} {i['rs']['bo']}x" for i in r if (i["rs"]["bo"] or 0) >= 1.4])
    L("same, on volume below average", [f"{nm(i)} {i['rs']['bo']}x" for i in r if i["rs"]["bo"] is not None and i["rs"]["bo"] < 1])
    L("放量 today (2x or more)", [f"{nm(i)} {i['vr']}x, day {i['chg']}%" for i in its if (i["vr"] or 0) >= 2])
    L("收窄波幅", [nm(i) for i in its if i["tight"]])
    L("回調中", [nm(i) for i in its if i["grace"]])
    L("stretched above SMA50 (3 ATR units or more)", [f"{nm(i)} {i['atrx']}" for i in its if (i["atrx"] or 0) >= 3])
    L("earnings within 10 trading days", [f"{nm(i)} {i['earn']}" for i in its if i["earnTD"] is not None and i["earnTD"] <= 10])
    F = SC.get("flows") or []
    if not F: print("changes: only one list so far, nothing to compare yet"); return
    f = F[0]
    if f["date"] == td:
        print(f"changes against {f['prevDate']}: in {len(f['added'])} out {len(f['removed'])}")
        L("  in", [f"{tk(x['s'])}({x['sector']}/{sub.get(x['s'], '?')}){' new on the Semi-Liquid list' if x['fresh'] else ' was on the list, now strong'}" for x in f["added"]])
        L("  out", [f"{tk(x['s'])}({x['sector']}) {'、'.join(x['broke']) or 'reason unknown'}" for x in f["removed"]])
    net = {}
    for x in F[:10]:
        for a in x["added"]: net[a["sector"]] = net.get(a["sector"], 0) + 1
        for a in x["removed"]: net[a["sector"]] = net.get(a["sector"], 0) - 1
    print(f"net change by sector over {len(F[:10])} day(s) since {F[:10][-1]['prevDate']}: {net}")
    H = SC["hist"]; st = {s: next((n for n, h in enumerate(H) if s not in h["pass"]), len(H)) for s in SC["pass"]}
    print(f"on the strong list every day of the {len(H)} days kept: {[tk(s) for s, n in st.items() if n == len(H)][:15]}")

if __name__ == "__main__":
    if sys.argv[1] == "build": build(sys.argv[2], sys.argv[3], sys.argv[4])
    elif sys.argv[1] == "bo": bos(sys.argv[2], sys.argv[3])
    elif sys.argv[1] == "otherlist": otherlist(*sys.argv[2:5])
    elif sys.argv[1] == "others": others(*sys.argv[2:6])
    else: facts(sys.argv[2], sys.argv[3])
