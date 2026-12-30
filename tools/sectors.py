# 2026-12-23 (user): the 板塊 sub page (#sectors) = how each of the 11 sectors did against SPY, plus three tech groups. No TradingView call of its own.
#   python3 tools/sectors.py data.json OLD_data.json history/sector_close.json  -> adds today's closes to the history file and writes data.json "sectorRel"
# Closes come from /tmp/tv/screener/name_close_EMA9_EMA21.json (the STEP 4G call; tools/defbreadth.py names lists these ETFs too).
# Numbers = the ETF / SPY ratio today against its ratio 60 / 20 / 5 trading days ago in %, the start averaged over 5 / 5 / 3 days so that one wild
# day does not decide the reading (backtests/2026-12-23-sector-rel.md: strong sectors did not go on to beat weak ones, so the page only describes).
# 2026-12-28 (user): each row also has "br" = share of the ETF's stocks above their own EMA21 and "bn" = how many were counted. XLP XLU XLV SMH IGV CIBR come from
# data.json defBreadth / techBreadth (run tools/defbreadth.py first), the other eight from the second STEP 4G call (every S&P 500 stock) and history/sp500_sector.json.
# 2026-12-29 (user): the same three stretches of time for the breadth, the ETF on its own and not against SPY: "b3" = the average of the daily breadth over the two months
# before the last month / the last month / the last week (an average, because one single day jumps too much: SMH was 0% to 60% within three days). The daily numbers are
# kept as "br" in history/sector_close.json; the days before 2026-12-24 were filled in on 2026-12-29 with the members of that day.
# 2026-12-30 (user): the table shows every ETF in its own daily swings, like the ETF box of the main page but against SPY: "a" = (ETF % / ETF ATR%) - (SPY % / SPY ATR%)
# for the same three stretches, "read" comes from it (0.5 = half a normal day; less than that = level with the market), "m4a" = the one-month number 20 trading days ago.
# p, m, w = ETF % minus SPY % over the same stretches, in percentage points (small print; until 2026-12-30 they were the change of the ETF/SPY ratio), "chg" = the ETF's own last day (user, 2026-12-30).
#  ATR(14) comes from charts/ (written in STEP 6); SPY has no chart file, so VOO, the same index, stands in for it
# (ATR% differs by 0.6% at the median since 2018). Tested in backtests/2026-12-30-sector-adj.md: it describes, it does not predict.
#   python3 tools/sectors.py sector TICKER XLK   -> adds one new S&P 500 stock to history/sp500_sector.json (only for a name on the NEED_SECTOR line)
import datetime, glob, json, math, os, sys
SEC = [("XLC", "通訊服務"), ("XLK", "資訊科技"), ("XLY", "非必需消費"), ("XLF", "金融"), ("XLI", "工業"), ("XLB", "物料"), ("XLE", "能源"),
       ("XLV", "醫療保健"), ("XLP", "必需消費"), ("XLU", "公用事業"), ("XLRE", "房地產")]
TECH = [("SMH", "半導體"), ("IGV", "軟件"), ("CIBR", "網安")]
N, KEEP, NEAR = ((60, 2), (20, 2), (5, 1)), 130, 0.5
load = lambda p: json.load(open(p, encoding="utf-8"))
def read(p, m):  # 2026-12-26 (user): the two months BEFORE the last month against the last month (no overlap; three months holds the last month, so one good month could read as "always strong")
    p, m = (math.floor(x * 10 + .5) / 10 for x in (p, m))  # the one decimal the page shows
    return ("強" if p >= NEAR else "轉強") if m >= NEAR else ("弱" if p <= -NEAR else "轉弱") if m <= -NEAR else "平"
def rel(px, s, i):
    r, o = [a / b for a, b in zip(px[s], px["SPY"])], []
    for n, w in N:
        b = r[i - n - w:i - n + w + 1]; o.append(round((r[i] / (sum(b) / len(b)) - 1) * 100, 1))
    return o
def swing(s, *days):  # ATR(14) in % of the close at each of these dates, from the chart file; None if there is none or it stopped more than 7 days before
    g = glob.glob("charts/*_" + ("VOO" if s == "SPY" else s) + ".json"); o = [None] * len(days)
    if len(g) != 1: return o
    j = load(g[0]); a = pc = None
    for k, (t, h, l, c) in enumerate(zip(j["t"], j["h"], j["l"], j["c"])):
        tr = h - l if pc is None else max(h, pc) - min(l, pc); a = tr if a is None else (a * min(k, 13) + tr) / min(k + 1, 14); pc = c
        b = datetime.datetime.fromtimestamp(t - 5 * 3600, datetime.timezone.utc).date()
        for i, d in enumerate(days):
            d = datetime.date.fromisoformat(d)
            if k >= 13 and b <= d: o[i] = a / c * 100 if (d - b).days <= 7 else None
    return o
def own(v, i):  # its own % over the same three stretches (two months before the last month / last month / last week)
    b, e, w = (sum(x) / len(x) for x in (v[i - n - k:i - n + k + 1] for n, k in N)); return (e / b - 1) * 100, (v[i] / e - 1) * 100, (v[i] / w - 1) * 100
def adjust(E, px, dates):
    n = len(dates); q = dates[n - 1], dates[n - 21]; S = swing("SPY", *q); y, y4 = own(px["SPY"], n - 1), own(px["SPY"], n - 21); bad = [] if all(S) else ["SPY"]
    for r in E["sec"] + E["tech"]:
        A = swing(r["s"], *q); ok = [bool(a and b) for a, b in zip(A, S)]
        if S[0] and not all(A): bad.append(r["s"])
        r["atr"] = round(A[0], 2) if A[0] else None
        r["a"] = [round(a / A[0] - b / S[0], 2) + 0.0 for a, b in zip(own(px[r["s"]], n - 1), y)] if ok[0] else None
        r["m4a"] = round(own(px[r["s"]], n - 21)[1] / A[1] - y4[1] / S[1], 2) + 0.0 if ok[1] else None
        r["read"] = read(*r["a"][:2]) if r["a"] else None
    E["spyAtr"] = round(S[0], 2) if S[0] else None
    if bad: print("PROBLEM sector swing: no fresh chart file for", " ".join(bad), "- those rows show points only")
def stretch(v):  # the averages over trading days 60-21, 20-1 and 5-1 back from today; None if more than one day in five has no number
    o = []
    for w in (v[-60:-20], v[-20:], v[-5:]):
        x = [a for a in w if a is not None]; o.append(round(sum(x) / len(x), 1) if x and len(x) >= .8 * len(w) else None)
    return o
SPX, GICS = "name_close_EMA21_EMA9_SMA50_SMA200_change_change_abs_volume_description", "history/sp500_sector.json"
def breadth(d, td):
    out = {r["s"]: (r["e21"], r["n"]) for k in ("defBreadth", "techBreadth") if (d.get(k) or {}).get("date") == td for r in d[k]["rows"]}
    f = os.environ.get("TVX_OUT", "/tmp/tv") + "/screener/" + SPX + ".json"; raw = load(f)["data"]["rows"] if os.path.exists(f) else []
    if not 490 <= len(raw) <= 515: print("PROBLEM sector breadth: the S&P 500 call gave", len(raw), "rows - no breadth for eight sectors"); return out
    g = load(GICS); now = {r["name"] for r in raw}; up = {r["name"]: r["close"] > r["EMA21"] for r in raw if None not in (r.get("close"), r.get("EMA21"))}
    new = sorted(now - {t for s, _ in SEC for t in g[s]})
    if new: print("NEED_SECTOR", json.dumps(new))
    for s, _ in SEC:
        if s in out: continue
        ask = [t for t in g[s] if t in now]; ok = [up[t] for t in ask if t in up]  # a stock that left the index is not in now
        if len(ok) < max(15, .9 * len(ask)): print("PROBLEM sector breadth:", s, "has only", len(ok), "of", len(ask)); continue
        out[s] = (round(100 * sum(ok) / len(ok), 1), len(ok))
    return out
def main(path, oldp, hp):
    d, h = load(path), load(hp); td = d["tradingDate"]; keys = ["SPY"] + [s for s, _ in SEC + TECH]; hb = h.get("br") or {}; hb = {k: hb[k] if len(hb.get(k) or []) == len(h["d"]) else [None] * len(h["d"]) for k in keys[1:]}
    prev = (load(oldp) if os.path.exists(oldp) else {}).get("sectorRel"); bad = None
    f = os.environ.get("TVX_OUT", "/tmp/tv") + "/screener/name_close_EMA9_EMA21.json"
    got = {r["name"]: r["close"] for r in (load(f)["data"]["rows"] if os.path.exists(f) else []) if r.get("close")}
    miss = [k for k in keys if k not in got]
    if miss: bad = "no close for " + " ".join(miss)
    elif td < h["d"][-1]: bad = "tradingDate is older than the history"
    if bad:
        if prev: d["sectorRel"] = prev
        print("PROBLEM sectors:", bad, "- old numbers kept")
    else:
        if h["d"][-1] == td:  # a second run on the same day replaces the first
            h["d"].pop()
            for k in keys: h["px"][k].pop()
            for k in hb: hb[k].pop()
        for k in keys:  # a split: put the older closes on the new scale
            v = h["px"][k]; r = got[k] / v[-1]
            if .72 < r < 1.39: continue
            c = min([x for n in (2, 3, 4, 5, 8, 10) for x in (n, 1 / n)], key=lambda x: abs(r / x - 1))
            if abs(r / c - 1) < .15:
                h["px"][k] = [round(x * c, 4) for x in v]; print("sectors: split in", k, "- older closes x", round(c, 4))
            else: print("PROBLEM sectors:", k, "moved", round((r - 1) * 100, 1), "% in a day")
        h["d"].append(td)
        for k in keys: h["px"][k].append(round(got[k], 4))
        try: br = breadth(d, td)
        except Exception as ex: br = {}; print("PROBLEM sector breadth:", repr(ex))
        for k in hb: hb[k].append(br.get(k, (None,))[0])
        h = {"d": h["d"][-KEEP:], "px": {k: h["px"][k][-KEEP:] for k in keys}, "br": {k: hb[k][-KEEP:] for k in hb}}; px, n = h["px"], len(h["d"])
        ch = lambda k, i: (px[k][i] / px[k][i - 1] - 1) * 100
        dn = next((i for i in range(n - 1, n - 11, -1) if ch("SPY", i) <= -.3), None)  # the last day SPY fell 0.3% or more, within ten days
        def rows(L):
            o = []
            for s, nm in L:
                q = rel(px, s, n - 1)[0]; p, m, w = (round(a - b, 1) + 0.0 for a, b in zip(own(px[s], n - 1), own(px["SPY"], n - 1)))
                since = (px[s][-1] / px[s][n - 21] - px["SPY"][-1] / px["SPY"][n - 21]) * 100
                o.append({"s": s, "name": nm, "q": q, "p": p, "m": m, "w": w, "chg": round(ch(s, n - 1), 2) + 0.0, "dn": None if dn is None else round(ch(s, dn), 1),
                          "m4": rel(px, s, n - 21)[1], "since": round(since, 1), "br": br.get(s, (None,))[0], "bn": br.get(s, (None, None))[1], "b3": stretch(h["br"][s])})  # m4 = its one-month number 20 trading days ago, since = against SPY from then to today
            return sorted(o, key=lambda r: -r["m"])
        d["sectorRel"] = {"date": td, "spyChg": round(ch("SPY", n - 1), 2) + 0.0, "then": h["d"][n - 21], "down": None if dn is None else {"date": h["d"][dn], "spy": round(ch("SPY", dn), 1)},
                          "sec": rows(SEC), "tech": rows(TECH)}
        adjust(d["sectorRel"], px, h["d"])
        json.dump(h, open(hp, "w", encoding="utf-8"), separators=(",", ":"))
        print("sectors", td, [(r["s"], r["a"], r["read"], r["p"], r["m"], r["w"], r["br"], r["bn"], r["b3"]) for r in d["sectorRel"]["sec"] + d["sectorRel"]["tech"]])
    json.dump(d, open(path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
def sector(t, e):
    g = load(GICS); assert e in dict(SEC), "unknown ETF " + e
    for s, _ in SEC: g[s] = sorted((set(g[s]) - {t}) | ({t} if s == e else set()))
    json.dump(g, open(GICS, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":")); print("added", t, "to", e)
if __name__ == "__main__": sector(*sys.argv[2:4]) if sys.argv[1] == "sector" else main(*sys.argv[1:4])
