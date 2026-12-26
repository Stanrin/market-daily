# GAAP EPS condition of every list (2026-12-26, the user): diluted GAAP EPS of the last 12 months > 0; without a 12-month number the last quarter must be > 0.
#   python3 tools/gaap.py IN.json OUT.json [final]   (screening routine, steps 4 and 8B; run /tmp/tvx.py first)
# IN = JSON list of EXCHANGE:TICKER. Prints "RUN GAAP {inputs}" for every batch of 20 still without numbers, or writes the names that pass to OUT and prints DONE.
# final = a batch failed twice: its names count as having no numbers. ABORT = too many names without numbers, OUT is not written.
import json, os, sys
T = os.environ.get("TVX_OUT", "/tmp/tv")
load = lambda p: json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
want = list(dict.fromkeys(json.load(open(sys.argv[1], encoding="utf-8")))); none = load(f"{T}/gaap_none.json"); got = {**none, **load(f"{T}/gaap.json")}
miss = [s for s in want if s not in got]
if miss and "final" not in sys.argv[3:]:
    for i in range(0, len(miss), 20):
        b = miss[i:i + 20]; b += [b[-1]] * (20 - len(b)); print("RUN GAAP", json.dumps({f"in_{j}": s for j, s in enumerate(b)}))
    sys.exit(0)
for s in miss: none[s] = got[s] = {"ttm": None, "fq": None}
if miss: json.dump(none, open(f"{T}/gaap_none.json", "w", encoding="utf-8"))
val = {s: got[s]["ttm"] if got[s]["ttm"] is not None else got[s]["fq"] for s in want}
nod = [s for s in want if val[s] is None]; ok = [s for s in want if val[s] is not None and val[s] > 0]
print("LOSS", json.dumps([s for s in want if val[s] is not None and val[s] <= 0])); print("NODATA", json.dumps(nod))
if len(nod) > max(2, 0.1 * len(want)): print("ABORT: too many without numbers"); sys.exit(1)
json.dump(ok, open(sys.argv[2], "w", encoding="utf-8")); print("DONE", len(want), "symbols,", len(ok), "pass")
