# Semi-Liquid list from the two batch scripts (2026-12-22, to save TradingView calls). Used by prompts/1-screening.md step 8B.
#   python3 tools/semi.py pre   CAND.json LIQUID.json            -> prints the inputs of every Prefilter batch still to run
#   python3 tools/semi.py panel CAND.json LIQUID.json            -> prints the inputs of every Panel Batch still to run
#   python3 tools/semi.py final CAND.json LIQUID.json ALREADY.json -> prints NEED_HELPER, or writes /tmp/tv/semi.json and /tmp/tv/semi_watchlist.json
#   python3 tools/semi.py tech  ALL.json OUT.json                -> writes the 資訊科技 names of ALL to OUT (Liquid candidates, step 4), or prints NEED_SECTOR
# 2026-12-22 (the user): Liquid, filter and Semi-Liquid take 資訊科技 only. tools/it_names.json says which symbols are; pre prints NEED_SECTOR for symbols it
#   does not know, the routine writes {"EXCHANGE:TICKER": true or false} to /tmp/tv/it_extra.json (true = GICS Information Technology) and runs pre again.
# 2026-12-26 (the user): the 52W-high AVWAP (bits 4 and 128) counts only for names entering the list; names in ALREADY leave by EMA21 (bit 256) and the other conditions.
# 2026-12-26 (the user): RSI 14 >= 40 (bit 32) is no longer a condition; the batch script still sets the bit, it is ignored here.
# 2026-12-26 (the user): GAAP diluted EPS of the last 12 months must be > 0 (last quarter when there is no 12-month number). final prints NEED_GAAP and writes
#   /tmp/tv/gaap_semi.json; tools/gaap.py gets the numbers (gaap.json, gaap_none.json), then run final again.
# CAND = screener candidates, LIQUID = today's new Liquid, ALREADY = names with pullback grace; each a JSON list of EXCHANGE:TICKER.
# Results are read from /tmp/tv (written by /tmp/tvx.py): pre.json, pan.json, pine/<SAFE>.json.
import json, os, re, sys
T = os.environ.get("TVX_OUT", "/tmp/tv")
safe = lambda s: re.sub(r"[^A-Za-z0-9.]", "_", s)
def load(p): return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
def helper(s): return ((load(f"{T}/pine/{safe(s)}.json") or {}).get("last_values") or {}).get("plots") or {}
def universe(cand, liquid):
    out = [s for s in dict.fromkeys(cand) if s not in liquid]
    # 高成交細市值: Liquid candidates that miss Liquid only because the market cap is 1B-5B
    for f in sorted(os.listdir(f"{T}/pine")) if os.path.isdir(f"{T}/pine") else []:
        j = load(f"{T}/pine/{f}"); s = j.get("symbol"); p = (j.get("last_values") or {}).get("plots") or {}
        if s and s not in liquid and s not in out and p.get("plot_5") is not None and 1 <= p["plot_5"] < 5 and (p.get("plot_4") or 0) >= 10: out.append(s)
    return out
def batches(todo):
    n = [todo[i:i + 12] for i in range(0, len(todo), 12)]
    print(len(todo), "symbols,", len(n), "batches")
    for b in n:
        b = b + [b[-1]] * (12 - len(b))
        print(json.dumps({f"in_{i}": s for i, s in enumerate(b)}))
_n = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "it_names.json"), encoding="utf-8")); _x = load(f"{T}/it_extra.json")
tech = {**{s: False for s in _n["other"]}, **{s: True for s in _n["it"]}}; tech = {**_x, **tech}
if sys.argv[1] == "tech":
    allc = list(dict.fromkeys(load(sys.argv[2]))); unknown = [s for s in allc if s not in tech]
    if unknown: print("NEED_SECTOR", json.dumps(unknown)); sys.exit(0)
    out = [s for s in allc if tech[s] is True]; json.dump(out, open(sys.argv[3], "w"))
    print("ALL", len(allc), "TECH", len(out)); sys.exit(0)
cmd, cand, liquid = sys.argv[1], load(sys.argv[2]), set(load(sys.argv[3]))
uni, pre, pan = universe(cand, liquid), load(f"{T}/pre.json"), load(f"{T}/pan.json")
unknown = [s for s in uni if s not in tech]
if unknown and cmd == "pre": print("NEED_SECTOR", json.dumps(unknown)); sys.exit(0)
if unknown: print("left out, sector unknown:", unknown)
uni = [s for s in uni if tech.get(s) is True]
keep = [s for s in uni if not (pre.get(s) or {}).get("drop")]
if cmd == "pre": batches([s for s in uni if s not in pre])
elif cmd == "panel": batches([s for s in keep if s not in pan or pan[s].get("bars") is None])
elif cmd == "final":
    already = set(load(sys.argv[4])); need, bad, ok, st, ng, loss = [], [], [], [], [], []; gaap = {**load(f"{T}/gaap_none.json"), **load(f"{T}/gaap.json")}
    for s in keep:
        x, q, h = pan.get(s) or {}, pre.get(s), helper(s)
        if x.get("bars") is None or x.get("mask") is None: bad.append(s); continue
        young = x["bars"] < 252
        if (x.get("mcap") or 0) < 1: continue
        if q is None:  # its Prefilter batch failed: fundamentals from the Helper
            if not h: need.append(s); continue
            q = {"rev": h.get("plot_6"), "eps": h.get("plot_7"), "fcf": h.get("plot_17")}
        if q.get("eps") is None or q["eps"] < 0.000001: continue
        if not (young if q.get("rev") is None else q["rev"] > 10): continue
        fcf = q.get("fcf")
        if fcf is None:
            if not young: continue
            if not h: need.append(s); continue
            fcf = h.get("plot_18")
        if fcf is None or fcf <= 0: continue
        if s not in gaap: ng.append(s); continue
        e = gaap[s]["ttm"] if gaap[s]["ttm"] is not None else gaap[s]["fq"]
        if e is None or e <= 0: loss.append(s); continue
        ok.append(s)
        if (int(x["mask"]) & (1 | 2 | 8 | 64 | 256 if s in already else 1 | 2 | 4 | 8 | 16 | 64)) == 0: st.append(s)
    if need: print("NEED_HELPER", json.dumps(need)); sys.exit(0)
    if ng: json.dump(ng, open(f"{T}/gaap_semi.json", "w")); print("NEED_GAAP", len(ng), "symbols written to", f"{T}/gaap_semi.json"); sys.exit(0)
    if loss: print("left out, GAAP EPS of the last 12 months not above 0:", loss)
    print("candidates", len(uni), "after prefilter", len(keep), "no panel result", len(bad), bad[:20])
    if len(bad) > 0.1 * max(1, len(keep)): print("ABORT: more than 10% have no result"); sys.exit(1)
    k = lambda s: -(pan[s].get("d52h") if pan[s].get("d52h") is not None else -999)
    st.sort(key=k); rest = sorted((s for s in ok if s not in st), key=k)
    json.dump({"pass": st, "rest": rest}, open(f"{T}/semi.json", "w"))
    wl = (["###強勢股"] + st if st else []) + (["###其他"] + rest if rest else [])
    json.dump(wl, open(f"{T}/semi_watchlist.json", "w", encoding="utf-8"), ensure_ascii=False)
    print("Semi-Liquid", len(ok), "strong", len(st), "grace", [s for s in st if int(pan[s]["mask"]) & 16])
    print("WATCHLIST", json.dumps(wl, ensure_ascii=False))
