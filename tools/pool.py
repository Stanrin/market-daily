# How many names of every sub-sector meet the 基本條件 of the list (2026-12-27, the user: the total = names that pass the basics, on the list or not). prompts/1-screening.md step 8C.
#   python3 tools/pool.py YYYY-MM-DD [force]   -> prints what is still to run, or writes "pool" into screen.json and prints POOL OK, or prints POOL FAILED (nothing written)
# pool = {"date", "main": {sub: n}, "semi": {sub: n}, "x": {symbol: sub}, "f": {symbol: [1 or 0, shares in billions, day checked]}}; the page shows a count only when the date is the list's own day.
#   main = 30-day turnover >= 500M, market cap >= 5B; semi = turnover >= 100M, price >= 10, market cap >= 1B and not in main; both: revenue YoY > 10%, adjusted EPS > 0, FCF TTM > 0.
#   No strong condition is used (ADR/ATR is one). Technology names only; another sub-sector is counted in main only when screen.json "other" holds one. Names on a list always count.
# Fundamentals: today's Helper, Prefilter and Panel answers in /tmp/tv, else "f" when it is under 7 days old. The market cap always uses today's close.
# force (after two failed rounds): "f" up to 35 days old; a sub-sector that still has an unknown name gets no count.
# Labels: tags.json "sub", then screen.json "pass", /tmp/tv/sub_extra.json (written by the routine for NEED_SUB), tools/it_names.json "sub", then "x" of the day before.
import datetime, glob, json, os, re, sys
T = os.environ.get("TVX_OUT", "/tmp/tv"); day = sys.argv[1]; force = "force" in sys.argv[2:]
TECH = "網安 軟件 數據分析 半導體 半導體設備 電腦硬件 網絡設備 電子元件".split() + ["IT 服務"]
def load(p): return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
def fail(m): print("POOL FAILED:", m); sys.exit(1)
sc = load("screen.json"); names = load("tools/it_names.json"); P0 = sc.get("pool") or {}; old, F = P0.get("x") or {}, dict(P0.get("f") or {})
if sc.get("date") != day: fail(f"screen.json is {sc.get('date')}, not {day}")
logs = [os.environ["TVX_LOG"]] if os.environ.get("TVX_LOG") else glob.glob(os.path.expanduser("~/.claude/projects/*/*.jsonl"))
if not logs: fail("no session log")
# screener answers of this session: "all" = no volatility filter (step 8C), "new" = 10-day turnover (steps 3 and 8B), "old" = 30-day turnover (steps 3 and 8B)
calls, got, cut = {}, {}, set()
def kind(inp):
    f = inp.get("filters") or {}
    if isinstance(f, str): f = json.loads(f)
    for d in ("30", "10"):
        v = f.get(f"AvgValue.Traded_{d}d")
        if isinstance(v, list) and len(v) == 2 and v[0] in (1e8, 5e8): return ("new" if d == "10" else "old" if f.get("ADRP") or f.get("ATRP") else "all", v[0], v[1])
for line in open(max(logs, key=os.path.getmtime), encoding="utf-8", errors="replace"):
    try: c = (json.loads(line).get("message") or {}).get("content")
    except Exception: continue
    for b in c if isinstance(c, list) else []:
        if not isinstance(b, dict): continue
        if b.get("type") == "tool_use" and "run-screener" in b.get("name", ""): calls[b.get("id")] = kind(b.get("input") or {})
        elif b.get("type") == "tool_result" and calls.get(b.get("tool_use_id")):
            t = b.get("content"); t = "".join(x.get("text", "") for x in t if isinstance(x, dict)) if isinstance(t, list) else str(t)
            m = re.search(r"saved to:? ([^\n]+?\.(?:txt|json))", t) if t.startswith(("Error: result", "<persisted-output>")) else None
            try: r = json.loads(open(m.group(1), encoding="utf-8").read() if m else t)["data"]
            except Exception: continue
            k = calls[b["tool_use_id"]]
            if r["rows"] and len(r["rows"]) == r["totalCount"]: got[k] = r["rows"]
            elif r["rows"]: cut.add(k)
TOP, MID, ALL = ("all", 5e8, None), ("all", 1e8, 5e8), ("all", 1e8, None)
if ALL not in got and not (TOP in got and MID in got):
    ask = [k for k in (TOP, MID) if k not in got] if ALL in cut or TOP in got or MID in got else [ALL]
    if force: fail("no complete screener answer")
    for k in ask: print("RUN SCREENER", json.dumps({"market": "america", "symbol_types": ["stock"], "filters": {"AvgValue.Traded_30d": [int(k[1]), k[2] and int(k[2])], "is_primary": True, "close": [10, None]}, "columns": ["close", "AvgValue.Traded_30d"], "limit": 1000}))
    sys.exit(0)
U = {}  # symbol: (turnover, close)
for k, rows in got.items():
    for r in rows:
        v = r.get("AvgValue.Traded_30d")
        if k[0] == "new":
            if v is not None or "AvgValue.Traded_30d" not in r: continue
        if r.get("close") is None: continue
        U[r["symbol"]] = (v if v is not None else max(k[1], U.get(r["symbol"], (0,))[0]), r["close"])
hassemi = os.path.exists(f"{T}/semi.json"); semi = load(f"{T}/semi.json"); other = sc.get("other") or {}
onsemi = set((semi.get("pass") or []) + (semi.get("rest") or [])); onmain = set(sc["liquid"]) | set(other)
new = load(f"{T}/sub_extra.json"); it = {**load(f"{T}/it_extra.json"), **{s: False for s in names["other"]}, **{s: True for s in names["it"]}}
src = [load("tags.json").get("sub") or {}, {s: p.get("sub") for s, p in (sc.get("pass") or {}).items()}, other, new, names.get("sub") or {}, old]
lab = lambda s: next((d[s] for d in src if d.get(s)), None)
def tech(s): return it[s] if s in it else lab(s) in TECH if lab(s) else None
big = lambda s: s in U and U[s][0] >= 5e8
every = set(U) | onmain | onsemi
need = [s for s in sorted(every) if tech(s) is None or (tech(s) and lab(s) not in TECH) or (other and big(s) and not lab(s))]
if need: print("NEED_SUB", json.dumps(need)); sys.exit(0)
W = [s for s in sorted(every) if tech(s) or (lab(s) in other.values() and (big(s) or s in onmain))]
# fundamentals
pre, pan = load(f"{T}/pre.json"), load(f"{T}/pan.json"); todo = {"pre": [], "pan": [], "orig": []}
def judge(rev, eps, fcf, young): return int(eps is not None and eps >= 0.000001 and (young if rev is None else rev > 10) and fcf is not None and fcf > 0)
def today(s):  # [ok, market cap] from this session's answers, None = not known yet
    h = ((load(f"{T}/pine/{re.sub(r'[^A-Za-z0-9.]', '_', s)}.json").get("last_values") or {}).get("plots")) or {}
    if "plot_17" in h:
        y = h.get("plot_8") is None
        return judge(h.get("plot_6"), h.get("plot_7"), h.get("plot_18") if y and h.get("plot_17") is None else h.get("plot_17"), y), h.get("plot_5")
    q, x = pre.get(s), pan.get(s) or {}
    if q is None: todo["pre"].append(s); return None
    if q.get("drop"): return 0, None
    if x.get("bars") is None: todo["pan"].append(s); return None
    y = x["bars"] < 252
    if y and q.get("fcf") is None: todo["orig"].append(s); return None
    return judge(q.get("rev"), q.get("eps"), q.get("fcf"), y), x.get("mcap")
age = lambda s: (datetime.date.fromisoformat(day) - datetime.date.fromisoformat(F[s][2])).days
unknown = []
for s in W:
    if s not in U: continue  # on a list, but its turnover slipped under the limit during the day: counted below
    n = {k: len(v) for k, v in todo.items()}; r = today(s)
    if r: F[s] = [r[0], round(r[1] / U[s][1], 5) if r[0] and r[1] else None, day]
    elif s in onmain or s in onsemi or (s in F and 0 <= age(s) <= (35 if force else 6)):
        for k in todo: del todo[k][n[k]:]
    else: unknown.append(s)
if unknown and not force:
    for k, w in (("pre", "RUN PREFILTER"), ("pan", "RUN PANEL")):
        for i in range(0, len(todo[k]), 12):
            b = todo[k][i:i + 12]; print(w, json.dumps({f"in_{j}": x for j, x in enumerate(b + [b[-1]] * (12 - len(b)))}))
    if todo["orig"]: print("RUN ORIGINAL", json.dumps(todo["orig"]))
    sys.exit(0)
main, small, no = {}, {}, {"main": {lab(s) for s in unknown if big(s)}, "semi": {lab(s) for s in unknown}}
for s in W:
    cap = (F[s][1] or 0) * U[s][1] if s in F and s in U and F[s][0] and s not in unknown else 0
    if s in onmain or (s not in onsemi and big(s) and cap >= 5): main[lab(s)] = main.get(lab(s), 0) + 1
    elif s in onsemi or (tech(s) and cap >= 1 and U[s][1] >= 10): small[lab(s)] = small.get(lab(s), 0) + 1
clean = lambda o, k: {u: n for u, n in sorted(o.items(), key=lambda x: (-x[1], x[0])) if u not in no[k]}
fixed = names.get("sub") or {}
sc["pool"] = {"date": day, "main": clean(main, "main"), "semi": clean(small, "semi") if hassemi else {}, "x": {s: u for s, u in {**old, **new}.items() if u and s not in fixed}, "f": {s: v for s, v in sorted(F.items()) if 0 <= age(s) <= 35}}
json.dump(sc, open("screen.json", "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
print("POOL OK", day, "names", len(W), "unknown", unknown, "main", json.dumps(sc["pool"]["main"], ensure_ascii=False), "semi", json.dumps(sc["pool"]["semi"], ensure_ascii=False))