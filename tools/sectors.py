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
#   python3 tools/sectors.py sector TICKER XLK   -> adds one new S&P 500 stock to history/sp500_sector.json (only for a name on the NEED_SECTOR line)
import json, os, sys
SEC = [("XLC", "通訊服務"), ("XLK", "資訊科技"), ("XLY", "非必需消費"), ("XLF", "金融"), ("XLI", "工業"), ("XLB", "物料"), ("XLE", "能源"),
       ("XLV", "醫療保健"), ("XLP", "必需消費"), ("XLU", "公用事業"), ("XLRE", "房地產")]
TECH = [("SMH", "半導體"), ("IGV", "軟件"), ("CIBR", "網安")]
N, KEEP, NEAR = ((60, 2), (20, 2), (5, 1)), 130, 1.0
load = lambda p: json.load(open(p, encoding="utf-8"))
def read(p, m):  # 2026-12-26 (user): the two months BEFORE the last month against the last month (no overlap; three months holds the last month, so one good month could read as "always strong")
    return ("強" if p > NEAR else "轉強") if m > NEAR else ("弱" if p < -NEAR else "轉弱") if m < -NEAR else "平"
def rel(px, s, i):
    r, o = [a / b for a, b in zip(px[s], px["SPY"])], []
    for n, w in N:
        b = r[i - n - w:i - n + w + 1]; o.append(round((r[i] / (sum(b) / len(b)) - 1) * 100, 1))
    return o
def before(px, s, i):  # against SPY from 60 to 20 trading days ago
    r = [a / b for a, b in zip(px[s], px["SPY"])]; b, e = (r[i - n - w:i - n + w + 1] for n, w in N[:2])
    return round((sum(e) / len(e) / (sum(b) / len(b)) - 1) * 100, 1)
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
                q, m, w = rel(px, s, n - 1); p = before(px, s, n - 1)
                since = (px[s][-1] / px[s][n - 21] - px["SPY"][-1] / px["SPY"][n - 21]) * 100
                o.append({"s": s, "name": nm, "q": q, "p": p, "m": m, "w": w, "read": read(p, m), "dn": None if dn is None else round(ch(s, dn), 1),
                          "m4": rel(px, s, n - 21)[1], "since": round(since, 1), "br": br.get(s, (None,))[0], "bn": br.get(s, (None, None))[1], "b3": stretch(h["br"][s])})  # m4 = its one-month number 20 trading days ago, since = against SPY from then to today
            return sorted(o, key=lambda r: -r["m"])
        d["sectorRel"] = {"date": td, "then": h["d"][n - 21], "down": None if dn is None else {"date": h["d"][dn], "spy": round(ch("SPY", dn), 1)},
                          "sec": rows(SEC), "tech": rows(TECH)}
        json.dump(h, open(hp, "w", encoding="utf-8"), separators=(",", ":"))
        print("sectors", td, [(r["s"], r["p"], r["m"], r["w"], r["read"], r["br"], r["bn"], r["b3"]) for r in d["sectorRel"]["sec"] + d["sectorRel"]["tech"]])
    json.dump(d, open(path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
def sector(t, e):
    g = load(GICS); assert e in dict(SEC), "unknown ETF " + e
    for s, _ in SEC: g[s] = sorted((set(g[s]) - {t}) | ({t} if s == e else set()))
    json.dump(g, open(GICS, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":")); print("added", t, "to", e)
if __name__ == "__main__": sector(*sys.argv[2:4]) if sys.argv[1] == "sector" else main(*sys.argv[1:4])
