# S5FI（S&P 500 企 50 日線上 %）警示水平回測
# 2026-12-12 用戶要求：全市場廣度跌到幾多 % 以下市場開始走壞，轉紅色做警示
# 用法：py s5fi_warn_bt.py <S5FI json> <QQQ json>（TradingView get-ohlcv columns 格式）
# 「走壞」= 之後 20 個交易日入面 QQQ 收市最多跌超過 5%（由當日收市計）
import json, sys, datetime as dt

def load(p):
    d = json.load(open(p, encoding="utf-8"))
    b = d["bars"]
    return {dt.datetime.fromtimestamp(t, dt.timezone.utc).date(): c for t, c in zip(b["t"], b["c"])}

s5, qq = load(sys.argv[1]), load(sys.argv[2])
days = sorted(set(s5) & set(qq))
qc = [qq[d] for d in days]
rows = []
for i, d in enumerate(days):
    if i + 20 >= len(days) or d.year < 2018:
        continue
    fut = qc[i + 1:i + 21]
    dd = min(fut) / qc[i] - 1
    r20 = qc[i + 20] / qc[i] - 1
    rows.append((d, s5[d], dd < -0.05, r20))

buckets = [(0, 20), (20, 30), (30, 40), (40, 50), (50, 60), (60, 70), (70, 101)]
def table(sel, title):
    print(title)
    base = sum(r[2] for r in sel) / len(sel)
    print(f"  全部 {len(sel)} 日：之後 20 日 QQQ 跌超過 5% 機會 {base*100:.0f}%")
    for lo, hi in buckets:
        s = [r for r in sel if lo <= r[1] < hi]
        if not s:
            continue
        p = sum(r[2] for r in s) / len(s)
        m = sorted(r[3] for r in s)[len(s) // 2]
        print(f"  {lo:>3}-{hi if hi < 101 else 100:<3}% {len(s):>4} 日  走壞機會 {p*100:4.0f}%  20 日回報中位數 {m*100:+.1f}%")

table([r for r in rows if r[0].year <= 2021], "揀規則：2018–2021")
table([r for r in rows if r[0].year >= 2022], "驗證：2022 至今")

# 單一門檻：低過 X 對比 高過 X
for X in (30, 40, 50):
    print(f"\n門檻 {X}%（低過 vs 高過），按年：")
    for y in sorted({r[0].year for r in rows}):
        s = [r for r in rows if r[0].year == y]
        lo = [r for r in s if r[1] < X]; hi = [r for r in s if r[1] >= X]
        f = lambda a: f"{sum(r[2] for r in a)/len(a)*100:3.0f}%（{len(a)} 日）" if a else "  -"
        print(f"  {y}: 低過 {f(lo)}  高過 {f(hi)}")
