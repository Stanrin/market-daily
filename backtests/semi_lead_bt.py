"""半導體／記憶體帶頭回測，2026-12-12。

用戶例子：2026 年 3/4 月 QQQ 低位（伊朗戰事），SMH／記憶體股率先突破，帶 QQQ 一路升到 6 月高位。
問題：呢個情況過去出現過幾多次？每次 QQQ 之後有冇跟？
籃子 = TradingView 行業 Semiconductors + Computer Peripherals（STX、WDC、SNDK 等記憶體／儲存）
       + 半導體設備（AMAT、LRCX、KLAC、ENTG、TER，TradingView 歸咗入其他行業）。
訊號 = 弱市日（QQQ 低過 SMA50）；籃子入面 >= 50% 成員最近 5 日內做過強勢股（RS 創 50 日新高兼高過 EMA21）；
       另一個版本再要求籃子突破成功率（10–29 日前嘅 50 日高突破，10 日後企穩）>= 55%。
新訊號 = 之前 20 日冇出過。
結果：之後 QQQ 20／40／60 日回報、60 日內最高升幅、籃子跑贏 QQQ。全部列出，唔揀。

用法：py -I semi_lead_bt.py <tool-results 資料夾> <QQQ ohlcv 檔>
"""
import json, os, sys, statistics as st, datetime as dt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from churn_bt import load  # noqa: E402
from group_bt import ema  # noqa: E402

EXTRA = {"NASDAQ:AMAT", "NASDAQ:LRCX", "NASDAQ:KLAC", "NASDAQ:ENTG", "NASDAQ:TER"}


def main(folder, fq):
    here = os.path.dirname(os.path.abspath(__file__))
    uni = json.load(open(os.path.join(here, "churn_universe.json"), encoding="utf-8"))
    ind = json.load(open(os.path.join(here, "group_industry.json"), encoding="utf-8"))
    q, qd, mem, close, seen = load(folder, fq, uni)
    days = [d for d in qd if d >= dt.date(2018, 1, 2)]
    n = len(days); qc = [q[d] for d in days]
    sma50 = [st.mean(qc[i - 49:i + 1]) if i >= 49 else None for i in range(n)]
    weak = [sma50[i] is not None and qc[i] < sma50[i] for i in range(n)]
    px, s5, e21s = {}, {}, {}
    for s, cmap in close.items():
        if not (ind.get(s) in ("Semiconductors", "Computer Peripherals") or s in EXTRA):
            continue
        c = [cmap.get(d) for d in days]
        if sum(x is not None for x in c) < 300:
            continue
        e = ema(c, 21); rs = [c[i] / qc[i] if c[i] else None for i in range(n)]
        f = [False] * n
        for i in range(50, n):
            w = rs[i - 49:i + 1]
            if None not in w and c[i] is not None:
                f[i] = rs[i] >= max(w) and c[i] > e[i]
        px[s] = c; s5[s] = [i >= 5 and any(f[i - j] for j in range(5)) for i in range(n)]
    print(f"籃子 {len(px)} 隻：" + " ".join(sorted(s.split(':')[1] for s in px)))
    # breakouts
    bo = {}
    for s, c in px.items():
        last = -999
        for i in range(50, n):
            w = c[i - 50:i]
            if c[i] is None or None in w:
                continue
            if c[i] > max(w):
                if i - last > 20 and i + 10 < n and c[i + 10] is not None:
                    bo.setdefault(i, []).append(c[i + 10] >= max(w))
                last = i
    rate = [None] * n
    for d in range(n):
        xs = [o for i in range(max(0, d - 29), d - 9) for o in bo.get(i, [])]
        if len(xs) >= 3:
            rate[d] = sum(xs) / len(xs) * 100
    share = [None] * n
    for i in range(60, n):
        live = [s for s in px if px[s][i] is not None]
        if len(live) >= 10:
            share[i] = sum(s5[s][i] for s in live) / len(live) * 100
    f = lambda i, h: qc[i + h] / qc[i] - 1 if i + h < n else None
    for lab, cond in (("A：籃子 >= 50% 走強", lambda i: share[i] >= 50),
                      ("B：再加籃子突破成功率 >= 55%", lambda i: share[i] >= 50 and rate[i] is not None and rate[i] >= 55)):
        ev, last = [], -999
        for i in range(60, n):
            if weak[i] and share[i] is not None and cond(i):
                if i - last > 20:
                    ev.append(i)
                last = i
        print(f"\n## {lab}（弱市日，新訊號）共 {len(ev)} 次\n| 日期 | QQQ 距 SMA50 | 籃子走強 | 突破成功率 | QQQ 20 日 | QQQ 40 日 | QQQ 60 日 | 60 日內最高 | 籃子 40 日跑贏 QQQ |\n|---|---|---|---|---|---|---|---|---|")
        res = []
        for i in ev:
            r = [f(i, h) for h in (20, 40, 60)]
            mx = max(qc[i + 1:min(n, i + 61)]) / qc[i] - 1 if i + 1 < n else None
            bx = [px[s][i + 40] / px[s][i] - 1 for s in px if i + 40 < n and px[s][i] and px[s][i + 40]]
            ex = st.mean(bx) - r[1] if bx and r[1] is not None else None
            fm = lambda x: "-" if x is None else f"{x*100:+.1f}%"
            print(f"| {days[i]} | {(qc[i]/sma50[i]-1)*100:+.1f}% | {share[i]:.0f}% | {'-' if rate[i] is None else f'{rate[i]:.0f}%'} | {fm(r[0])} | {fm(r[1])} | {fm(r[2])} | {fm(mx)} | {fm(ex)} |")
            if r[1] is not None:
                res.append((r[1], ex))
        if res:
            print(f"有結果 {len(res)} 次：QQQ 40 日升 {sum(x[0] > 0 for x in res)} 次，平均 {st.mean(x[0] for x in res)*100:+.1f}%；"
                  f"籃子跑贏 {sum(x[1] > 0 for x in res if x[1] is not None)} 次")
    base = [f(i, 40) for i in range(60, n - 40) if weak[i]]
    print(f"\n基準：所有弱市日 QQQ 40 日後高過當日 {sum(x > 0 for x in base)/len(base)*100:.0f}%，平均 {st.mean(base)*100:+.1f}%（{len(base)} 日）")
    print("\n2026-02 至 2026-06 每週讀數（籃子走強比例 / 突破成功率 / QQQ 距 SMA50）：")
    for i in range(n):
        if dt.date(2026, 2, 1) <= days[i] <= dt.date(2026, 6, 30) and days[i].weekday() == 4:
            if share[i] is None:
                continue
            print(f"  {days[i]}  走強 {share[i]:.0f}%  成功率 {'-' if rate[i] is None else f'{rate[i]:.0f}%'}  QQQ {qc[i]:.2f}（距 SMA50 {(qc[i]/sma50[i]-1)*100:+.1f}%）")


def daily(folder, fq):
    """2026-03-16 至 2026-04-17 每日：QQQ、籃子走強比例、當日新突破隻數、籃子由 3/20 起累計 vs QQQ。"""
    here = os.path.dirname(os.path.abspath(__file__))
    uni = json.load(open(os.path.join(here, "churn_universe.json"), encoding="utf-8"))
    ind = json.load(open(os.path.join(here, "group_industry.json"), encoding="utf-8"))
    q, qd, mem, close, seen = load(folder, fq, uni)
    days = [d for d in qd if d >= dt.date(2025, 6, 1)]
    n = len(days); qc = [q[d] for d in days]
    sma50 = [st.mean(qc[i - 49:i + 1]) if i >= 49 else None for i in range(n)]
    px = {}
    for s, cmap in close.items():
        if ind.get(s) in ("Semiconductors", "Computer Peripherals") or s in EXTRA:
            c = [cmap.get(d) for d in days]
            if None not in c[-250:]:
                px[s] = c
    for s, c in px.items():
        pass
    i0 = min(i for i in range(n) if days[i] >= dt.date(2026, 3, 1))
    lo = min(range(i0, i0 + 40), key=lambda i: qc[i])
    print(f"QQQ 低位 {days[lo]} {qc[lo]:.2f}")
    for i in range(n):
        if not (dt.date(2026, 3, 16) <= days[i] <= dt.date(2026, 4, 24)):
            continue
        ab50 = sum(px[s][i] > st.mean(px[s][i - 49:i + 1]) for s in px)
        hi50 = sum(px[s][i] > max(px[s][i - 50:i]) for s in px)
        rsh = sum(px[s][i] / qc[i] >= max(px[s][j] / qc[j] for j in range(i - 49, i + 1)) for s in px)
        bk = st.mean(px[s][i] / px[s][lo] - 1 for s in px)
        tags = " ".join(s.split(':')[1] for s in px if px[s][i] > max(px[s][i - 50:i]))
        print(f"{days[i]} QQQ {qc[i]:.2f}（距 SMA50 {(qc[i]/sma50[i]-1)*100:+.1f}%）| 籃子高過 SMA50 {ab50}/{len(px)} | RS 50 日新高 {rsh} | 收市 50 日新高 {hi50} {tags} | 籃子由低位 {bk*100:+.1f}% vs QQQ {(qc[i]/qc[lo]-1)*100:+.1f}%")


if __name__ == "__main__" and len(sys.argv) > 3 and sys.argv[3] == "daily":
    daily(*sys.argv[1:3]); sys.exit()
if __name__ == "__main__":
    main(*sys.argv[1:])
