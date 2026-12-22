# Daily bars for the gauge, the ETF history and the former leaders, without loading them into the conversation (2026-12-22, the user: save tokens).
#   python3 tools/hist.py <NDX lastClosedT> <N> SYMBOL [SYMBOL ...]      (run in the repo, after STEP 6; run /tmp/tvx.py first)
# Writes /tmp/hist/<SAFE>__<N>.json = the last N daily bars, the same shape as a get-ohlcv response with count N. Source, in this order:
#   1. charts/<SAFE>.json, when it already ends on the last closed day (no TradingView call needed)
#   2. /tmp/tv/ohlcv/<SAFE>__2000.json, then __<N>.json (fetched in this run)
# Prints READY <how many> and FETCH [...] = the symbols that still need a get-ohlcv call with count 2000
# (a result that long is saved to a file by the tool runner, so only a short preview reaches the conversation).
import datetime, json, os, re, sys
TV, OUT, CH = os.environ.get("TVX_OUT", "/tmp/tv"), os.environ.get("HIST_OUT", "/tmp/hist"), os.environ.get("HIST_CHARTS", "charts")
safe = lambda s: re.sub(r"[^A-Za-z0-9.]", "_", s)
day = lambda t: datetime.datetime.fromtimestamp(int(t), datetime.timezone.utc).date()
last_t, n, syms = int(sys.argv[1]), int(sys.argv[2]), list(dict.fromkeys(sys.argv[3:]))
KEYS = ("t", "o", "h", "l", "c", "v")
def load(p, chart):
    try: j = json.load(open(p, encoding="utf-8")); b = j.get("bars", j)
    except Exception: return None
    if isinstance(b, list): b = {k: [x.get(k) for x in b] for k in KEYS}
    if not b.get("t") or not b.get("c") or len(b["t"]) != len(b["c"]): return None
    if chart and (day(b["t"][-1]) != day(last_t) or any(len(b.get(k) or []) != len(b["t"]) for k in KEYS)): return None
    return {k: b[k][-n:] for k in KEYS if b.get(k)}
os.makedirs(OUT, exist_ok=True)
need, src = [], [0, 0]
for s in syms:
    b = load(f"{CH}/{safe(s)}.json", True); i = 0
    if not b: b = load(f"{TV}/ohlcv/{safe(s)}__2000.json", False) or load(f"{TV}/ohlcv/{safe(s)}__{n}.json", False); i = 1
    p = f"{OUT}/{safe(s)}__{n}.json"
    if not b:
        need.append(s)
        if os.path.exists(p): os.remove(p)
        continue
    src[i] += 1
    json.dump({"bars": b}, open(p, "w", encoding="utf-8"), separators=(",", ":"))
print(f"READY {sum(src)} of {len(syms)} (from charts {src[0]}, fetched {src[1]})")
print("FETCH", json.dumps(need))
