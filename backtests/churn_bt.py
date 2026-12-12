"""名單換血率（churn）回測，2026-12-12。

用 TradingView Pine「CHURN PIT」（USER;3f662ebb5aae42a19c1b56b85ac4142c）逐日重建當時嘅 Panel filter 名單：
  Liquid：市值 >= 50 億、30 日成交額 >= 5 億、高過 SMA200、EMA200、30 週 SMA、週線 MACD >= 0、
          ADR(20) >= 2%、ATR(14) >= 2%、季度營收按年 > 10%、EPS > 0
  7 個條件（新入要全部；已入選嘅條件 3、5 有回調寬限 B 2%，其餘冇寬限）——同任務 1 一樣。
宇宙 = 744 隻（TV_watchlist_all_744，backtests/churn_universe.json）。注意有倖存者偏差：用今日名單回看。
每批 10 隻，plot_0 = 批號，之後每隻 3 條 plot（今日、700 支前、1400 支前），值 = round(收市*100)*2 + 喺名單(1/0)。

換血率（同網頁一樣）：5 日（新增 + 移除）÷ 近 6 個收市日平均隻數。
結果：之後 20 日 QQQ 最大跌幅超過 5% 嘅機會、QQQ 20 日回報、名單（等權）20 日跑贏 QQQ 幾多。
揀門檻：2019–2021；驗證：2022 至今；逐年列。

用法：py -I churn_bt.py <tool-results 資料夾> <QQQ ohlcv 檔>
"""
import json, glob, os, sys, statistics as st, datetime as dt

K = 700
SPLIT = dt.date(2022, 1, 1)


def day(t):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).date()


def load(folder, fq, uni):
    j = json.load(open(fq, encoding="utf-8"))
    b = j.get("bars", j)
    q = {day(t): c for t, c in zip(b["t"], b["c"]) if c is not None}
    qd = sorted(q)
    pos = {d: i for i, d in enumerate(qd)}
    mem, close = {}, {}
    seen = set()
    for f in glob.glob(os.path.join(folder, "*run-pine-indicator*.txt")):
        try:
            r = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        if r.get("metainfo", {}).get("title") != "CHURN PIT" or "values" not in r:
            continue
        v = r["values"]; ts = [day(t) for t in v["t"]]; pl = v["plots"]
        bid = int(round([x for x in pl["plot_0"] if x is not None][-1]))
        if bid in seen or len(ts) < K:
            continue
        seen.add(bid)
        i0 = pos[ts[0]]
        for i in range(10):
            k = bid * 10 + i
            if k >= len(uni):
                break
            s = uni[k]
            if s in mem:
                continue
            m, c = {}, {}
            for o in range(3):
                arr = pl[f"plot_{1 + 3 * i + o}"]
                for rr, x in enumerate(arr):
                    if x is None:
                        continue
                    qi = i0 + rr - o * K
                    if qi < 0:
                        continue
                    d = qd[qi]
                    x = int(round(x)); m[d] = x & 1; c[d] = (x >> 1) / 100
            mem[s], close[s] = m, c
    return q, qd, mem, close, seen


def main(folder, fq):
    uni = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "churn_universe.json"), encoding="utf-8"))
    q, qd, mem, close, seen = load(folder, fq, uni)
    print(f"batches {len(seen)}/75, stocks {len(mem)}")
    days = [d for d in qd if d >= dt.date(2018, 6, 1)]
    L = {d: {s for s in mem if mem[s].get(d) == 1} for d in days}
    # yearly list size
    by = {}
    for d in days:
        by.setdefault(d.year, []).append(len(L[d]))
    print("平均名單隻數（逐年）:", {y: round(st.mean(v), 1) for y, v in by.items()})
    flow = {}
    for a, b in zip(days, days[1:]):
        flow[b] = (len(L[b] - L[a]), len(L[a] - L[b]))
    rows = []
    for i in range(6, len(days) - 20):
        d = days[i]
        if d < dt.date(2019, 1, 2):
            continue
        add = sum(flow[days[i - k]][0] for k in range(5)); rem = sum(flow[days[i - k]][1] for k in range(5))
        avg = st.mean(len(L[days[i - k]]) for k in range(6))
        if avg < 3:
            ch = None
        else:
            ch = (add + rem) / avg * 100
        q0 = q[d]; fut = [q[days[i + k]] for k in range(1, 21)]
        dd = min(fut) / q0 - 1; r20 = fut[-1] / q0 - 1
        ex = []
        for s in L[d]:
            c0 = close[s].get(d); c1 = close[s].get(days[i + 20])
            if c0 and c1:
                ex.append(c1 / c0 - 1 - r20)
        rows.append(dict(d=d, ch=ch, n=len(L[d]), avg=avg, dd=dd, r20=r20, ex=st.mean(ex) if ex else None))
    valid = [r for r in rows if r["ch"] is not None]
    print(f"日數 {len(rows)}，名單平均 < 3 隻（唔計換血率）{len(rows) - len(valid)} 日")
    pick = [r for r in valid if r["d"] < SPLIT]; val = [r for r in valid if r["d"] >= SPLIT]
    for lab, rs in (("2019–2021", pick), ("2022 至今", val)):
        cs = sorted(r["ch"] for r in rs)
        print(f"{lab} 換血率分佈：25% {cs[len(cs)//4]:.0f}，中位 {cs[len(cs)//2]:.0f}，75% {cs[3*len(cs)//4]:.0f}，90% {cs[9*len(cs)//10]:.0f}")
    base = lambda rs: (sum(r["dd"] < -0.05 for r in rs) / len(rs) * 100, st.mean(r["r20"] for r in rs) * 100)

    def table(edges, title):
        print(f"\n## {title}\n| 換血率 | 期間 | 日數 | QQQ 20 日內跌超過 5% | QQQ 20 日回報 | 名單跑贏 QQQ（20 日） |\n|---|---|---|---|---|---|")
        for lab, rs in (("2019–2021", pick), ("2022 至今", val)):
            p, m = base(rs)
            print(f"| 全部 | {lab} | {len(rs)} | {p:.0f}% | {m:+.2f}% | {st.mean(r['ex'] for r in rs if r['ex'] is not None)*100:+.2f}% |")
            for lo, hi in zip(edges, edges[1:]):
                g = [r for r in rs if lo <= r["ch"] < hi]
                if len(g) < 10:
                    print(f"| {lo}–{hi if hi < 1e9 else ''} | {lab} | {len(g)} | - | - | - |"); continue
                p, m = base(g); e = [r["ex"] for r in g if r["ex"] is not None]
                print(f"| {lo}–{hi if hi < 1e9 else ''} | {lab} | {len(g)} | {p:.0f}% | {m:+.2f}% | {st.mean(e)*100:+.2f}% |")

    table([0, 50, 100, 150, 200, 1e9], "按換血率分組")
    # per-year with candidate thresholds
    yrs = sorted({r["d"].year for r in valid})
    print("\n## 逐年：QQQ 20 日內跌超過 5% 機會（日數）")
    print("| 換血率 | " + " | ".join(map(str, yrs)) + " |\n|---|" + "---|" * len(yrs))
    for lo, hi in ((0, 100), (100, 150), (150, 1e9)):
        cells = []
        for y in yrs:
            g = [r for r in valid if r["d"].year == y and lo <= r["ch"] < hi]
            cells.append(f"{sum(r['dd'] < -0.05 for r in g)/len(g)*100:.0f}% ({len(g)})" if g else "-")
        print(f"| {lo}–{hi if hi < 1e9 else ''} | " + " | ".join(cells) + " |")
    print("| 全部 | " + " | ".join(f"{sum(r['dd'] < -0.05 for r in valid if r['d'].year == y)/max(1,sum(r['d'].year == y for r in valid))*100:.0f}%" for y in yrs) + " |")
    last = rows[-1]
    print("\n最後一日:", last["d"], "名單", last["n"])
    # latest churn using full days list (no forward window)
    i = len(days) - 1
    add = sum(flow[days[i - k]][0] for k in range(5)); rem = sum(flow[days[i - k]][1] for k in range(5))
    avg = st.mean(len(L[days[i - k]]) for k in range(6))
    print(f"重建名單最新 {days[i]}：隻數 {len(L[days[i]])}，5 日 +{add}/−{rem}，換血率 {(add+rem)/avg*100:.0f}%")
    print("重建名單最新成員:", sorted(L[days[i]]))


if __name__ == "__main__":
    main(*sys.argv[1:])
