"""前任龍頭訊號參數掃描，2026-12-12（用戶要求：參數要由回測決定）。

同 exlead_bt.py 一樣嘅名單同結果（CHURN PIT 重建 Panel filter，只有收市價），逐個參數組合計：
  候選：連榜 S 日或以上之後跌出，跌出後 W 個交易日內。
  EMA 長度 n。
  遇阻：跌出後未收上 EMA、曾低過 EMA depth%；昨日收市喺 EMA 下 tol% 以內，今日收低過昨日。
        目標 = 「跌勢未完」：之後 20 日跌穿底機會要高過同期候選日、跑輸 QQQ。
  築底：急跌日（單日跌 >= 前 20 日平均每日波幅 x K，收市唔破之前個底）之後 R 日內收返 EMA 上。
        目標 = 「築底先兆」：跌穿底機會要低過候選日、跑贏 QQQ。
揀 2018–21，驗證 2022 至今；樣本少過 15 次唔計。

用法：py -I exlead_sweep.py <tool-results 資料夾> <QQQ ohlcv 檔>
"""
import json, os, sys, statistics as st, datetime as dt, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from churn_bt import load  # noqa: E402

SPLIT = dt.date(2022, 1, 1)
MIN = 15


def ema(xs, n):
    k = 2 / (n + 1); out = []; e = None
    for x in xs:
        e = x if e is None else e + k * (x - e); out.append(e)
    return out


def prep(q, qd, mem, close):
    days = [d for d in qd if d >= dt.date(2017, 6, 1)]
    P = []
    for s in mem:
        m, c = mem[s], close[s]
        ds = [d for d in days if d in c]
        if len(ds) < 60:
            continue
        cl = [c[d] for d in ds]
        absch = [0] + [abs(cl[i] / cl[i - 1] - 1) for i in range(1, len(cl))]
        avg = [None] * len(cl)
        for i in range(21, len(cl)):
            avg[i] = sum(absch[i - 20:i]) / 20
        ex = [None] * len(cl); fmin = [None] * len(cl)
        for i in range(len(cl) - 20):
            if ds[i] in q and ds[i + 20] in q:
                ex[i] = cl[i + 20] / cl[i] - 1 - (q[ds[i + 20]] / q[ds[i]] - 1)
                fmin[i] = min(cl[i + 1:i + 21])
        P.append(dict(ds=ds, cl=cl, inl=[m.get(d, 0) == 1 for d in ds], avg=avg, ex=ex, fmin=fmin,
                      e={n: ema(cl, n) for n in (10, 21, 50)}))
    return P


WIN = {}


def windows(P, S, W):
    # per stock: list of (drop index, end index) = days off the list after a streak >= S, until back on the list or W days
    if (S, W) not in WIN:
        out = []
        for p in P:
            inl = p["inl"]; ws = []; streak = 0
            for i in range(len(inl)):
                if inl[i]:
                    streak += 1; continue
                if streak >= S:
                    j = i
                    while j < len(inl) and j - i < W and not inl[j]:
                        j += 1
                    ws.append((i, j))
                streak = 0
            out.append(ws)
        WIN[(S, W)] = out
    return WIN[(S, W)]


def run(P, S, W, n, tol, depth, K, R):
    cand, res, bot = [], [], []
    for p, ws in zip(P, windows(P, S, W)):
        ds, cl, avg, ex, fmin, e = p["ds"], p["cl"], p["avg"], p["ex"], p["fmin"], p["e"][n]
        for drop, end in ws:
          low = cl[drop]; below = False; reclaimed = False; crash = None; done = False
          for i in range(drop, end):
            prevlow = low
            ok = ds[i] >= dt.date(2018, 1, 2) and ex[i] is not None and i > drop
            o = (ds[i], ex[i], fmin[i] < min(prevlow, cl[i])) if ok else None
            if o: cand.append(o)
            if cl[i] < e[i] * (1 - depth / 100):
                below = True
            if cl[i] > e[i]:
                if crash is not None and i - crash <= R and not done and o:
                    bot.append(o); done = True
                reclaimed = True
            elif not reclaimed and below and i > drop + 1 and e[i - 1] * (1 - tol / 100) <= cl[i - 1] < e[i - 1] and cl[i] < cl[i - 1] and o:
                res.append(o)
            if avg[i] and i > drop + 2 and cl[i] / cl[i - 1] - 1 <= -K * avg[i] and cl[i] > prevlow:
                crash = i; done = False
            low = min(low, cl[i])
    return cand, res, bot


def stats(g):
    if not g: return None
    return dict(n=len(g), ex=st.mean(x[1] for x in g) * 100, brk=sum(x[2] for x in g) / len(g) * 100)


def split(g):
    return stats([x for x in g if x[0] < SPLIT]), stats([x for x in g if x[0] >= SPLIT])


def fmt(s):
    return "-" if not s else f"{s['ex']:+.1f}% / 破底 {s['brk']:.0f}% ({s['n']})"


def main(folder, fq):
    uni = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "churn_universe.json"), encoding="utf-8"))
    q, qd, mem, close, _ = load(folder, fq, uni)
    P = prep(q, qd, mem, close)
    rows = []
    for S, W, n in itertools.product((5, 10, 15), (20, 30, 40), (10, 21, 50)):
        base = run(P, S, W, n, 2, 5, 2.5, 10)[0]
        bp, bv = split(base)
        for tol, depth in itertools.product((1, 2, 3), (3, 5, 8)):
            _, res, _ = run(P, S, W, n, tol, depth, 99, 0)
            a, b = split(res)
            rows.append(("res", (S, W, n, tol, depth), bp, bv, a, b))
        for K, R in itertools.product((2, 2.5, 3), (5, 10, 20)):
            _, _, bot = run(P, S, W, n, 2, 5, K, R)
            a, b = split(bot)
            rows.append(("bot", (S, W, n, K, R), bp, bv, a, b))
    json.dump([[r[0], r[1], r[2], r[3], r[4], r[5]] for r in rows], open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "exlead_sweep.json"), "w", encoding="utf-8"), ensure_ascii=False)
    for kind, title, sign in (("res", "遇阻（跌勢未完）：揀期 破底率 − 候選日 最高", 1), ("bot", "築底（築底先兆）：揀期 候選日 − 破底率 最高", -1)):
        g = [r for r in rows if r[0] == kind and r[4] and r[4]["n"] >= MIN]
        g.sort(key=lambda r: -sign * (r[4]["brk"] - r[2]["brk"]))
        print(f"\n## {title}（{len(g)} 組夠樣本）")
        print("| 參數 | 候選日 18–21 | 訊號 18–21 | 候選日 22– | 訊號 22– | 驗證期仲啱方向？ |\n|---|---|---|---|---|---|")
        for r in g[:12]:
            hold = r[5] and r[5]["n"] >= MIN and sign * (r[5]["brk"] - r[3]["brk"]) > 0 and sign * (r[3]["ex"] - r[5]["ex"]) > 0
            print(f"| {r[1]} | {fmt(r[2])} | {fmt(r[4])} | {fmt(r[3])} | {fmt(r[5])} | {'啱' if hold else '唔啱'} |")
        allv = [r for r in g if r[5] and r[5]["n"] >= MIN]
        good = [r for r in allv if sign * (r[5]["brk"] - r[3]["brk"]) > 0 and sign * (r[3]["ex"] - r[5]["ex"]) > 0]
        print(f"所有夠樣本組合入面，驗證期破底率同回報都啱方向：{len(good)}/{len(allv)}")


if __name__ == "__main__":
    main(*sys.argv[1:])
