# 防守板塊廣度 (2026-12-22, the user): share of the XLP, XLU and XLV stocks that close above their own EMA9 and EMA21, one stock one vote.
#   python3 tools/defbreadth.py names defetf.json etfhold.json                          -> prints the ticker list for ONE screener call
#   python3 tools/defbreadth.py build data.json OLD_data.json defetf.json etfhold.json  -> writes data.json "defBreadth" and "techBreadth" (60 days kept)
# techBreadth (2026-12-25, the user; CIBR added 2026-12-27, the user): the same share for the SMH, IGV and CIBR stocks (etfhold.json, EXCHANGE:TICKER; an ETF without a list there is left out), shown beside the defensive chart. It never turns red.
# Prices come from /tmp/tv/screener/name_close_EMA9_EMA21.json (saved by tvx.py). Holdings: defetf.json (SSGA files, refreshed weekly).
# red = all three ETFs have TH % or more above EMA21 at once; the only level of the many tried that held in both halves
# (backtests/2026-12-22-def-breadth.md: weak evidence). Never change TH without a new backtest.
import json, os, sys
SKIP = {"PEG", "BF.B"}  # the TradingView screener reads PEG as a column and then drops the whole name filter; BF.B is never returned
ETFS = [("XLP", "必需消費"), ("XLU", "公用事業"), ("XLV", "醫療保健")]
TECH = [("SMH", "半導體"), ("IGV", "軟件"), ("CIBR", "網安")]
TH, KEEP = 80, 60
XTRA = "SPY XLC XLK XLY XLF XLI XLB XLE XLV XLP XLU XLRE SMH IGV CIBR".split()  # 2026-12-23: the same call also brings the closes tools/sectors.py needs
load = lambda p: json.load(open(p, encoding="utf-8"))
tk = lambda s: s.split(":")[1]
if sys.argv[1] == "names":
    h, g = load(sys.argv[2]), load(sys.argv[3]); print(json.dumps(sorted(({t for e, _ in ETFS for t in h[e]} | {tk(s) for e, _ in TECH for s in g.get(e) or []}) - SKIP - set(XTRA)) + XTRA))
elif sys.argv[1] == "build":
    path, h, g = sys.argv[2], load(sys.argv[4]), load(sys.argv[5]); d = load(path); td = d["tradingDate"]
    old = load(sys.argv[3]) if os.path.exists(sys.argv[3]) else {}; prev, tprev = old.get("defBreadth") or {}, old.get("techBreadth") or {}
    f = os.environ.get("TVX_OUT", "/tmp/tv") + "/screener/name_close_EMA9_EMA21.json"
    want = ({t for e, _ in ETFS for t in h[e]} | {tk(s) for e, _ in TECH for s in g.get(e) or []}) - SKIP; bad = None; rows = []
    raw = load(f)["data"]["rows"] if os.path.exists(f) else []
    if not raw: bad = "no screener result"
    elif any(r.get("name") not in want and r.get("name") not in XTRA for r in raw): bad = "the screener ignored the name filter"
    else:
        got = {r["name"]: r for r in raw if None not in (r.get("close"), r.get("EMA9"), r.get("EMA21"))}
        for e, name in ETFS:
            ask = [t for t in h[e] if t not in SKIP]; ok = [got[t] for t in ask if t in got]
            if len(ok) < 0.9 * len(ask): bad = f"{e} has only {len(ok)} of {len(ask)}"; break
            pc = lambda k: round(100 * sum(r["close"] > r[k] for r in ok) / len(ok), 1)
            rows.append({"s": e, "name": name, "e9": pc("EMA9"), "e21": pc("EMA21"), "n": len(ok)})
    if bad:
        if prev: d["defBreadth"] = prev
        print("PROBLEM defbreadth:", bad, "- old numbers kept")
    else:
        hist = [{"date": td, **{r["s"]: [r["e9"], r["e21"]] for r in rows}}] + [x for x in prev.get("hist", []) if x["date"] != td]
        d["defBreadth"] = {"date": td, "asOf": h.get("asOf"), "th": TH, "red": all(r["e21"] >= TH for r in rows), "rows": rows, "hist": hist[:KEEP]}
        print("defbreadth", [(r["s"], r["e9"], r["e21"], r["n"]) for r in rows], "red", d["defBreadth"]["red"])
    # SMH, IGV and CIBR: checked on their own, so a gap here never stops the defensive numbers
    tbad, trows = bad if not raw or bad == "the screener ignored the name filter" else None, []
    if not tbad:
        gs = {r["symbol"]: r for r in raw if None not in (r.get("close"), r.get("EMA9"), r.get("EMA21"))}
        for e, name in [x for x in TECH if g.get(x[0])]:
            ask = [s for s in g[e] if tk(s) not in SKIP]; ok = [gs[s] for s in ask if s in gs]
            if len(ok) < 0.9 * len(ask): tbad = f"{e} has only {len(ok)} of {len(ask)}: missing {[s for s in ask if s not in gs][:12]}"; break
            pc = lambda k: round(100 * sum(r["close"] > r[k] for r in ok) / len(ok), 1)
            trows.append({"s": e, "name": name, "e9": pc("EMA9"), "e21": pc("EMA21"), "n": len(ok), "asOf": (g.get("asOf") or {}).get(e)})
    if tbad:
        if tprev: d["techBreadth"] = tprev
        print("PROBLEM techbreadth:", tbad, "- old numbers kept")
    else:
        hist = [{"date": td, **{r["s"]: [r["e9"], r["e21"]] for r in trows}}] + [x for x in tprev.get("hist", []) if x["date"] != td]
        d["techBreadth"] = {"date": td, "asOf": (g.get("asOf") or {}).get("SMH"), "rows": trows, "hist": hist[:KEEP]}
        print("techbreadth", [(r["s"], r["e9"], r["e21"], r["n"]) for r in trows])
    json.dump(d, open(path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
