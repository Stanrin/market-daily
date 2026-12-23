import json, os, re, glob, sys
# usage: python3 /tmp/tvx.py
# Reads this session's own log and saves every TradingView result to /tmp/tv/, so nothing has to be copied by hand:
#   /tmp/tv/pine/<SAFE>.json   newest successful mcp-tv-run-pine-indicator response per symbol (exactly as returned)
#   /tmp/tv/ohlcv/<SAFE>__<count>.json   newest successful mcp-tv-get-ohlcv response per symbol and count
#   /tmp/tv/calendar.json   newest successful mcp-tv-get-economic-calendar response
#   /tmp/tv/screener/<COLUMNS>.json   newest successful mcp-tv-run-screener response per column list (columns joined by _, 2026-12-10)
#   /tmp/tv/batch.json   the "data" of every successful mcp-tv-get-symbol-data-batch call merged into one {symbol: {column: value}} (2026-12-24)
# <SAFE> = symbol with every character that is not A-Z, a-z, 0-9 or . replaced by _ (NASDAQ:PANW -> NASDAQ_PANW).
# It prints how many it has, and the error of every call that has no successful result yet.
OUT = os.environ.get("TVX_OUT", "/tmp/tv")
def safe(s): return re.sub(r"[^A-Za-z0-9.]", "_", s)
logs = [os.environ["TVX_LOG"]] if os.environ.get("TVX_LOG") else glob.glob(os.path.expanduser("~/.claude/projects/*/*.jsonl"))
if not logs:
    print("TVX: no session log found - save results by hand"); sys.exit(1)
log = max(logs, key=os.path.getmtime)
calls, results = {}, []
for line in open(log, encoding="utf-8", errors="replace"):
    try: e = json.loads(line)
    except Exception: continue
    m = e.get("message") or {}
    c = m.get("content")
    if not isinstance(c, list): continue
    for b in c:
        if not isinstance(b, dict): continue
        if b.get("type") == "tool_use":
            n = b.get("name", "")
            k = "pine" if "run-pine-indicator" in n else "ohlcv" if "get-ohlcv" in n else "cal" if "get-economic-calendar" in n else "scr" if "run-screener" in n else "batch" if "get-symbol-data-batch" in n else None
            if k == "pine" and (b.get("input") or {}).get("script_id") in ("USER;3de167edb17642ef84d9e9ab68a58de1", "USER;3c5e43755a9b43668831958eefe07dc3"): k = None  # batch runs: tools/batch.py reads them
            if k: calls[b.get("id")] = (k, b.get("input") or {})
        elif b.get("type") == "tool_result":
            t = b.get("content")
            if isinstance(t, list): t = "".join(x.get("text", "") for x in t if isinstance(x, dict))
            results.append((b.get("tool_use_id"), t if isinstance(t, str) else ""))
for d in ("pine", "ohlcv", "screener"): os.makedirs(f"{OUT}/{d}", exist_ok=True)
ok, err = {}, {}
for tid, text in results:
    if tid not in calls: continue
    k, inp = calls[tid]
    sym = ",".join(inp.get("symbols") or []) if k == "batch" else inp.get("symbol", "") if k != "scr" else "_".join(safe(c) for c in (inp.get("columns") or []))
    key = (k, sym, inp.get("count") if k == "ohlcv" else None)
    raw = text
    mm = re.search(r"saved to:? ([^\s]+?\.(?:txt|json))", text) if text.startswith(("Error: result", "<persisted-output>")) else None  # long results are saved to a file
    if mm:
        try: raw = open(mm.group(1), encoding="utf-8").read()
        except Exception as x: err[key] = f"saved file unreadable: {x}"; continue
    try:
        d = json.loads(raw)
        if isinstance(d, list): raw = "".join(b.get("text", "") for b in d if isinstance(b, dict)); d = json.loads(raw)
    except Exception: err[key] = text[:160].replace("\n", " "); continue
    good = (k == "pine" and d.get("success") is True and isinstance(d.get("last_values"), dict)) or \
           (k == "ohlcv" and bool(d.get("bars"))) or \
           (k == "cal" and isinstance(d.get("result"), list)) or \
           (k == "scr" and d.get("success") is True and isinstance((d.get("data") or {}).get("rows"), list)) or \
           (k == "batch" and d.get("success") is True and isinstance(d.get("data"), dict))
    if not good: err[key] = raw[:160].replace("\n", " "); continue
    ok[key] = raw
    err.pop(key, None)
bat = {}
for (k, sym, cnt), raw in ok.items():
    if k == "batch": bat.update(json.loads(raw)["data"]); continue
    p = f"{OUT}/pine/{safe(sym)}.json" if k == "pine" else f"{OUT}/ohlcv/{safe(sym)}__{cnt}.json" if k == "ohlcv" else f"{OUT}/screener/{sym}.json" if k == "scr" else f"{OUT}/calendar.json"
    open(p, "w", encoding="utf-8").write(raw)
if bat: json.dump(bat, open(f"{OUT}/batch.json", "w"))
n = lambda k: sum(1 for x in ok if x[0] == k)
print(f"TVX pine {n('pine')} ohlcv {n('ohlcv')} calendar {n('cal')} screener {n('scr')} batch {n('batch')}")
for (k, sym, cnt), msg in err.items():
    if (k, sym, cnt) not in ok: print(f"FAILED {k} {sym} {cnt or ''}: {msg}")
