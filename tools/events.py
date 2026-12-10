import json, sys
# usage: python3 events.py <saved get_economic_calendar response> <out.json> <tradingDate>
src, out, td = sys.argv[1], sys.argv[2], sys.argv[3]
KEEP = [("Interest Rate", "FOMC 議息"), ("FOMC Minutes", "FOMC 會議紀錄"), ("Non Farm Payrolls", "非農就業人數"),
        ("Unemployment Rate", "失業率"), ("Inflation Rate YoY", "CPI 按年"), ("Core Inflation Rate YoY", "核心 CPI 按年"),
        ("PPI MoM", "PPI 按月"), ("Core PCE Price Index MoM", "核心 PCE 按月"), ("Core PCE Price Index YoY", "核心 PCE 按年"),
        ("GDP Growth Rate QoQ", "GDP 按季年率"), ("Retail Sales MoM", "零售銷售 按月")]
j = json.load(open(src, encoding="utf-8-sig"))
rows = j.get("result", j) if isinstance(j, dict) else j
items = []
for e in rows:
    if e.get("country") != "US": continue
    t = (e.get("title") or "").strip()
    zh = None
    for k, z in KEEP:
        if t == k or (k == "GDP Growth Rate QoQ" and t.startswith(k)):
            zh = z; break
    if zh == "FOMC 議息" and "FOMC" not in (e.get("indicator") or ""): zh = None
    if not zh: continue
    items.append({"date": e.get("date"), "title": t, "zh": zh, "period": e.get("period"), "forecast": e.get("forecast"),
                  "previous": e.get("previous"), "actual": e.get("actual"), "unit": e.get("unit"), "scale": e.get("scale")})
items.sort(key=lambda x: x["date"] or "")
json.dump({"from": td, "items": items}, open(out, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("events", len(items), [(x["date"][:10], x["zh"]) for x in items])
