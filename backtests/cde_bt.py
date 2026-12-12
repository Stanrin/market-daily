"""C（洗清）、D（領導股質素）、E（風險胃納比率＋跟進日）回測，2026-12-12。

資料：regime_data/*.json（TradingView 日線）＋ CHURN PIT 股價（725 隻今日名單，只有收市價）。
事件類訊號：第一次出現（之前 20 日冇出過）先計；結果睇 QQQ 40 日後高過當日比例、40 日平均、40 日內最大再跌平均。
狀態類訊號：只計弱市日（QQQ 低過 SMA50），分組比較。
對照：同期全部弱市日。揀：2018–2021；驗證：2022 至今；逐年列事件。

C7  52 週新低潮退：收市創 252 日新低嘅股佔全部 >= 10%，之後 10 日內回落到高峰一半以下 → 事件日。
C8a 企 SMA50 上面嘅股 < 15%（第一日）。
C8b 企 SMA50 上面嘅股 10 日內曾經 < 15%，今日返到 >= 30%。
C9a VIX 高過 VIX3M（期限倒掛）第一日。
C9b 倒掛最少 3 日之後，VIX 返到低過 VIX3M。
C10 闊度急升：企 SMA10 上面嘅股，10 日內由 < 40% 升到 > 61.5%。
D11 科技股（tech_bt.TECH）離 252 日高位 25% 以內嘅比例（狀態，弱市日）。
D13 科技股淨新高（252 日新高隻數減新低隻數）由負轉正，而 QQQ 仲低過 SMA50（事件）。
E15 SMH÷QQQ、IGV÷QQQ、SPHB÷SPLV、ARKK÷QQQ 高過／低過自己 SMA50（狀態，弱市日），
    同埋比率升穿自己 SMA50 而 QQQ 仲低過 SMA50（事件）。
E16 跟進日：QQQ 收市創 20 日新低、而嗰日低過 SMA50 = 低位 L；之後第 4 日或以後，冇收穿 L，
    QQQ 單日升 >= 1.5% 兼成交多過前一日 → 跟進日；另計 25 日內收穿 L = 失敗。
D12（業績跳空）同 D14（放量）冇做：手頭冇業績日期，股票冇成交量。

用法：py -I cde_bt.py <tool-results 資料夾> <舊 QQQ ohlcv 檔（churn_bt.load 用）>
"""
import json, os, sys, statistics as st, datetime as dt

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from churn_bt import load  # noqa: E402
from tech_bt import TECH  # noqa: E402

SPLIT = dt.date(2022, 1, 1)


def series(name, field="c"):
    j = json.load(open(os.path.join(HERE, "regime_data", name + ".json"), encoding="utf-8"))
    b = j["bars"]
    return {dt.datetime.fromtimestamp(t, dt.timezone.utc).date(): v for t, v in zip(b["t"], b[field])}


def sma(x, k):
    return [st.mean(x[i - k + 1:i + 1]) if i >= k - 1 and None not in x[i - k + 1:i + 1] else None for i in range(len(x))]


def main(folder, fq):
    Q = series("QQQ"); QV = series("QQQ", "v")
    days = sorted(Q); n = len(days); qc = [Q[d] for d in days]; qv = [QV[d] for d in days]

    def align(m):
        out, last = [], None
        for d in days:
            last = m.get(d, last); out.append(last)
        return out
    S = {k: align(series(k)) for k in ("VIX", "VIX3M", "SMH", "IGV", "SPHB", "SPLV", "ARKK")}
    s50 = sma(qc, 50)
    start = days.index(min(d for d in days if d >= dt.date(2018, 1, 2)))
    weak = [s50[i] is not None and qc[i] < s50[i] for i in range(n)]
    uni = json.load(open(os.path.join(HERE, "churn_universe.json"), encoding="utf-8"))
    ind = json.load(open(os.path.join(HERE, "group_industry.json"), encoding="utf-8"))
    _, _, _, close, _ = load(folder, fq, uni)
    px = {}
    for s, cmap in close.items():
        c = [cmap.get(d) for d in days]
        if sum(x is not None for x in c) >= 300:
            px[s] = c
    print(f"股票 {len(px)} 隻，科技 {sum(ind.get(s) in TECH for s in px)} 隻")
    # breadth series
    lo52, ab50, ab10, tw25, tnh = ([None] * n for _ in range(5))
    for i in range(start - 5, n):
        L = H = A50 = A10 = tot = tt = t25 = th = tl = 0
        for s, c in px.items():
            w = c[i - 251:i + 1]
            if c[i] is None or None in w:
                continue
            tot += 1; mx, mn = max(w), min(w)
            L += c[i] <= mn
            A50 += c[i] > st.mean(w[-50:]); A10 += c[i] > st.mean(w[-10:])
            if ind.get(s) in TECH:
                tt += 1; t25 += c[i] >= 0.75 * mx; th += c[i] >= mx; tl += c[i] <= mn
        if tot >= 200:
            lo52[i], ab50[i], ab10[i] = L / tot * 100, A50 / tot * 100, A10 / tot * 100
        if tt >= 50:
            tw25[i], tnh[i] = t25 / tt * 100, th - tl
    f40 = lambda i: qc[i + 40] / qc[i] - 1
    mdd = lambda i: min(qc[i + 1:i + 41]) / qc[i] - 1
    per = lambda i: "pick" if days[i] < SPLIT else "val"
    rng = [i for i in range(start, n - 40)]

    def stats(idx):
        if not idx:
            return "0 | - | - | -"
        return f"{len(idx)} | {sum(f40(i) > 0 for i in idx)/len(idx)*100:.0f}% | {st.mean(f40(i) for i in idx)*100:+.1f}% | {st.mean(mdd(i) for i in idx)*100:.1f}%"

    base = {k: [i for i in rng if weak[i] and per(i) == k] for k in ("pick", "val")}
    print("\n## 事件類訊號（之前 20 日冇出過先計）\n| 訊號 | 2018–21 次數 | 40 日升 | 40 日平均 | 40 日內再跌 | 2022 至今 次數 | 40 日升 | 40 日平均 | 40 日內再跌 |\n|---|---|---|---|---|---|---|---|---|")
    print(f"| 對照：全部弱市日 | {stats(base['pick'])} | {stats(base['val'])} |")
    evlist = {}

    def event(name, flag):
        ev, last = [], -99
        for i in range(start, n):
            if flag(i):
                if i - last > 20:
                    ev.append(i)
                last = i
        evlist[name] = ev
        e = [i for i in ev if i < n - 40]
        print(f"| {name} | {stats([i for i in e if per(i)=='pick'])} | {stats([i for i in e if per(i)=='val'])} |")

    def c7(i):
        w = [x for x in lo52[i - 10:i] if x is not None]
        return bool(w) and max(w) >= 10 and lo52[i] is not None and lo52[i] <= max(w) / 2
    event("C7 新低潮退", c7)
    event("C8a 企 SMA50 上 < 15%", lambda i: ab50[i] is not None and ab50[i] < 15)
    event("C8b 由 < 15% 返到 >= 30%", lambda i: ab50[i] is not None and ab50[i] >= 30 and any(x is not None and x < 15 for x in ab50[i - 10:i]))
    inv = [S["VIX"][i] is not None and S["VIX3M"][i] is not None and S["VIX"][i] > S["VIX3M"][i] for i in range(n)]
    event("C9a VIX 倒掛第一日", lambda i: inv[i])
    event("C9b 倒掛 >= 3 日後回復", lambda i: not inv[i] and inv[i - 1] and inv[i - 2] and inv[i - 3])
    event("C10 闊度急升", lambda i: ab10[i] is not None and ab10[i] > 61.5 and any(x is not None and x < 40 for x in ab10[i - 10:i]))
    event("D13 科技淨新高轉正（QQQ 弱）", lambda i: weak[i] and tnh[i] is not None and tnh[i - 1] is not None and tnh[i] > 0 >= tnh[i - 1])
    ratios = {"SMH÷QQQ": [a / b for a, b in zip(S["SMH"], qc)], "IGV÷QQQ": [a / b for a, b in zip(S["IGV"], qc)],
              "SPHB÷SPLV": [a / b for a, b in zip(S["SPHB"], S["SPLV"])], "ARKK÷QQQ": [a / b for a, b in zip(S["ARKK"], qc)]}
    r50 = {k: sma(v, 50) for k, v in ratios.items()}
    for k in ratios:
        event(f"E15 {k} 升穿 SMA50（QQQ 弱）", lambda i, k=k: weak[i] and ratios[k][i] > r50[k][i] and ratios[k][i - 1] <= r50[k][i - 1])
    # E16 follow-through day
    ftd, fail = [], {}
    i = start
    while i < n:
        if weak[i] and qc[i] <= min(qc[i - 19:i + 1]):
            L, li = qc[i], i; j = i + 1; got = None
            while j < n and j - li <= 30:
                if qc[j] < L:
                    L, li = qc[j], j
                elif j - li >= 3 and qc[j] / qc[j - 1] - 1 >= 0.015 and qc[j] > qc[j - 1] and qv[j] > qv[j - 1]:
                    got = j; break
                j += 1
            if got is not None:
                ftd.append(got)
                fail[got] = None if got + 25 >= n else any(qc[k] < L for k in range(got + 1, got + 26))
                i = got + 20
                continue
            i = j
        i += 1
    evlist["E16 跟進日"] = ftd
    e = [i for i in ftd if i < n - 40]
    print(f"| E16 跟進日 | {stats([i for i in e if per(i)=='pick'])} | {stats([i for i in e if per(i)=='val'])} |")
    fp = [fail[i] for i in ftd if fail[i] is not None and per(i) == "pick"]; fv = [fail[i] for i in ftd if fail[i] is not None and per(i) == "val"]
    print(f"跟進日之後 25 日內收穿低位（失敗）：2018–21 {sum(fp)}/{len(fp)}，2022 至今 {sum(fv)}/{len(fv)}")
    print("\n## 事件日期（逐年）")
    for k, ev in evlist.items():
        print(f"- {k}：" + "，".join(f"{days[i]}{'' if i >= n - 40 else ('↑' if f40(i) > 0 else '↓')}" for i in ev))
    # states
    print("\n## 狀態類（弱市日）\n| 訊號 | 值 | 2018–21 日數 | 40 日升 | 40 日平均 | 40 日內再跌 | 2022 至今 日數 | 40 日升 | 40 日平均 | 40 日內再跌 |\n|---|---|---|---|---|---|---|---|---|---|")
    def state(name, fn, buckets):
        for lab, cond in buckets:
            a = [i for i in rng if weak[i] and fn(i) is not None and cond(fn(i))]
            print(f"| {name} | {lab} | {stats([i for i in a if per(i)=='pick'])} | {stats([i for i in a if per(i)=='val'])} |")
    state("D11 科技離高位 25% 內", lambda i: tw25[i], [("< 30%", lambda x: x < 30), ("30–50%", lambda x: 30 <= x < 50), (">= 50%", lambda x: x >= 50)])
    for k in ratios:
        state(f"E15 {k}", lambda i, k=k: ratios[k][i] / r50[k][i] - 1 if r50[k][i] else None, [("高過 SMA50", lambda x: x > 0), ("低過 SMA50", lambda x: x <= 0)])
    yrs = sorted({days[i].year for i in rng})
    print("\n逐年：弱市日、比率高過 SMA50 時 40 日後 QQQ 高過當日（日數）")
    print("| 比率 | " + " | ".join(map(str, yrs)) + " |\n|---|" + "---|" * len(yrs))
    for k in ratios:
        cells = []
        for y in yrs:
            a = [i for i in rng if weak[i] and days[i].year == y and ratios[k][i] > r50[k][i]]
            cells.append(f"{sum(f40(i) > 0 for i in a)/len(a)*100:.0f}% ({len(a)})" if a else "-")
        print(f"| {k} | " + " | ".join(cells) + " |")
    i = n - 1
    print(f"\n最新 {days[i]}：創 52 週新低 {lo52[i]:.1f}%（10 日最高 {max(x for x in lo52[i-10:i+1] if x is not None):.1f}%），企 SMA50 上 {ab50[i]:.0f}%，企 SMA10 上 {ab10[i]:.0f}%，"
          f"VIX {S['VIX'][i]:.1f} / VIX3M {S['VIX3M'][i]:.1f}，科技離高位 25% 內 {tw25[i]:.0f}%，科技淨新高 {tnh[i]}；"
          + "；".join(f"{k} {'高過' if ratios[k][i] > r50[k][i] else '低過'} SMA50" for k in ratios))


if __name__ == "__main__":
    main(*sys.argv[1:])
