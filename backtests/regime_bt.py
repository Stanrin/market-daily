"""調整定熊市（A）同倉位開關（B）回測，2026-12-12。

資料：regime_data/*.json（TradingView 日線，2016-06 至 2026-12-11）：QQQ、HYG、IEF、DXY、US10Y、QQQE（納指 100 等權）。
弱市日 = QQQ 收市低過 SMA50。

A：弱市日按以下條件分組，睇之後 QQQ：
  SMA200：QQQ 高過／低過 SMA200。
  SMA200 方向：今日 SMA200 對 20 日前，向上／向下。
  信貸：HYG÷IEF 高過／低過自己 SMA50。
  債息：US10Y 20 日變化 >= +0.25 個百分點（急升）／其他。
  美元：DXY 高過／低過自己 SMA50。
  參與度：QQQE÷QQQ 高過／低過自己 SMA50（等權跑贏 = 唔止大股撐）。
  深度：QQQ 離 252 日最高收市跌幅 < 10%／10–20%／>= 20%。
  結果：40 日後 QQQ 高過當日比例、40 日平均回報、之後 40 日內最大再跌幅平均。
B：倉位開關，今日收市有訊號，聽日先揸（冇偷睇）；冇訊號就持現金（回報 0）。
  同一直揸 QQQ 比：每年回報、最大跌幅、揸倉時間。
揀：2018–2021；驗證：2022 至今；逐年列。

用法：py -I regime_bt.py
"""
import json, os, statistics as st, datetime as dt

HERE = os.path.dirname(os.path.abspath(__file__))
SPLIT = dt.date(2022, 1, 1)


def series(name):
    j = json.load(open(os.path.join(HERE, "regime_data", name + ".json"), encoding="utf-8"))
    b = j["bars"]
    return {dt.datetime.fromtimestamp(t, dt.timezone.utc).date(): c for t, c in zip(b["t"], b["c"])}


def sma(x, k):
    return [st.mean(x[i - k + 1:i + 1]) if i >= k - 1 and None not in x[i - k + 1:i + 1] else None for i in range(len(x))]


def main():
    Q = series("QQQ"); days = sorted(Q); n = len(days); qc = [Q[d] for d in days]

    def align(m):
        out, last = [], None
        for d in days:
            last = m.get(d, last); out.append(last)
        return out
    hyg, ief, dxy, tny, qqe = (align(series(s)) for s in ("HYG", "IEF", "DXY", "US10Y", "QQQE"))
    s50, s200 = sma(qc, 50), sma(qc, 200)
    cr = [h / f for h, f in zip(hyg, ief)]; cr50 = sma(cr, 50)
    dx50 = sma(dxy, 50)
    ew = [e / q for e, q in zip(qqe, qc)]; ew50 = sma(ew, 50)
    start = days.index(min(d for d in days if d >= dt.date(2018, 1, 2)))
    F = {}
    for i in range(start, n):
        F[i] = {
            "SMA200": "高過" if qc[i] > s200[i] else "低過",
            "SMA200 方向": "向上" if s200[i] > s200[i - 20] else "向下",
            "信貸 HYG/IEF": "高過 SMA50" if cr[i] > cr50[i] else "低過 SMA50",
            "10 年債息 20 日": "急升 >= 0.25" if tny[i] - tny[i - 20] >= 0.25 else "其他",
            "美元 DXY": "高過 SMA50" if dxy[i] > dx50[i] else "低過 SMA50",
            "等權 QQQE/QQQ": "高過 SMA50" if ew[i] > ew50[i] else "低過 SMA50",
            "深度": (lambda dd: "< 10%" if dd < 10 else ("10–20%" if dd < 20 else ">= 20%"))((1 - qc[i] / max(qc[i - 251:i + 1])) * 100),
        }
    weak = [i for i in range(start, n - 40) if qc[i] < s50[i]]
    f40 = lambda i: qc[i + 40] / qc[i] - 1
    mdd = lambda i: min(qc[i + 1:i + 41]) / qc[i] - 1
    per = lambda i: "pick" if days[i] < SPLIT else "val"

    def cell(idx):
        if len(idx) < 10:
            return f"{len(idx)} | - | - | -"
        return f"{len(idx)} | {sum(f40(i) > 0 for i in idx)/len(idx)*100:.0f}% | {st.mean(f40(i) for i in idx)*100:+.1f}% | {st.mean(mdd(i) for i in idx)*100:.1f}%"

    print("# A：弱市日條件 vs 之後 QQQ\n| 條件 | 值 | 2018–21 日數 | 40 日升 | 40 日平均 | 40 日內再跌 | 2022 至今 日數 | 40 日升 | 40 日平均 | 40 日內再跌 |\n|---|---|---|---|---|---|---|---|---|---|")
    print(f"| 全部弱市日 | | {cell([i for i in weak if per(i)=='pick'])} | {cell([i for i in weak if per(i)=='val'])} |")
    for k in F[start]:
        for v in sorted({F[i][k] for i in weak}):
            a = [i for i in weak if F[i][k] == v]
            print(f"| {k} | {v} | {cell([i for i in a if per(i)=='pick'])} | {cell([i for i in a if per(i)=='val'])} |")
    yrs = sorted({days[i].year for i in weak})
    print("\n逐年：弱市日 40 日後 QQQ 高過當日（日數）")
    print("| 條件 | " + " | ".join(map(str, yrs)) + " |\n|---|" + "---|" * len(yrs))
    for k, v in (("SMA200", "高過"), ("SMA200", "低過"), ("SMA200 方向", "向下"), ("信貸 HYG/IEF", "低過 SMA50"), ("信貸 HYG/IEF", "高過 SMA50"), ("等權 QQQE/QQQ", "低過 SMA50"), ("10 年債息 20 日", "急升 >= 0.25")):
        cells = []
        for y in yrs:
            a = [i for i in weak if days[i].year == y and F[i][k] == v]
            cells.append(f"{sum(f40(i) > 0 for i in a)/len(a)*100:.0f}% ({len(a)})" if a else "-")
        print(f"| {k} {v} | " + " | ".join(cells) + " |")
    print("\n逐年：弱市日 SMA200 向下兼信貸低過 SMA50（熊市組合）")
    cells = []
    for y in yrs:
        a = [i for i in weak if days[i].year == y and F[i]["SMA200 方向"] == "向下" and F[i]["信貸 HYG/IEF"] == "低過 SMA50"]
        cells.append(f"{y}: {sum(f40(i) > 0 for i in a)/len(a)*100:.0f}% ({len(a)})" if a else f"{y}: -")
    print("；".join(cells))

    # B
    rules = {
        "一直揸 QQQ": lambda i: True,
        "QQQ 高過 SMA50": lambda i: qc[i] > s50[i],
        "QQQ 高過 SMA200": lambda i: qc[i] > s200[i],
        "唔係熊市（SMA200 向下兼低過 SMA200 先走）": lambda i: not (qc[i] < s200[i] and s200[i] < s200[i - 20]),
        "QQQ 高過 SMA50 或者信貸高過 SMA50": lambda i: qc[i] > s50[i] or cr[i] > cr50[i],
        "QQQ 高過 SMA50 或者 SMA200 向上": lambda i: qc[i] > s50[i] or s200[i] > s200[i - 20],
    }
    yrs = sorted({days[i].year for i in range(start, n)})
    print("\n# B：倉位開關（今日訊號，聽日揸）\n| 規則 | 期間 | 總回報 | 最大跌幅 | 揸倉時間 | 轉換次數 |\n|---|---|---|---|---|---|")
    yearly = {}
    for name, rule in rules.items():
        sig = {i: rule(i) for i in range(start - 1, n)}
        for key, lab, rng in (("pick", "2018–2021", [i for i in range(start, n) if days[i] < SPLIT]), ("val", "2022 至今", [i for i in range(start, n) if days[i] >= SPLIT])):
            eq, pk, dd, inn, sw = 1.0, 1.0, 0.0, 0, 0
            for i in rng:
                if sig[i - 1]:
                    eq *= qc[i] / qc[i - 1]; inn += 1
                if i > rng[0] and sig[i - 1] != sig[i - 2]:
                    sw += 1
                pk = max(pk, eq); dd = min(dd, eq / pk - 1)
            print(f"| {name} | {lab} | {(eq-1)*100:+.0f}% | {dd*100:.0f}% | {inn/len(rng)*100:.0f}% | {sw} |")
        yearly[name] = []
        for y in yrs:
            rng = [i for i in range(start, n) if days[i].year == y]
            eq, pk, dd = 1.0, 1.0, 0.0
            for i in rng:
                if sig[i - 1]:
                    eq *= qc[i] / qc[i - 1]
                pk = max(pk, eq); dd = min(dd, eq / pk - 1)
            yearly[name].append(f"{(eq-1)*100:+.0f}% / {dd*100:.0f}%")
    print("\n逐年（回報 / 年內最大跌幅）\n| 規則 | " + " | ".join(map(str, yrs)) + " |\n|---|" + "---|" * len(yrs))
    for name, v in yearly.items():
        print(f"| {name} | " + " | ".join(v) + " |")
    i = n - 1
    print(f"\n最新 {days[i]}：QQQ {qc[i]:.2f}，SMA50 {s50[i]:.2f}，SMA200 {s200[i]:.2f}；" + "；".join(f"{k} {v}" for k, v in F[i].items()))


if __name__ == "__main__":
    main()
