"""確認訊號回測，2026-12-12：QQQ 收返上 SMA50 嗰陣，同時有冇大批領導股突破？

事件（收返 SMA50）= QQQ 今日收市高過 SMA50，昨日唔係；而之前 20 日入面最少 10 日低過 SMA50（真係經歷過弱勢）。
  同一輪只計第一次：之前 15 日冇事件。
領導股突破闊度 = 科技股（tech_bt.TECH 139 隻，加 AMAT／LRCX／KLAC／ENTG／TER）之中，
  最近 3 日（今日、前 1、前 2 日）有收市高過之前 50 日最高收市嘅比例。另外計半導體籃子（同 semi_lead_bt）嘅同一比例。
結果：
  假突破 = 之後 20 日內 QQQ 連續 3 日收市低過 SMA50。
  再破底 = 之後 60 日內 QQQ 收市低過事件前 40 日最低收市。
  QQQ 20／40／60 日回報。
揀門檻：2018–2021；驗證：2022 至今；每次事件全部列出。倖存者偏差：股票池係今日名單回看。

用法：py -I reclaim_bt.py <tool-results 資料夾> <QQQ ohlcv 檔>
"""
import json, os, sys, statistics as st, datetime as dt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from churn_bt import load  # noqa: E402
from tech_bt import TECH  # noqa: E402
from semi_lead_bt import EXTRA  # noqa: E402

SPLIT = dt.date(2022, 1, 1)


def main(folder, fq):
    here = os.path.dirname(os.path.abspath(__file__))
    uni = json.load(open(os.path.join(here, "churn_universe.json"), encoding="utf-8"))
    ind = json.load(open(os.path.join(here, "group_industry.json"), encoding="utf-8"))
    q, qd, mem, close, seen = load(folder, fq, uni)
    days = [d for d in qd if d >= dt.date(2017, 10, 1)]
    n = len(days); qc = [q[d] for d in days]
    sma = [st.mean(qc[i - 49:i + 1]) if i >= 49 else None for i in range(n)]
    below = [sma[i] is not None and qc[i] < sma[i] for i in range(n)]
    tech, semi = {}, {}
    for s, cmap in close.items():
        g = ind.get(s)
        if g in TECH or s in EXTRA:
            c = [cmap.get(d) for d in days]
            if sum(x is not None for x in c) >= 300:
                tech[s] = c
                if g in ("Semiconductors", "Computer Peripherals") or s in EXTRA:
                    semi[s] = c

    def hi(c, i):
        w = c[i - 50:i]
        return c[i] is not None and None not in w and c[i] > max(w)

    def breadth(P, i):
        live = [s for s in P if P[s][i] is not None and P[s][i - 52] is not None]
        if len(live) < 10:
            return None
        return sum(any(hi(P[s], j) for j in (i, i - 1, i - 2)) for s in live) / len(live) * 100

    ev, last = [], -99
    for i in range(80, n):
        if days[i] < dt.date(2018, 1, 2):
            continue
        if qc[i] > sma[i] and below[i - 1] and sum(below[i - 20:i]) >= 10 and i - last > 15:
            ev.append(i); last = i
    f = lambda i, h: qc[i + h] / qc[i] - 1 if i + h < n else None
    rows = []
    for i in ev:
        fake = None
        if i + 20 < n:
            fake = any(below[j] and below[j + 1] and below[j + 2] for j in range(i + 1, i + 19))
        low40 = min(qc[i - 40:i])
        relow = None if i + 60 >= n else any(qc[j] < low40 for j in range(i + 1, i + 61))
        rows.append(dict(i=i, d=days[i], tb=breadth(tech, i), sb=breadth(semi, i), fake=fake, relow=relow,
                         r20=f(i, 20), r40=f(i, 40), r60=f(i, 60)))
    skipped = [r['d'] for r in rows if r['tb'] is None or r['sb'] is None]
    if skipped:
        print("冇足夠股價數據、唔計：" + "、".join(map(str, skipped)))
    rows = [r for r in rows if r['tb'] is not None and r['sb'] is not None]
    fm = lambda x: "-" if x is None else f"{x*100:+.1f}%"
    yn = lambda x: "-" if x is None else ("係" if x else "否")
    print(f"科技股 {len(tech)} 隻，半導體籃子 {len(semi)} 隻；收返 SMA50 事件 {len(rows)} 次\n")
    print("| 日期 | 科技突破闊度 | 半導體突破闊度 | 假突破 | 再破底 | QQQ 20 日 | 40 日 | 60 日 |\n|---|---|---|---|---|---|---|---|")
    for r in rows:
        print(f"| {r['d']} | {r['tb']:.0f}% | {r['sb']:.0f}% | {yn(r['fake'])} | {yn(r['relow'])} | {fm(r['r20'])} | {fm(r['r40'])} | {fm(r['r60'])} |")

    def summ(sel):
        k = [r for r in sel if r['fake'] is not None]
        k2 = [r for r in sel if r['relow'] is not None]
        k4 = [r for r in sel if r['r40'] is not None]
        if not k:
            return "0 | - | - | - | -"
        return (f"{len(sel)} | {sum(r['fake'] for r in k)/len(k)*100:.0f}%（{sum(r['fake'] for r in k)}/{len(k)}） | "
                + (f"{sum(r['relow'] for r in k2)/len(k2)*100:.0f}%（{sum(r['relow'] for r in k2)}/{len(k2)}）" if k2 else "-") + " | "
                + (f"{st.mean(r['r40'] for r in k4)*100:+.1f}% | {sum(r['r40'] > 0 for r in k4)}/{len(k4)}" if k4 else "- | -"))

    for key, lab in (("tb", "科技突破闊度"), ("sb", "半導體突破闊度")):
        print(f"\n## 按{lab}分（中位數 2018–21：{st.median(r[key] for r in rows if r['d'] < SPLIT):.0f}%）\n| 門檻 | 期間 | 次數 | 假突破 | 再破底 | QQQ 40 日平均 | 40 日升 |\n|---|---|---|---|---|---|---|")
        for th in (10, 15, 20, 25, 30):
            for hi_, lab2 in ((True, f">= {th}%"), (False, f"< {th}%")):
                for per, plab in ((lambda d: d < SPLIT, "2018–2021"), (lambda d: d >= SPLIT, "2022 至今")):
                    sel = [r for r in rows if per(r['d']) and ((r[key] >= th) == hi_)]
                    print(f"| {lab2} | {plab} | {summ(sel)} |")
    print("\n## 全部事件（基準）\n| 期間 | 次數 | 假突破 | 再破底 | QQQ 40 日平均 | 40 日升 |\n|---|---|---|---|---|---|")
    for per, plab in ((lambda d: d < SPLIT, "2018–2021"), (lambda d: d >= SPLIT, "2022 至今")):
        print(f"| {plab} | {summ([r for r in rows if per(r['d'])])} |")
    i = n - 1
    print(f"\n最新 {days[i]}：QQQ {qc[i]:.2f}，SMA50 {sma[i]:.2f}（{(qc[i]/sma[i]-1)*100:+.1f}%），過去 20 日低過 SMA50 {sum(below[i-19:i+1])} 日；"
          f"今日科技突破闊度 {breadth(tech, i):.0f}%，半導體 {breadth(semi, i):.0f}%")


if __name__ == "__main__":
    main(*sys.argv[1:])
