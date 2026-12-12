"""前任龍頭（跌出榜）訊號回測，2026-12-12。

用戶要求：保留近 30 日跌出榜、曾連榜 >= 10 日嘅前任龍頭；
  反抽到 EMA21 遇阻 = 跌勢未完；急跌（「壞消息」）唔破底再企返 EMA21 = 築底先兆。
名單 = CHURN PIT 逐日重建嘅 Panel filter（churn_bt.load，744 隻，有倖存者偏差）；只有收市價，所以：
  候選：今日唔喺名單、最後喺名單係 30 個交易日內、跌出前嗰段連續在榜 >= 10 日。
  底 = 跌出之後最低收市。
  遇阻：跌出後從未收上 EMA21，曾經低過 EMA21 5% 或以上；昨日收市喺 EMA21 下 2% 以內，今日收低過昨日。
  急跌日：單日跌幅 >= 前 20 日平均每日波幅 x 2.5（收市計），而收市仲高過之前個底。
  築底：急跌日之後 10 日內收返 EMA21 上（第一日）。
  對照：同一批候選所有「收返 EMA21 上」嘅第一日（唔理有冇急跌）；同埋所有候選日。
結果：之後 20 日跑贏 QQQ 幾多、20 日內收市跌穿個底嘅機會。揀 2018–21，驗證 2022 至今，逐年列。

用法：py -I exlead_bt.py <tool-results 資料夾> <QQQ ohlcv 檔>
"""
import json, os, sys, statistics as st, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from churn_bt import load  # noqa: E402

SPLIT = dt.date(2022, 1, 1)


def ema(xs, n=21):
    k = 2 / (n + 1); out = []; e = None
    for x in xs:
        e = x if e is None else e + k * (x - e); out.append(e)
    return out


def main(folder, fq):
    uni = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "churn_universe.json"), encoding="utf-8"))
    q, qd, mem, close, _ = load(folder, fq, uni)
    days = [d for d in qd if d >= dt.date(2017, 6, 1)]
    ev = {"cand": [], "res": [], "rec": [], "base": []}
    for s in mem:
        m, c = mem[s], close[s]
        ds = [d for d in days if d in c]
        if len(ds) < 60:
            continue
        cl = [c[d] for d in ds]; e21 = ema(cl); inl = [m.get(d, 0) == 1 for d in ds]
        absch = [0] + [abs(cl[i] / cl[i - 1] - 1) for i in range(1, len(cl))]
        run = 0; drop = None; streak = 0; low = None; below5 = False; reclaimed = False; crash = None; recDone = False
        for i, d in enumerate(ds):
            if inl[i]:
                run += 1; drop = None; continue
            if run:  # first day off the list
                if run >= 10:
                    drop = i; streak = run; low = cl[i]; below5 = False; reclaimed = False; crash = None; recDone = False
                run = 0
            if drop is None or i - drop >= 30 or d < dt.date(2018, 1, 2):
                if drop is not None and i - drop >= 30:
                    drop = None
                continue
            # forward outcome
            if i + 20 >= len(ds) or ds[i + 20] not in q or d not in q:
                low = min(low, cl[i]); continue
            r = cl[i + 20] / cl[i] - 1 - (q[ds[i + 20]] / q[d] - 1)
            prevlow = low
            brk = min(cl[i + 1:i + 21]) < min(prevlow, cl[i])
            o = dict(d=d, ex=r, brk=brk)
            if i > drop:
                ev["cand"].append(o)
            # 遇阻
            if cl[i] < e21[i] * 0.95:
                below5 = True
            if cl[i] > e21[i]:
                if not reclaimed and i > drop:
                    ev["rec"].append(o)
                    if crash is not None and i - crash <= 10 and not recDone:
                        ev["base"].append(o); recDone = True
                reclaimed = True
            elif (not reclaimed and below5 and i > drop + 1 and e21[i - 1] * 0.98 <= cl[i - 1] < e21[i - 1] and cl[i] < cl[i - 1]):
                ev["res"].append(o)
            # 急跌
            if i >= 21:
                avg = st.mean(absch[i - 20:i])
                if cl[i] / cl[i - 1] - 1 <= -2.5 * avg and cl[i] > prevlow and i > drop + 2:
                    crash = i
                    if cl[i] <= e21[i]:
                        reclaimed = False  # 重新計「收返 EMA21」
            low = min(low, cl[i])
    lab = {"cand": "所有候選日", "res": "反抽 EMA21 遇阻", "rec": "收返 EMA21（對照）", "base": "急跌唔破底 + 收返 EMA21"}
    yrs = sorted({o["d"].year for o in ev["cand"]})

    def cell(g):
        if len(g) < 8:
            return f"- ({len(g)})"
        return f"{st.mean(x['ex'] for x in g)*100:+.1f}% / 破底 {sum(x['brk'] for x in g)/len(g)*100:.0f}% ({len(g)})"
    print("| 訊號 | 2018–21 | 2022 至今 |\n|---|---|---|")
    for k in ev:
        print(f"| {lab[k]} | {cell([o for o in ev[k] if o['d'] < SPLIT])} | {cell([o for o in ev[k] if o['d'] >= SPLIT])} |")
    print("\n逐年（20 日跑贏 QQQ / 20 日內跌穿底機會 (次數)）\n| 訊號 | " + " | ".join(map(str, yrs)) + " |\n|---|" + "---|" * len(yrs))
    for k in ev:
        print(f"| {lab[k]} | " + " | ".join(cell([o for o in ev[k] if o['d'].year == y]) for y in yrs) + " |")


if __name__ == "__main__":
    main(*sys.argv[1:])
