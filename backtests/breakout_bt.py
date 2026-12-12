"""突破成功率回測，2026-12-12（接 tech_bt.py）。

想法：之前測嘅都係「相對 QQQ 強」，弱市入面揀出嚟多數係低 beta 防守股。今次改睇絕對價格：突破之後企唔企得穩。
定義（只有收市價，冇成交量）：
  突破 = 收市高過之前 50 日最高收市（突破位），而之前 20 日呢隻股冇突破過（由底部出嚟嘅第一下）。
  成功 = 突破後第 10 日收市仍然 >= 突破位。
  突破成功率（第 d 日）= 喺 d-29 至 d-10 日發生嘅突破之中，成功嘅比例（第 d 日已經知道結果，冇偷睇）；最少 5 個突破先計。
  弱市日 = QQQ 收市低過 SMA50。
測兩樣：
  (A) 成功率高低 vs 之後 QQQ。
  (B) 成功率高低 vs 之後 20 日內新突破嘅成功率（突破勢頭有冇延續，用嚟決定加唔加注）。
股票池：科技股（同 tech_bt.TECH）為主，再用全部 725 隻做對照。
揀門檻：2018–2021；驗證：2022 至今；逐年列。宇宙係今日名單回看（倖存者偏差），只同基準比較。

用法：py -I breakout_bt.py <tool-results 資料夾> <QQQ ohlcv 檔>
"""
import json, os, sys, statistics as st, datetime as dt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from churn_bt import load  # noqa: E402
from tech_bt import TECH  # noqa: E402

SPLIT = dt.date(2022, 1, 1)
HN, GAP, HOLD = 50, 20, 10


def run(label, px, days, qc, sma50, weak):
    n = len(days)
    ev = []  # (i, success)
    for s, c in px.items():
        last = -999
        for i in range(HN, n - 0):
            w = c[i - HN:i]
            if c[i] is None or None in w:
                continue
            piv = max(w)
            if c[i] > piv:
                if i - last > GAP:
                    ok = None
                    if i + HOLD < n and c[i + HOLD] is not None:
                        ok = c[i + HOLD] >= piv
                    ev.append((i, ok, s))
                last = i
    byday = {}
    for i, ok, s in ev:
        byday.setdefault(i, []).append(ok)
    rate, cnt = [None] * n, [0] * n
    for d in range(n):
        xs = [o for i in range(max(0, d - 29), d - 9) for o in byday.get(i, []) if o is not None]
        cnt[d] = len(xs)
        if len(xs) >= 5:
            rate[d] = sum(xs) / len(xs) * 100
    fwd = lambda i, h: qc[i + h] / qc[i] - 1 if i + h < n else None
    per = lambda i: "pick" if days[i] < SPLIT else "val"
    allok = [o for i, o, s in ev if o is not None]
    print(f"\n==================== {label}：{len(px)} 隻，突破 {len(ev)} 次，整體成功率 {sum(allok)/len(allok)*100:.0f}% ====================")
    for key, lab in (("pick", "2018–2021"), ("val", "2022 至今")):
        v = sorted(rate[i] for i in range(n) if rate[i] is not None and per(i) == key and i < n - 40)
        print(f"{lab} 成功率分佈：25% {v[len(v)//4]:.0f}%，中位 {v[len(v)//2]:.0f}%，75% {v[3*len(v)//4]:.0f}%")
    buckets = [("< 40%", 0, 40), ("40–55%", 40, 55), ("55–70%", 55, 70), (">= 70%", 70, 101)]

    def nxt(d):
        xs = [o for i in range(d + 1, d + 21) for o in byday.get(i, []) if o is not None]
        return xs

    for wlab, wf in (("弱市日", lambda i: weak[i]), ("所有日子", lambda i: True)):
        print(f"\n## {wlab}：突破成功率 vs 之後\n| 成功率 | 期間 | 日數 | QQQ 20 日 | 20 日後返上 SMA50 | QQQ 40 日 | 40 日後高過今日 | 之後 20 日新突破成功率（次數） |\n|---|---|---|---|---|---|---|---|")
        for bl, lo, hi in buckets:
            for key, lab in (("pick", "2018–2021"), ("val", "2022 至今")):
                idx = [i for i in range(HN + 30, n - 40) if rate[i] is not None and lo <= rate[i] < hi and per(i) == key and wf(i)]
                if len(idx) < 10:
                    print(f"| {bl} | {lab} | {len(idx)} | - | - | - | - | - |"); continue
                r20 = [fwd(i, 20) for i in idx]; r40 = [fwd(i, 40) for i in idx]
                back = [qc[i + 20] > sma50[i + 20] for i in idx]
                nx = [o for i in idx for o in nxt(i)]
                print(f"| {bl} | {lab} | {len(idx)} | {st.mean(r20)*100:+.2f}% | {sum(back)/len(back)*100:.0f}% | {st.mean(r40)*100:+.2f}% | {sum(x > 0 for x in r40)/len(r40)*100:.0f}% | "
                      + (f"{sum(nx)/len(nx)*100:.0f}%（{len(nx)}）" if nx else "-") + " |")
            # base
        for key, lab in (("pick", "2018–2021"), ("val", "2022 至今")):
            idx = [i for i in range(HN + 30, n - 40) if rate[i] is not None and per(i) == key and wf(i)]
            r40 = [fwd(i, 40) for i in idx]; nx = [o for i in idx for o in nxt(i)]
            print(f"| 全部 | {lab} | {len(idx)} | | | {st.mean(r40)*100:+.2f}% | {sum(x > 0 for x in r40)/len(r40)*100:.0f}% | {sum(nx)/len(nx)*100:.0f}%（{len(nx)}） |")
    yrs = sorted({d.year for d in days})
    print("\n逐年（弱市日）：成功率 >= 55% vs < 40%")
    print("| | " + " | ".join(map(str, yrs)) + " |\n|---|" + "---|" * len(yrs))
    for bl, lo, hi in (("< 40%：40 日後 QQQ 高過今日", 0, 40), (">= 55%：40 日後 QQQ 高過今日", 55, 101)):
        cells = []
        for y in yrs:
            idx = [i for i in range(HN + 30, n - 40) if rate[i] is not None and lo <= rate[i] < hi and weak[i] and days[i].year == y]
            cells.append(f"{sum(fwd(i, 40) > 0 for i in idx)/len(idx)*100:.0f}% ({len(idx)})" if idx else "-")
        print(f"| {bl} | " + " | ".join(cells) + " |")
    for bl, lo, hi in (("< 40%：之後新突破成功率", 0, 40), (">= 55%：之後新突破成功率", 55, 101)):
        cells = []
        for y in yrs:
            nx = [o for i in range(HN + 30, n - 40) if rate[i] is not None and lo <= rate[i] < hi and weak[i] and days[i].year == y for o in nxt(i)]
            cells.append(f"{sum(nx)/len(nx)*100:.0f}% ({len(nx)})" if nx else "-")
        print(f"| {bl} | " + " | ".join(cells) + " |")
    i = n - 1
    rec = sorted((days[j].isoformat(), s.split(':')[1], o) for j, o, s in ev if j >= n - 30)
    print(f"\n最新 {days[i]}：弱市 {weak[i]}，突破成功率 {rate[i] if rate[i] is None else round(rate[i])}%（計入 {cnt[i]} 個突破），20 日前 {rate[i-20] if rate[i-20] is None else round(rate[i-20])}%")
    print("最近 30 日突破：" + "；".join(f"{d[5:]} {t}{'' if o is None else ('✓' if o else '✗')}" for d, t, o in rec))


def main(folder, fq):
    here = os.path.dirname(os.path.abspath(__file__))
    uni = json.load(open(os.path.join(here, "churn_universe.json"), encoding="utf-8"))
    ind = json.load(open(os.path.join(here, "group_industry.json"), encoding="utf-8"))
    q, qd, mem, close, seen = load(folder, fq, uni)
    days = [d for d in qd if d >= dt.date(2018, 1, 2)]
    n = len(days); qc = [q[d] for d in days]
    sma50 = [st.mean(qc[i - 49:i + 1]) if i >= 49 else None for i in range(n)]
    weak = [sma50[i] is not None and qc[i] < sma50[i] for i in range(n)]
    allpx = {}
    for s, cmap in close.items():
        c = [cmap.get(d) for d in days]
        if sum(x is not None for x in c) >= 300:
            allpx[s] = c
    tech = {s: c for s, c in allpx.items() if ind.get(s) in TECH}
    run("科技股", tech, days, qc, sma50, weak)
    run("全部股票（對照）", allpx, days, qc, sma50, weak)


if __name__ == "__main__":
    main(*sys.argv[1:])
