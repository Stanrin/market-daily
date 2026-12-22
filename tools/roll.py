import json, os, subprocess, sys
# usage (in the repo): python3 /tmp/roll.py <tradingDate> <every symbol in today's Liquid list>
# 2026-12-10 (the user): 領導股廣度 uses every stock that was in the Liquid list on any of the last 20 trading days (today included).
# Writes /tmp/liqseen.json {symbol: last date in Liquid} and prints the symbols not in today's Liquid list.
td, today = sys.argv[1], [s for s in sys.argv[2:] if not s.startswith("###")]
log = subprocess.run(["git", "log", "origin/main", "--format=%H %s"], capture_output=True, text=True).stdout.splitlines()
commits = {}
for line in log:  # newest first: keep the newest "data: <date>" commit of each earlier date
    h, _, s = line.partition(" ")
    if s.startswith("data: ") and s[6:] < td and s[6:] not in commits: commits[s[6:]] = h
old = json.load(open("/tmp/old_data.json", encoding="utf-8")) if os.path.exists("/tmp/old_data.json") else {}
# 2026-12-22 fix: the cloud copy of the repo holds only the newest commits, so the 20-day window had shrunk to about 2 days;
# the trading dates now also come from the OLD data.json breadthHist (60 days).
dates = sorted(set(commits) | {h["date"] for h in old.get("breadthHist", []) if h["date"] < td} | {td}, reverse=True)[:20]
cut = dates[-1]
seen = dict(old.get("liqSeen") or {})
if not seen:  # first run: rebuild it from each earlier day's data.json
    for dt in dates:
        if dt == td or dt not in commits: continue
        try: dd = json.loads(subprocess.run(["git", "show", commits[dt] + ":data.json"], capture_output=True, text=True).stdout)
        except Exception: continue
        for x in dd.get("liquid", []): seen[x] = max(seen.get(x, ""), dt)
for x in today: seen[x] = td
seen = {k: v for k, v in seen.items() if v >= cut}
json.dump(seen, open("/tmp/liqseen.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
extra = sorted(k for k in seen if k not in set(today))
print("ROLL", len(seen), "names since", cut, "| not in today's Liquid:", len(extra))
print(" ".join(extra))
