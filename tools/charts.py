import json, os, re, sys, glob
# usage: python3 /tmp/charts.py <json list of chart symbols> [charts dir]
# Updates charts/<SAFE>.json from the HELPER results in /tmp/tv/pine (plots 25-34 = today's o,h,l,v and the previous bar's t,o,h,l,c,v).
# A chart is extended by one bar only when its last bar is exactly the previous bar (same time and same prices);
# otherwise (new symbol, split, missed day, missing values) the symbol is listed as NEED_FULL and must be rebuilt
# from a full mcp-tv-get-ohlcv count 8000 response (/tmp/tv/ohlcv/<SAFE>__8000.json; 3000 until 2026-12-23), which this script uses when present.
TV = os.environ.get("TVX_OUT", "/tmp/tv")
syms = json.loads(sys.argv[1]) if sys.argv[1].startswith("[") else json.load(open(sys.argv[1]))
cdir = sys.argv[2] if len(sys.argv) > 2 else "charts"
KEEP_BY = {"COINBASE:BTCUSD": 1000}  # 2026-12-22: BTC has 7 bars a week, 520 were too few for its weekly MACD to match TradingView
def safe(s): return re.sub(r"[^A-Za-z0-9.]", "_", s)
def same(a, b): return a is not None and b is not None and abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))
os.makedirs(cdir, exist_ok=True)
need, done, bad = [], [], []
for s in syms:
    KEEP = KEEP_BY.get(s, 520)
    try: pv = json.load(open(f"{TV}/pine/{safe(s)}.json"))["last_values"]
    except Exception: bad.append(f"{s}: no HELPER result"); continue
    T, p = pv["t"], pv["plots"]
    path = f"{cdir}/{safe(s)}.json"
    full = next((p for p in (f"{TV}/ohlcv/{safe(s)}__{k}.json" for k in (8000, 3000)) if os.path.exists(p)), "")
    out = None
    if os.path.exists(full):
        b = json.load(open(full))["bars"]
        if isinstance(b, list): b = {k: [r[k] for r in b] for k in ("t", "o", "h", "l", "c", "v")}
        idx = [i for i, t in enumerate(b["t"]) if t <= T][-KEEP:]
        out = {"s": s, **{k: [b[k][i] for i in idx] for k in ("t", "o", "h", "l", "c", "v")}}
    elif os.path.exists(path):
        ch = json.load(open(path))
        today = [p.get(f"plot_{i}") for i in (25, 26, 27, 0, 28)]
        prev = [p.get(f"plot_{i}") for i in (29, 30, 31, 32, 33, 34)]
        if None not in today and None not in prev and ch.get("t"):
            pt = int(round(prev[0]))
            def matches(i): return ch["t"][i] == pt and all(same(ch[k][i], x) for k, x in zip("ohlc", prev[1:5]))
            if ch["t"][-1] == pt and matches(-1):
                keep_n = len(ch["t"])
            elif ch["t"][-1] == T and len(ch["t"]) > 1 and matches(-2):
                keep_n = len(ch["t"]) - 1   # today's bar is already there (re-run): replace it
            else:
                keep_n = None
            if keep_n:
                out = {"s": s}
                for k in ("t", "o", "h", "l", "c", "v"): out[k] = ch[k][:keep_n]
                out["v"][-1] = prev[5]
                for k, x in zip(("t", "o", "h", "l", "c", "v"), [T] + today):
                    out[k].append(x)
                for k in ("t", "o", "h", "l", "c", "v"): out[k] = out[k][-KEEP:]
    if out is None: need.append(s); continue
    if not out["t"] or out["t"][-1] != T or not same(out["c"][-1], p["plot_0"]):
        bad.append(f"{s}: last bar does not match HELPER close"); continue
    json.dump(out, open(path, "w"), separators=(",", ":"))
    done.append(s)
keep = {f"{safe(s)}.json" for s in syms}
gone = [f for f in os.listdir(cdir) if f.endswith(".json") and f not in keep]
for f in gone: os.remove(f"{cdir}/{f}")
print(f"CHARTS written {len(done)} removed {len(gone)}")
print("NEED_FULL " + json.dumps(need))
for x in bad: print("PROBLEM " + x)
