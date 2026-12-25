# 2026-12-23 (user): the 板塊 sub page (#sectors) = how each of the 11 sectors did against SPY, plus three tech groups. No TradingView call of its own.
#   python3 tools/sectors.py data.json OLD_data.json history/sector_close.json  -> adds today's closes to the history file and writes data.json "sectorRel"
# Closes come from /tmp/tv/screener/name_close_EMA9_EMA21.json (the STEP 4G call; tools/defbreadth.py names lists these ETFs too).
# Numbers = the ETF / SPY ratio today against its ratio 60 / 20 / 5 trading days ago in %, the start averaged over 5 / 5 / 3 days so that one wild
# day does not decide the reading (backtests/2026-12-23-sector-rel.md: strong sectors did not go on to beat weak ones, so the page only describes).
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
def main(path, oldp, hp):
    d, h = load(path), load(hp); td = d["tradingDate"]; keys = ["SPY"] + [s for s, _ in SEC + TECH]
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
        for k in keys:  # a split: put the older closes on the new scale
            v = h["px"][k]; r = got[k] / v[-1]
            if .72 < r < 1.39: continue
            c = min([x for n in (2, 3, 4, 5, 8, 10) for x in (n, 1 / n)], key=lambda x: abs(r / x - 1))
            if abs(r / c - 1) < .15:
                h["px"][k] = [round(x * c, 4) for x in v]; print("sectors: split in", k, "- older closes x", round(c, 4))
            else: print("PROBLEM sectors:", k, "moved", round((r - 1) * 100, 1), "% in a day")
        h["d"].append(td)
        for k in keys: h["px"][k].append(round(got[k], 4))
        h = {"d": h["d"][-KEEP:], "px": {k: h["px"][k][-KEEP:] for k in keys}}; px, n = h["px"], len(h["d"])
        ch = lambda k, i: (px[k][i] / px[k][i - 1] - 1) * 100
        dn = next((i for i in range(n - 1, n - 11, -1) if ch("SPY", i) <= -.3), None)  # the last day SPY fell 0.3% or more, within ten days
        def rows(L):
            o = []
            for s, nm in L:
                q, m, w = rel(px, s, n - 1); p = before(px, s, n - 1)
                since = (px[s][-1] / px[s][n - 21] - px["SPY"][-1] / px["SPY"][n - 21]) * 100
                o.append({"s": s, "name": nm, "q": q, "p": p, "m": m, "w": w, "read": read(p, m), "dn": None if dn is None else round(ch(s, dn), 1),
                          "m4": rel(px, s, n - 21)[1], "since": round(since, 1)})  # m4 = its one-month number 20 trading days ago, since = against SPY from then to today
            return sorted(o, key=lambda r: -r["m"])
        d["sectorRel"] = {"date": td, "then": h["d"][n - 21], "down": None if dn is None else {"date": h["d"][dn], "spy": round(ch("SPY", dn), 1)},
                          "sec": rows(SEC), "tech": rows(TECH)}
        json.dump(h, open(hp, "w", encoding="utf-8"), separators=(",", ":"))
        print("sectors", td, [(r["s"], r["p"], r["m"], r["w"], r["read"]) for r in d["sectorRel"]["sec"] + d["sectorRel"]["tech"]])
    json.dump(d, open(path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
if __name__ == "__main__": main(*sys.argv[1:4])
