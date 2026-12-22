import json, os, re, sys, glob, datetime
# The three stocks that rose most over 20 days inside the brightest 板塊 ETF (2026-12-22, the user's request).
#   python3 tools/etftop.py code  <gauge_out.json>               prints one Pine script per call for the members of the ETF with the highest adj20
#   python3 tools/etftop.py build <gauge_out.json> <tradingDate>  reads this session's log and adds gauge.etfRel.top (prints TOP ... or NO TOP ...)
# Members: etfhold.json (weekly, tools/etfhold.py). Which number belongs to which stock is read back from the code that was really sent.
# Check: every call also asks for the ETF itself, and its 20-day % must equal the gauge's own number, or nothing is written.
N = 39  # with the ETF itself 40, the most request.security calls one script may make
EXCH = {"RSPT": "AMEX", "IGV": "CBOE", "SMH": "NASDAQ", "XLV": "AMEX", "XLU": "AMEX", "XLP": "AMEX"}
mode, gp = sys.argv[1:3]
G = json.load(open(gp, encoding="utf-8")); R = (G or {}).get("etfRel") or {}
rows = [r for r in R.get("rows") or [] if r.get("adj20") is not None and r.get("perf20") is not None]
def no(why):
    if R.pop("top", None) is not None: json.dump(G, open(gp, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("NO TOP:", why); sys.exit(0)
if not rows: no("no etfRel rows")
best = max(rows, key=lambda r: r["adj20"]); e = best["s"]; me = EXCH[e] + ":" + e
H = json.load(open("etfhold.json", encoding="utf-8")); mem = [s for s in H.get(e) or [] if re.fullmatch(r"[A-Z]+:[A-Z.]+", s)]
if len(mem) < 15: no(f"etfhold.json has no list for {e}")
if mode == "code":
    parts = [mem[i:i + N] for i in range(0, len(mem), N)]
    print(f"{e}: {len(mem)} members, {len(parts)} calls")
    for i, p in enumerate(parts):
        print(f"--- call {i + 1}\n//@version=6\nindicator(\"ETFTOP {e} {i + 1}\")\nf(simple string s) => request.security(s, \"D\", (close / close[20] - 1) * 100, ignore_invalid_symbol = true)")
        print("\n".join(f'plot(f("{s}"))' for s in [me] + p))
    sys.exit(0)
day = sys.argv[3]
logs = [os.environ["TVX_LOG"]] if os.environ.get("TVX_LOG") else glob.glob(os.path.expanduser("~/.claude/projects/*/*.jsonl"))
if not logs: no("no session log")
calls, val = {}, {}
for line in open(max(logs, key=os.path.getmtime), encoding="utf-8", errors="replace"):
    try: c = (json.loads(line).get("message") or {}).get("content")
    except Exception: continue
    for b in c if isinstance(c, list) else []:
        if not isinstance(b, dict): continue
        if b.get("type") == "tool_use" and "run-pine-indicator" in b.get("name", ""):
            code = (b.get("input") or {}).get("code") or ""
            if f'"ETFTOP {e} ' in code: calls[b.get("id")] = re.findall(r'plot\(f\("([^"]+)"\)\)', code)
        elif b.get("type") == "tool_result" and b.get("tool_use_id") in calls:
            t = b.get("content")
            if isinstance(t, list): t = "".join(x.get("text", "") for x in t if isinstance(x, dict))
            try: d = json.loads(t)
            except Exception: continue
            if d.get("success") is not True: continue
            lv, syms = d["last_values"], calls[b["tool_use_id"]]
            if datetime.datetime.fromtimestamp(lv["t"], datetime.timezone.utc).strftime("%Y-%m-%d") != day or d.get("last_bar_forming"): no("the values are not from the last closed day")
            x = lv["plots"].get("plot_0")
            if syms[0] != me or x is None or abs(x - best["perf20"]) > 0.1: no(f"check failed: {me} {x} against {best['perf20']}")
            for i, s in enumerate(syms[1:], 1): val[s] = lv["plots"].get(f"plot_{i}")
have = [s for s in mem if val.get(s) is not None]
if len(have) < 0.95 * len(mem): no(f"only {len(have)} of {len(mem)} members have a number")
top = sorted(have, key=lambda s: -val[s])[:3]
R["top"] = {"etf": e, "asOf": (H.get("asOf") or {}).get(e), "n": len(have), "items": [{"s": s, "perf20": round(val[s], 2)} for s in top]}
json.dump(G, open(gp, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("TOP", e, f"{len(have)}/{len(mem)}", " ".join(f"{s} {val[s]:+.1f}%" for s in top))
