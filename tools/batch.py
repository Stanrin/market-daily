# One TradingView run for many stocks (2026-12-22, to save TradingView calls), with a daily check against the original scripts.
#   python3 tools/batch.py board  LIST.json   (data routine: Board Helper 2, 20 symbols a run)
#   python3 tools/batch.py helper LIST.json   (screening routine: Liquid Panel Helper, 6 symbols a run, last 3 days)
# LIST = JSON list of EXCHANGE:TICKER. Run /tmp/tvx.py first, then this; do what it prints; repeat until it prints DONE.
#   RUN ORIGINAL [...]  run the original script on each of these symbols, one call per symbol
#   RUN BATCH {...}     one call of the batch script per line, "inputs" exactly as printed
#   GIVE UP [...]       the original failed twice too: treat these as failed symbols
#   MISMATCH ...        the batch differs from the original on a control symbol: every batch result is thrown away
# Good batch results are written to /tmp/tv/pine/<SAFE>.json in the same shape as an original result, so every later step reads them the same way.
import glob, json, os, re, sys
T = os.environ.get("TVX_OUT", "/tmp/tv")
safe = lambda s: re.sub(r"[^A-Za-z0-9.]", "_", s)
K = {
  "board": dict(orig="USER;6b1e041913d042689eeca3b0c8050958", batch="USER;3de167edb17642ef84d9e9ab68a58de1", n=20, days=1, last=36, t=37, bars=38,
                control=["AMEX:IWM", "NASDAQ:QQQ"], extra=1, vol=(7, 16, 17, 28, 34), vwap=(2, 4, 5), skip=()),
  "helper": dict(orig="USER;f6d264763e374a26bc0919c5469bcbc6", batch="USER;3c5e43755a9b43668831958eefe07dc3", n=6, days=3, last=18, t=19, bars=20,
                 control=["NASDAQ:AAPL"], extra=2, vol=(), vwap=(2, 3), skip=(13, 14)),
}
kind = sys.argv[1]; k = K[kind]
want = list(dict.fromkeys(json.load(open(sys.argv[2], encoding="utf-8"))))
stock = lambda s: s.split(":")[0] in ("NASDAQ", "NYSE", "AMEX", "CBOE") and s != "NASDAQ:NDX"
logs = [os.environ["TVX_LOG"]] if os.environ.get("TVX_LOG") else glob.glob(os.path.expanduser("~/.claude/projects/*/*.jsonl"))
if not logs: print("RUN ORIGINAL", json.dumps(want), "\n(no session log: batch not possible)"); sys.exit(0)
calls, res = {}, []
for line in open(max(logs, key=os.path.getmtime), encoding="utf-8", errors="replace"):
    try: c = (json.loads(line).get("message") or {}).get("content")
    except Exception: continue
    for b in c if isinstance(c, list) else []:
        if not isinstance(b, dict): continue
        if b.get("type") == "tool_use" and "run-pine-indicator" in b.get("name", ""):
            i = b.get("input") or {}
            if i.get("script_id") in (k["orig"], k["batch"]): calls[b.get("id")] = i
        elif b.get("type") == "tool_result" and b.get("tool_use_id") in calls:
            t = b.get("content")
            if isinstance(t, list): t = "".join(x.get("text", "") for x in t if isinstance(x, dict))
            res.append((calls[b["tool_use_id"]], t if isinstance(t, str) else ""))
orig, fails, tried, got = {}, {}, {}, {}
def rows(v):  # "values" in rows or columns format -> [(t, plots)]
    if isinstance(v, list): return [(r["t"], r["plots"]) for r in v]
    return [(t, {p: x[i] for p, x in v["plots"].items()}) for i, t in enumerate(v["t"])]
for i, text in res:
    if text.startswith("Error: result"):
        m = re.search(r"saved to:? ([^\s]+?\.(?:txt|json))", text)
        try: text = open(m.group(1), encoding="utf-8").read()
        except Exception: pass
    try: d = json.loads(text)
    except Exception: d = {}
    good = d.get("success") is True and isinstance(d.get("last_values"), dict)
    if not good and re.search(r"TOOL_QUOTA_EXCEEDED|cooldown|too_many_runs", text): continue
    if i["script_id"] == k["orig"]:
        s = i.get("symbol", "")
        if good: orig[s] = d
        else: fails[s] = fails.get(s, 0) + 1
        continue
    inp = i.get("inputs") or {}
    if isinstance(inp, str): inp = json.loads(inp)
    names = [str(inp.get(f"in_{j}", "")) for j in range(k["n"])]
    for s in set(names): tried[s] = tried.get(s, 0) + 1
    if not good: continue
    try: rr = [(t, p) for t, p in rows(d["values"]) if p.get("plot_0") is not None and 0 <= p["plot_0"] <= k["bars"]]
    except Exception: continue
    if sorted(int(p["plot_0"]) for t, p in rr) != list(range(k["bars"] + 1)): continue
    first = min(t for t, p in rr); by = {int(p["plot_0"]): p for t, p in rr}
    for j, s in enumerate(names):
        days = []
        for g in range(k["days"]):
            col = f"plot_{1 + j * k['days'] + g}"
            v = {r: by[r].get(col) for r in by}
            if v[k["t"]] is None: break
            days.append((int(round(v[k["t"]])), {f"plot_{r}": v[r] for r in range(k["last"] + 1)}, v[k["bars"]]))
        # every row must come from minutes after that day's 16:00 close, and the close must be there
        if days and first >= days[0][0] + 23400 and days[0][2] and days[0][1]["plot_4" if kind == "helper" else "plot_0"] is not None: got[s] = days
use = [s for s in want if stock(s)]
control = list(dict.fromkeys([c for c in k["control"]] + [s for s in use if s not in k["control"]][:k["extra"]])) if use else []
batchable = list(dict.fromkeys(control + use))
# --- daily check: original against batch, field by field
diff, checked = [], 0
for s in control:
    if s not in orig or s not in got: continue
    checked += 1
    o = {t: p for t, p in rows(orig[s]["values"])} if k["days"] > 1 and orig[s].get("values") else {}
    lv = orig[s]["last_values"]; o[lv["t"]] = lv["plots"]
    if got[s][0][0] != lv["t"]: diff.append((s, "date", lv["t"], got[s][0][0])); continue
    for t, p, _ in got[s]:
        if t not in o: continue
        for r in range(k["last"] + 1):
            if r in k["skip"]: continue
            a, b = o[t].get(f"plot_{r}"), p[f"plot_{r}"]
            if a is None and b is None: continue
            tol = 0.10 if r in k["vol"] else 0.003 if r in k["vwap"] else 1e-6
            size = abs(a or 0) if not (kind == "helper" and r in k["vwap"]) else 100.0  # these are already percentages
            if a is None or b is None or abs(a - b) > tol * max(size, 1e-3) + 1e-9: diff.append((s, r, a, b))
if diff:
    print("MISMATCH", json.dumps(diff[:8]));
    for s in got:
        p = f"{T}/pine/{safe(s)}.json"
        if s not in orig and os.path.exists(p) and json.load(open(p, encoding="utf-8")).get("batch"): os.remove(p)
    got = {}
day = next((orig[c]["last_values"]["t"] for c in control if c in orig), None)
usable = not diff and checked >= 1
if usable:
    try:
        old = json.load(open("data.json", encoding="utf-8"))
        nm = {x["s"]: x.get("name") for x in old["market"] + old["portfolio"] + old["mag7"] + old["filter"]["items"] + ((old.get("smallCap") or {}).get("items") or []) + ((old.get("others") or {}).get("items") or [])}
    except Exception: nm = {}
    os.makedirs(f"{T}/pine", exist_ok=True)
    for s in batchable:
        if s in orig or s not in got: continue
        if got[s][0][0] != day: del got[s]; continue  # not today's candle: ask the original
        out = {"success": True, "batch": True, "symbol": s, "description": nm.get(s) or "", "bars": int(got[s][0][2]),
               "last_values": {"t": got[s][0][0], "plots": got[s][0][1]}, "values": [{"t": t, "plots": p} for t, p, _ in reversed(got[s])]}
        json.dump(out, open(f"{T}/pine/{safe(s)}.json", "w", encoding="utf-8"), ensure_ascii=False)
gone = [s for s in dict.fromkeys(control + want) if s not in orig and fails.get(s, 0) >= 2]
single = [s for s in dict.fromkeys(control + want) if s not in orig and s not in gone and (s in control or not stock(s))]
rest = [s for s in batchable if s not in orig or s in control]
todo = [] if diff else [s for s in rest if s not in got and tried.get(s, 0) < 2]
if not diff and all(c in gone for c in control) and control: todo = []  # nothing to check against
if todo:
    if single: print("RUN ORIGINAL", json.dumps(single))
    for i in range(0, len(todo), k["n"]):
        b = todo[i:i + k["n"]]; b += [b[-1]] * (k["n"] - len(b))
        print("RUN BATCH", json.dumps({**{f"in_{j}": s for j, s in enumerate(b)}, f"in_{k['n']}": 0}))
elif got and any(c not in orig and c not in gone for c in control):
    print("RUN ORIGINAL", json.dumps(single))  # the check needs these first
else:
    single = list(dict.fromkeys(single + [s for s in batchable if s not in orig and s not in gone and (s not in got or not usable)]))
    if single: print("RUN ORIGINAL", json.dumps(single))
if gone: print("GIVE UP", json.dumps(gone))
if not todo and not single:
    print(f"DONE {kind}: {len(want)} symbols, original {sum(s in orig for s in want)}, batch {sum(s in got and s not in orig for s in want)}, controls checked {checked}, failed {len([s for s in gone if s in want])}")
