import json, sys, datetime as dt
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

# 2026-12-14 用戶要求：四巫日等市場結構事件都要顯示（由日曆計，唔使 TradingView）。
# 每月期權結算 = 每月第三個星期五（遇休市提早到前一個交易日）；3、6、9、12 月嗰次係四巫日，
# 同日收市後 S&P 500 季度調整生效。另外列出休市同早收市（1pm）。時間用紐約收市 4pm（早收市 1pm）。
HOLI = {"2026-12-25": "聖誕", "2027-01-01": "元旦", "2027-01-18": "馬丁路德金紀念日", "2027-02-15": "總統日",
        "2027-03-26": "耶穌受難日", "2027-05-31": "陣亡將士紀念日", "2027-06-18": "六月節", "2027-07-05": "獨立日（補假）",
        "2027-09-06": "勞動節", "2027-11-25": "感恩節", "2027-12-24": "聖誕（補假）", "2028-01-17": "馬丁路德金紀念日",
        "2028-02-21": "總統日", "2028-04-14": "耶穌受難日", "2028-05-29": "陣亡將士紀念日", "2028-06-19": "六月節",
        "2028-07-04": "獨立日", "2028-09-04": "勞動節", "2028-11-23": "感恩節", "2028-12-25": "聖誕"}
HALF = {"2026-12-24": "平安夜", "2027-11-26": "感恩節翌日", "2028-07-03": "獨立日前夕", "2028-11-24": "感恩節翌日"}
def nth_sun(y, m, n):
    d = dt.date(y, m, 1); d += dt.timedelta(days=(6 - d.weekday()) % 7); return d + dt.timedelta(days=7 * (n - 1))
def at(d, h):  # 紐約時間 h 點 → UTC（夏令：3 月第 2 個星期日至 11 月第 1 個星期日）
    off = 4 if nth_sun(d.year, 3, 2) <= d < nth_sun(d.year, 11, 1) else 5
    return (dt.datetime(d.year, d.month, d.day, h) + dt.timedelta(hours=off)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
def mk(d, zh, h=16):
    return {"date": at(d, h), "title": zh, "zh": zh, "kind": "market", "period": None, "forecast": None,
            "previous": None, "actual": None, "unit": None, "scale": None}
start = dt.date.fromisoformat(td) + dt.timedelta(days=1)
end = start + dt.timedelta(days=30)
y, m = start.year, start.month
while dt.date(y, m, 1) <= end:
    d = dt.date(y, m, 15)
    while d.weekday() != 4: d += dt.timedelta(days=1)
    while d.isoformat() in HOLI or d.weekday() > 4: d -= dt.timedelta(days=1)
    if start <= d <= end:
        items.append(mk(d, "四巫日（期權、期指同日結算；S&P 500 季度調整收市後生效）" if m in (3, 6, 9, 12) else "每月期權結算日",
                        13 if d.isoformat() in HALF else 16))
    y, m = (y + 1, 1) if m == 12 else (y, m + 1)
for s, n in HOLI.items():
    d = dt.date.fromisoformat(s)
    if start <= d <= end: items.append(mk(d, "美股休市（" + n + "）", 9))
for s, n in HALF.items():
    d = dt.date.fromisoformat(s)
    if start <= d <= end: items.append(mk(d, "美股早收市 1pm（" + n + "）", 13))

items.sort(key=lambda x: x["date"] or "")
json.dump({"from": td, "items": items}, open(out, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("events", len(items), [(x["date"][:10], x["zh"]) for x in items])
