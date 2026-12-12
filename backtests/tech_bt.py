"""成長／科技股走強回測，2026-12-12（接 group_bt.py）。

用戶要求只睇成長／科技股：大市弱嗰陣，科技股有冇成組走強？走強之後會唔會持續，大市會唔會跟住好返？
成長股 = 市場普遍當係成長嘅科技相關股（用戶 2026-12-05 定），所以用 TradingView 行業名揀，唔用數字公式：
  TECH 行業見下面 TECH。注意 AMAT、ENTG 等半導體設備股被 TradingView 歸入 Industrial Machinery，冇計入。
其餘定義同 group_bt.py：
  弱市日 = QQQ 收市低過 SMA50。
  強勢股 = RS 線（收市 ÷ QQQ）創 50 日新高，兼收市高過自己 EMA21。
  科技走強比例 = 科技股之中，最近 5 日內做過強勢股嘅比例。
  科技組別啟動 = 科技行業內 >= 50% 成員（最少 3 隻）5 日內做過強勢股。
揀門檻：2018–2021；驗證：2022 至今；逐年列。宇宙係今日名單回看（倖存者偏差），只同基準比較。

用法：py -I tech_bt.py <tool-results 資料夾> <QQQ ohlcv 檔>
"""
import json, os, sys, statistics as st, datetime as dt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from churn_bt import load  # noqa: E402
from group_bt import ema  # noqa: E402

TECH = ["Packaged Software", "Semiconductors", "Internet Software/Services", "Information Technology Services",
        "Data Processing Services", "Internet Retail", "Telecommunications Equipment", "Computer Peripherals",
        "Computer Processing Hardware", "Electronic Production Equipment"]
SPLIT = dt.date(2022, 1, 1)
RSN, LOOK = 50, 5


def main(folder, fq):
    here = os.path.dirname(os.path.abspath(__file__))
    uni = json.load(open(os.path.join(here, "churn_universe.json"), encoding="utf-8"))
    ind = json.load(open(os.path.join(here, "group_industry.json"), encoding="utf-8"))
    q, qd, mem, close, seen = load(folder, fq, uni)
    days = [d for d in qd if d >= dt.date(2018, 1, 2)]
    n = len(days); qc = [q[d] for d in days]
    sma50 = [st.mean(qc[i - 49:i + 1]) if i >= 49 else None for i in range(n)]
    weak = [sma50[i] is not None and qc[i] < sma50[i] for i in range(n)]
    strong, px, E21 = {}, {}, {}
    for s, cmap in close.items():
        if ind.get(s) not in TECH:
            continue
        c = [cmap.get(d) for d in days]
        if sum(x is not None for x in c) < 300:
            continue
        e21 = ema(c, 21); rs = [c[i] / qc[i] if c[i] else None for i in range(n)]
        f = [False] * n
        for i in range(RSN, n):
            w = rs[i - RSN + 1:i + 1]
            if None in w or c[i] is None:
                continue
            f[i] = rs[i] >= max(w) and c[i] > e21[i]
        strong[s], px[s] = f, c
        E21[s] = e21
    groups = {}
    for s in strong:
        groups.setdefault(ind[s], []).append(s)
    print(f"科技股 {len(strong)} 隻：" + "、".join(f"{g} {len(m)}" for g, m in sorted(groups.items(), key=lambda x: -len(x[1]))))

    def fwd(c, i, h):
        return c[i + h] / c[i] - 1 if i + h < n and c[i] and c[i + h] else None

    st5 = {s: [i >= LOOK and any(f[i - j] for j in range(LOOK)) for i in range(n)] for s, f in strong.items()}
    share = [None] * n
    for i in range(RSN + LOOK, n):
        live = [s for s in strong if px[s][i] is not None and px[s][i - RSN] is not None]
        share[i] = sum(st5[s][i] for s in live) / len(live) * 100 if len(live) >= 20 else None
    ign = {}
    for g, m in groups.items():
        a = [False] * n
        for i in range(RSN + LOOK, n):
            live = [s for s in m if px[s][i] is not None]
            if len(live) >= 4:
                k = sum(st5[s][i] for s in live)
                a[i] = k >= 3 and k / len(live) >= 0.5
        ign[g] = a
    G = [sum(ign[g][i] for g in groups) for i in range(n)]
    idx_all = [i for i in range(RSN + LOOK + 10, n - 40) if weak[i] and share[i] is not None]
    per = lambda i: "pick" if days[i] < SPLIT else "val"
    for key, lab in (("pick", "2018–2021"), ("val", "2022 至今")):
        v = sorted(share[i] for i in idx_all if per(i) == key)
        print(f"{lab} 弱市日科技走強比例：25% {v[len(v)//4]:.0f}%，中位 {v[len(v)//2]:.0f}%，75% {v[3*len(v)//4]:.0f}%，90% {v[9*len(v)//10]:.0f}%")

    def stats(idx):
        r20 = [fwd(qc, i, 20) for i in idx]; r40 = [fwd(qc, i, 40) for i in idx]
        back = [qc[i + 20] > sma50[i + 20] for i in idx]
        ex = []
        for i in idx:
            tr = [fwd(px[s], i, 40) for s in strong if st5[s][i]]
            tr = [x for x in tr if x is not None]
            if tr:
                ex.append(st.mean(tr) - r40[idx.index(i)])
        return (f"{len(idx)} | {st.mean(r20)*100:+.2f}% | {sum(back)/len(back)*100:.0f}% | {st.mean(r40)*100:+.2f}% | "
                f"{sum(x > 0 for x in r40)/len(r40)*100:.0f}% | {(st.mean(ex)*100 if ex else float('nan')):+.1f}%")

    def table(title, buckets, fn):
        print(f"\n## {title}\n| 分組 | 期間 | 日數 | QQQ 20 日 | 20 日後返上 SMA50 | QQQ 40 日 | 40 日後高過今日 | 走強科技股 40 日跑贏 QQQ |\n|---|---|---|---|---|---|---|---|")
        for lab_b, cond in buckets:
            for key, lab in (("pick", "2018–2021"), ("val", "2022 至今")):
                idx = [i for i in idx_all if per(i) == key and cond(fn(i))]
                print(f"| {lab_b} | {lab} | " + (stats(idx) if len(idx) >= 10 else f"{len(idx)} | - | - | - | - | -") + " |")

    table("弱市日：科技走強比例", [("< 10%", lambda x: x < 10), ("10–20%", lambda x: 10 <= x < 20), ("20–30%", lambda x: 20 <= x < 30), (">= 30%", lambda x: x >= 30)], lambda i: share[i])
    table("弱市日：科技走強比例 10 日變化", [("跌", lambda x: x < 0), ("升 0–10 點", lambda x: 0 <= x < 10), ("升 >= 10 點", lambda x: x >= 10)], lambda i: share[i] - share[i - 10] if share[i - 10] is not None else -99)
    table("弱市日：啟動科技組別數目", [("0", lambda x: x == 0), ("1", lambda x: x == 1), (">= 2", lambda x: x >= 2)], lambda i: G[i])
    yrs = sorted({d.year for d in days})
    print("\n逐年：弱市日 40 日後 QQQ 高過今日比例（日數）")
    print("| 科技走強比例 | " + " | ".join(map(str, yrs)) + " |\n|---|" + "---|" * len(yrs))
    for lab_b, cond in (("< 20%", lambda x: x < 20), (">= 20%", lambda x: x >= 20), ("10 日升 >= 10 點", None)):
        cells = []
        for y in yrs:
            if cond:
                idx = [i for i in idx_all if days[i].year == y and cond(share[i])]
            else:
                idx = [i for i in idx_all if days[i].year == y and share[i - 10] is not None and share[i] - share[i - 10] >= 10]
            cells.append(f"{sum(fwd(qc, i, 40) > 0 for i in idx)/len(idx)*100:.0f}% ({len(idx)})" if idx else "-")
        print(f"| {lab_b} | " + " | ".join(cells) + " |")
    # persistence: newly ignited tech groups on weak days
    print("\n## 新啟動科技組別 40 日跑贏 QQQ（弱市日）\n| 期間 | 次數 | 平均跑贏 | 跑贏比例 | 科技組別全部弱市日平均 | 跑贏比例 |\n|---|---|---|---|---|---|")
    ev = {"pick": [], "val": []}; base = {"pick": [], "val": []}
    for g, m in groups.items():
        for i in range(RSN + LOOK + 10, n - 40):
            if not weak[i]:
                continue
            r = [fwd(px[s], i, 40) for s in m]; r = [x for x in r if x is not None]
            if not r:
                continue
            x = st.mean(r) - fwd(qc, i, 40)
            base[per(i)].append(x)
            if ign[g][i] and not any(ign[g][i - 10:i]):
                ev[per(i)].append((days[i], g, x))
    for key, lab in (("pick", "2018–2021"), ("val", "2022 至今")):
        e = [x[2] for x in ev[key]]; b = base[key]
        print(f"| {lab} | {len(e)} | {st.mean(e)*100:+.1f}% | {sum(x > 0 for x in e)/len(e)*100:.0f}% | {st.mean(b)*100:+.1f}% | {sum(x > 0 for x in b)/len(b)*100:.0f}% |")
    print("事件：" + "；".join(f"{d} {g} {x*100:+.0f}%" for k in ("pick", "val") for d, g, x in ev[k]))
    extra(days, n, qc, weak, px, E21, st5, idx_all, per, fwd)
    i = n - 1
    print(f"\n最新 {days[i]}：弱市 {weak[i]}，科技走強比例 {share[i]:.0f}%（10 日前 {share[i-10]:.0f}%），啟動科技組別 {G[i]}："
          + "、".join(g for g in groups if ign[g][i]))
    print("最近 5 日走強科技股：" + " ".join(sorted(s.split(':')[1] for s in strong if st5[s][i])))


def extra(days, n, qc, weak, px, E21, st5, idx_all, per, fwd):
    """抗跌分數同領導組持續度（只計科技股）。
    抗跌分數 = 最近 10 個 QQQ 跌 >= 1% 嘅日子入面，隻股收升或者跌唔夠 QQQ 一半嘅日數（0–10）。
    持續度 = 10 日前做過強勢股嘅科技股（10 日前嗰 5 日內），今日仲企喺 EMA21 上面嘅比例；結果由今日起計，冇偷睇。
    """
    qr = [None] + [qc[i] / qc[i - 1] - 1 for i in range(1, n)]
    down = [i for i in range(1, n) if qr[i] <= -0.01]
    score = {}
    for s, c in px.items():
        sc = [None] * n; j = 0
        for i in range(n):
            while j < len(down) and down[j] <= i:
                j += 1
            last = down[max(0, j - 10):j]
            if len(last) < 10 or i - last[0] > 120:
                continue
            ok = 0; bad = False
            for d in last:
                if c[d] is None or c[d - 1] is None:
                    bad = True; break
                r = c[d] / c[d - 1] - 1
                ok += r > qr[d] / 2
            if not bad:
                sc[i] = ok
        score[s] = sc
    print("\n## 抗跌分數（科技股，弱市日）：分數高嘅股之後 40 日跑贏 QQQ 幾多\n| 分數 | 期間 | 股日數 | 平均跑贏 | 跑贏比例 |\n|---|---|---|---|---|")
    for lo, hi in ((0, 3), (4, 5), (6, 7), (8, 10)):
        for key, lab in (("pick", "2018–2021"), ("val", "2022 至今")):
            ex = []
            for i in idx_all:
                if per(i) != key:
                    continue
                q40 = fwd(qc, i, 40)
                for s in px:
                    v = score[s][i]
                    if v is not None and lo <= v <= hi:
                        r = fwd(px[s], i, 40)
                        if r is not None:
                            ex.append(r - q40)
            if ex:
                print(f"| {lo}–{hi} | {lab} | {len(ex)} | {st.mean(ex)*100:+.1f}% | {sum(x > 0 for x in ex)/len(ex)*100:.0f}% |")
    yrs = sorted({d.year for d in days})
    print("逐年（分數 >= 8 減 分數 <= 5 嘅 40 日平均跑贏差，股日數）：" + "；".join(
        f"{y}: {(st.mean(h) - st.mean(l))*100:+.1f} 點（{len(h)}）"
        for y in yrs
        for h, l in [([fwd(px[s], i, 40) - fwd(qc, i, 40) for i in idx_all if days[i].year == y for s in px if score[s][i] is not None and score[s][i] >= 8 and fwd(px[s], i, 40) is not None],
                      [fwd(px[s], i, 40) - fwd(qc, i, 40) for i in idx_all if days[i].year == y for s in px if score[s][i] is not None and score[s][i] <= 5 and fwd(px[s], i, 40) is not None])]
        if h and l))
    # market: share of tech stocks with score >= 8
    hs = {}
    for i in idx_all:
        live = [s for s in px if score[s][i] is not None]
        hs[i] = sum(score[s][i] >= 8 for s in live) / len(live) * 100 if len(live) >= 20 else None
    print("\n## 抗跌股比例（科技股分數 >= 8 嘅比例）vs 之後 QQQ（弱市日）\n| 比例 | 期間 | 日數 | QQQ 40 日 | 40 日後高過今日 |\n|---|---|---|---|---|")
    for lo, hi in ((0, 10), (10, 20), (20, 101)):
        for key, lab in (("pick", "2018–2021"), ("val", "2022 至今")):
            idx = [i for i in idx_all if per(i) == key and hs[i] is not None and lo <= hs[i] < hi]
            if len(idx) >= 10:
                r = [fwd(qc, i, 40) for i in idx]
                print(f"| {lo}–{hi}% | {lab} | {len(idx)} | {st.mean(r)*100:+.2f}% | {sum(x > 0 for x in r)/len(r)*100:.0f}% |")
            else:
                print(f"| {lo}–{hi}% | {lab} | {len(idx)} | - | - |")
    # persistence
    print("\n## 領導組持續度（10 日前走強嘅科技股，今日仲企 EMA21 上面嘅比例；弱市日）\n| 持續度 | 期間 | 日數 | 嗰批股之後 40 日跑贏 QQQ | QQQ 40 日 | 40 日後 QQQ 高過今日 |\n|---|---|---|---|---|---|")
    pers = {}
    for i in idx_all:
        S = [s for s in px if st5[s][i - 10] and px[s][i] is not None]
        if len(S) < 5:
            continue
        pers[i] = (sum(px[s][i] > E21[s][i] for s in S) / len(S) * 100, S)
    for lo, hi in ((0, 40), (40, 60), (60, 80), (80, 101)):
        for key, lab in (("pick", "2018–2021"), ("val", "2022 至今")):
            idx = [i for i in pers if per(i) == key and lo <= pers[i][0] < hi]
            if len(idx) < 10:
                print(f"| {lo}–{hi}% | {lab} | {len(idx)} | - | - | - |"); continue
            ex = []
            for i in idx:
                r = [fwd(px[s], i, 40) for s in pers[i][1]]; r = [x for x in r if x is not None]
                if r:
                    ex.append(st.mean(r) - fwd(qc, i, 40))
            q = [fwd(qc, i, 40) for i in idx]
            print(f"| {lo}–{hi}% | {lab} | {len(idx)} | {st.mean(ex)*100:+.1f}% | {st.mean(q)*100:+.2f}% | {sum(x > 0 for x in q)/len(q)*100:.0f}% |")
    print("逐年：持續度 >= 60% 時 40 日後 QQQ 高過今日比例（日數）：" + "；".join(
        f"{y}: {sum(fwd(qc, i, 40) > 0 for i in ix)/len(ix)*100:.0f}%（{len(ix)}）"
        for y in yrs for ix in [[i for i in pers if days[i].year == y and pers[i][0] >= 60]] if ix))
    i = n - 1
    live = [s for s in px if score[s][i] is not None]
    top = sorted((s for s in live if score[s][i] >= 8), key=lambda s: -score[s][i])
    S = [s for s in px if st5[s][i - 10] and px[s][i] is not None]
    print(f"\n最新 {days[i]}：抗跌分數 >= 8 嘅科技股 {len(top)}/{len(live)}：" + " ".join(f"{s.split(':')[1]}({score[s][i]})" for s in top))
    if S:
        print(f"持續度：10 日前走強 {len(S)} 隻，今日仲企 EMA21 上面 {sum(px[s][i] > E21[s][i] for s in S)} 隻（{sum(px[s][i] > E21[s][i] for s in S)/len(S)*100:.0f}%）")


if __name__ == "__main__":
    main(*sys.argv[1:])
