"""組別同步（group move）回測，2026-12-12。

問題：大市弱嘅時候，如果同一個行業有好多隻股一齊相對強（group move），
  (1) 呢組股之後會唔會繼續跑贏 QQQ（持續）？
  (2) 大市之後會唔會好啲（領導股帶大市走出調整）？

資料：
  收市價 = 「CHURN PIT」逐日收市（744 隻，backtests/churn_universe.json，由 churn_bt.load() 讀）。
  行業 = TradingView syminfo.industry（「IND CODE」Pine 讀出，backtests/group_industry.json，739 隻）。
  QQQ = get_ohlcv 日線（到 2026-12-11）。
  注意倖存者偏差：宇宙係今日嘅名單回看；所以每樣結果都同「全部弱市日／全部組別日」比，唔睇絕對值。

定義：
  弱市日 = QQQ 收市低過 SMA50。
  強勢股（當日）= RS 線（收市 ÷ QQQ）創 50 日新高，兼收市高過自己 EMA21。
  組別啟動 = 行業有 >= 4 隻有數據嘅成員；最近 5 日內做過強勢股嘅成員比例 >= TH，而且 >= 3 隻。
  新啟動 = 今日啟動、之前 10 日冇啟動。
揀門檻：2018–2021；驗證：2022 至今；逐年列。

用法：py -I group_bt.py <tool-results 資料夾> <QQQ ohlcv 檔>
"""
import json, os, sys, statistics as st, datetime as dt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from churn_bt import load  # noqa: E402

SPLIT = dt.date(2022, 1, 1)
RSN, LOOK, MINM, MINC = 50, 5, 4, 3


def ema(xs, n):
    k = 2 / (n + 1); out = []; e = None
    for x in xs:
        if x is None:
            out.append(None); continue
        e = x if e is None else e + k * (x - e)
        out.append(e)
    return out


def main(folder, fq):
    here = os.path.dirname(os.path.abspath(__file__))
    uni = json.load(open(os.path.join(here, "churn_universe.json"), encoding="utf-8"))
    ind = json.load(open(os.path.join(here, "group_industry.json"), encoding="utf-8"))
    q, qd, mem, close, seen = load(folder, fq, uni)
    days = [d for d in qd if d >= dt.date(2018, 1, 2)]
    n = len(days); qc = [q[d] for d in days]
    sma50 = [st.mean(qc[i - 49:i + 1]) if i >= 49 else None for i in range(n)]
    weak = [sma50[i] is not None and qc[i] < sma50[i] for i in range(n)]
    # per-stock strong flag
    strong, px = {}, {}
    for s, cmap in close.items():
        if s not in ind:
            continue
        c = [cmap.get(d) for d in days]
        if sum(x is not None for x in c) < 300:
            continue
        e21 = ema(c, 21)
        rs = [c[i] / qc[i] if c[i] else None for i in range(n)]
        f = [False] * n
        for i in range(RSN, n):
            w = rs[i - RSN + 1:i + 1]
            if None in w or c[i] is None:
                continue
            f[i] = rs[i] >= max(w) and c[i] > e21[i]
        strong[s], px[s] = f, c
    groups = {}
    for s in strong:
        groups.setdefault(ind[s], []).append(s)
    groups = {g: m for g, m in groups.items() if len(m) >= MINM}
    print(f"stocks {len(strong)}, groups (>= {MINM}) {len(groups)}, days {days[0]}..{days[-1]}")

    def fwd(c, i, h):
        if i + h >= n or c[i] is None or c[i + h] is None:
            return None
        return c[i + h] / c[i] - 1

    def grp_ret(m, i, h):
        r = [fwd(px[s], i, h) for s in m]
        r = [x for x in r if x is not None]
        return st.mean(r) if r else None

    # rolling 250-day beta to QQQ per stock (only data up to that day)
    BW = 250
    qr = [None] + [qc[i] / qc[i - 1] - 1 for i in range(1, n)]
    beta = {}
    for s, c in px.items():
        b = [None] * n; win = []
        for i in range(1, n):
            r = c[i] / c[i - 1] - 1 if c[i] and c[i - 1] else None
            win.append((r, qr[i]))
            if len(win) > BW:
                win.pop(0)
            if len(win) == BW and all(x[0] is not None for x in win):
                xs = [x[1] for x in win]; ys = [x[0] for x in win]
                mx, my = st.mean(xs), st.mean(ys)
                vx = sum((x - mx) ** 2 for x in xs)
                b[i] = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / vx if vx else None
        beta[s] = b

    def gbeta(m, i):
        v = [beta[s][i] for s in m if beta[s][i] is not None]
        return st.median(v) if len(v) >= MINM else None

    gb = {g: [gbeta(m, i) for i in range(n)] for g, m in groups.items()}
    TH = 0.5
    ign0 = {}
    for g, m in groups.items():
        a = [False] * n
        for i in range(RSN + LOOK, n):
            live = [s for s in m if px[s][i] is not None]
            if len(live) < MINM:
                continue
            k = sum(any(strong[s][i - j] for j in range(LOOK)) for s in live)
            a[i] = k >= MINC and k / len(live) >= TH
        ign0[g] = a
    for BMIN in (None, 1.0, 1.2):
        # 只計組別中位 beta >= BMIN 嘅啟動（進攻型組別）
        ign = {g: [a[i] and (BMIN is None or (gb[g][i] is not None and gb[g][i] >= BMIN)) for i in range(n)] for g, a in ign0.items()}
        G = [sum(ign[g][i] for g in groups) for i in range(n)]
        print(f"\n######## TH = {TH:.0%}，組別中位 beta >= {BMIN} ########")
        # (1) persistence of newly ignited groups, weak days only, vs all group-days on weak days
        for h in (20, 40):
            rows = {"pick": [], "val": []}; base = {"pick": [], "val": []}
            for g, m in groups.items():
                a = ign[g]
                for i in range(RSN + LOOK, n - h):
                    if not weak[i] or (BMIN is not None and (gb[g][i] is None or gb[g][i] < BMIN)):
                        continue
                    gr = grp_ret(m, i, h); qr = fwd(qc, i, h)
                    if gr is None:
                        continue
                    key = "pick" if days[i] < SPLIT else "val"
                    base[key].append(gr - qr)
                    if a[i] and not any(a[max(0, i - 10):i]):
                        rows[key].append((days[i], g, gr - qr))
            print(f"\n(1) 新啟動組別 {h} 日跑贏 QQQ（弱市日）")
            print("| 期間 | 次數 | 平均跑贏 | 跑贏比例 | 全部組別日平均 | 全部組別日跑贏比例 |\n|---|---|---|---|---|---|")
            for key, lab in (("pick", "2018–2021"), ("val", "2022 至今")):
                ev = [x[2] for x in rows[key]]; b = base[key]
                if ev:
                    print(f"| {lab} | {len(ev)} | {st.mean(ev)*100:+.1f}% | {sum(x > 0 for x in ev)/len(ev)*100:.0f}% | {st.mean(b)*100:+.1f}% | {sum(x > 0 for x in b)/len(b)*100:.0f}% |")
            yrs = sorted({x[0].year for k in rows for x in rows[k]})
            print("逐年（次數，平均跑贏，跑贏比例）：" + "；".join(
                f"{y}: {len(e)}，{st.mean(e)*100:+.1f}%，{sum(x > 0 for x in e)/len(e)*100:.0f}%"
                for y in yrs for e in [[x[2] for k in rows for x in rows[k] if x[0].year == y]] if e))
        # (2) market after: weak days by number of ignited groups
        print("\n(2) 弱市日：啟動組別數目 vs 之後 QQQ")
        print("| 啟動組數 | 期間 | 日數 | QQQ 20 日回報 | 20 日後重返 SMA50 上 | QQQ 40 日回報 | 40 日後高過今日 |\n|---|---|---|---|---|---|---|")
        for lo, hi in ((0, 0), (1, 1), (2, 3), (4, 99)):
            for key, lab in (("pick", "2018–2021"), ("val", "2022 至今")):
                idx = [i for i in range(RSN + LOOK, n - 40) if weak[i] and lo <= G[i] <= hi and ((days[i] < SPLIT) == (key == "pick"))]
                if len(idx) < 10:
                    print(f"| {lo}–{hi} | {lab} | {len(idx)} | - | - | - | - |"); continue
                r20 = [fwd(qc, i, 20) for i in idx]; r40 = [fwd(qc, i, 40) for i in idx]
                back = [qc[i + 20] > sma50[i + 20] for i in idx]
                print(f"| {lo}–{hi if hi < 99 else ''} | {lab} | {len(idx)} | {st.mean(r20)*100:+.2f}% | {sum(back)/len(back)*100:.0f}% | {st.mean(r40)*100:+.2f}% | {sum(x > 0 for x in r40)/len(r40)*100:.0f}% |")
        yrs = sorted({d.year for d in days})
        print("\n逐年：弱市日 40 日後 QQQ 高過今日比例（日數）")
        print("| 啟動組數 | " + " | ".join(map(str, yrs)) + " |\n|---|" + "---|" * len(yrs))
        for lo, hi in ((0, 0), (1, 99), (2, 99)):
            cells = []
            for y in yrs:
                idx = [i for i in range(RSN + LOOK, n - 40) if weak[i] and lo <= G[i] <= hi and days[i].year == y]
                cells.append(f"{sum(fwd(qc, i, 40) > 0 for i in idx)/len(idx)*100:.0f}% ({len(idx)})" if idx else "-")
            print(f"| {lo}–{hi if hi < 99 else ''} | " + " | ".join(cells) + " |")
        i = n - 1
        print(f"\n最新 {days[i]}：弱市 {weak[i]}，啟動組別 {G[i]}：" + "、".join(sorted(g for g in groups if ign[g][i])))


if __name__ == "__main__":
    main(*sys.argv[1:])
