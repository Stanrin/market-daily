# How many names every sub-sector had to choose from (2026-12-27, the user: 3 names out of 17 is not the same as 6 out of 7). Used by prompts/1-screening.md step 8C.
#   python3 tools/pool.py YYYY-MM-DD   -> writes "pool" into screen.json and prints POOL OK, or prints NEED_SUB [...] or POOL FAILED (nothing written)
# No TradingView call: it reads the screener answers that steps 3 and 8B already left in this session's log.
# pool = {"date", "main": {sub: n}, "semi": {sub: n}, "x": {symbol: sub}}; the page shows a count only when the date is the list's own day.
#   main = 30-day turnover >= 500M, ADR and ATR >= 2% (a stock too new for 30 days: 10-day turnover); semi = the same with 100M-500M and price >= 10.
#   Technology names only; another sub-sector is counted in main only when screen.json "other" holds one. Names on a list always count in that list's pool.
# Labels: tags.json "sub", then screen.json "pass", /tmp/tv/sub_extra.json (written by the routine for NEED_SUB), tools/it_names.json "sub", then "x" of the day before.
import glob, json, os, re, sys
T = os.environ.get("TVX_OUT", "/tmp/tv"); day = sys.argv[1]
TECH = "網安 軟件 數據分析 半導體 半導體設備 電腦硬件 網絡設備 電子元件".split() + ["IT 服務"]
def load(p, d=None): return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else ({} if d is None else d)
def fail(m): print("POOL FAILED:", m); sys.exit(1)
logs = [os.environ["TVX_LOG"]] if os.environ.get("TVX_LOG") else glob.glob(os.path.expanduser("~/.claude/projects/*/*.jsonl"))
if not logs: fail("no session log")
calls, got = {}, {}
def kind(inp):
    f = inp.get("filters") or {}
    if isinstance(f, str): f = json.loads(f)
    for days in ("30", "10"):
        v = f.get(f"AvgValue.Traded_{days}d")
        if isinstance(v, list) and v and f.get("ADRP") and f.get("ATRP"): return {5e8: "main", 1e8: "semi"}.get(v[0], "?") + days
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
            if len(r["rows"]) == r["totalCount"]: got[calls[b["tool_use_id"]]] = r["rows"]
for k in ("main30", "semi30"):
    if not got.get(k): fail("no complete screener answer for " + k)
sc = load("screen.json"); semi = load(f"{T}/semi.json"); names = load("tools/it_names.json"); old = (sc.get("pool") or {}).get("x") or {}
if sc.get("date") != day: fail(f"screen.json is {sc.get('date')}, not {day}")
other = sc.get("other") or {}; onsemi = set((semi.get("pass") or []) + (semi.get("rest") or [])); onmain = set(sc["liquid"]) | set(other)
rows = lambda k: {r["symbol"] for r in got[k + "30"]} | {r["symbol"] for r in got.get(k + "10", []) if r.get("AvgValue.Traded_30d", 0) is None}
M = (rows("main") | onmain) - onsemi; S = (rows("semi") | onsemi) - M
new = load(f"{T}/sub_extra.json"); it = {**load(f"{T}/it_extra.json"), **{s: False for s in names["other"]}, **{s: True for s in names["it"]}}
src = [load("tags.json").get("sub") or {}, {s: p.get("sub") for s, p in (sc.get("pass") or {}).items()}, other, new, names.get("sub") or {}, old]
lab = lambda s: next((d[s] for d in src if d.get(s)), None)
def tech(s): return it[s] if s in it else lab(s) in TECH if lab(s) else None
need = [s for s in sorted(M | S) if tech(s) is None or (tech(s) and lab(s) not in TECH) or (other and s in M and not lab(s))]
if need: print("NEED_SUB", json.dumps(need)); sys.exit(0)
def count(U, extra=()):
    o = {}
    for s in U:
        if tech(s) or lab(s) in extra: o[lab(s)] = o.get(lab(s), 0) + 1
    return dict(sorted(o.items(), key=lambda x: (-x[1], x[0])))
fixed = names.get("sub") or {}
sc["pool"] = {"date": day, "main": count(M, set(other.values())), "semi": count(S), "x": {s: u for s, u in {**old, **new}.items() if u and s not in fixed}}
json.dump(sc, open("screen.json", "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
print("POOL OK", day, "rows", {k: len(v) for k, v in got.items()}, "main", json.dumps(sc["pool"]["main"], ensure_ascii=False), "semi", json.dumps(sc["pool"]["semi"], ensure_ascii=False))
