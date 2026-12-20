# 2026-12-20 one-off (user asked for NQ 廣度 to show now): fill gauge.ndfi, breadth.ndfi/ndfiWeekAgo and breadthHist[].ndfi
# from INDEX:NDFI daily closes (TradingView get_ohlcv, 80 bars, fetched 2026-12-20). The data task skipped its Sunday rerun
# because nothing else changed, so these keys would only appear from the next trading day.
import json, sys, datetime
p = sys.argv[1]
T = [1796653800, 1796740200, 1796826600, 1796913000, 1796999400, 1797258600, 1797345000, 1797431400, 1797517800, 1797604200]
C = [47.52, 47.52, 48.51, 30.69, 32.67, 28.71, 21.78, 25.74, 37.62, 47.52]
day = lambda t: datetime.datetime.fromtimestamp(t + 7200, datetime.timezone.utc).strftime("%Y-%m-%d")
nd = {day(t): c for t, c in zip(T, C)}
raw = open(p, encoding="utf-8").read()
d = json.loads(raw)
td = d["tradingDate"]
assert day(T[-1]) == td, (day(T[-1]), td)
v, wk = nd[td], C[-6]
d.setdefault("gauge", {})["ndfi"] = {"v": v, "wk": wk}
d["breadth"]["ndfi"] = v
d["breadth"]["ndfiWeekAgo"] = wk
n = 0
for h in d.get("breadthHist", []):
    if h.get("date") in nd:
        h["ndfi"] = nd[h["date"]]; n += 1
open(p, "w", encoding="utf-8", newline="").write(json.dumps(d, ensure_ascii=False, separators=(",", ":")))
json.load(open(p, encoding="utf-8"))
print("ok", td, v, wk, "hist", n, "dates", sorted(nd))
