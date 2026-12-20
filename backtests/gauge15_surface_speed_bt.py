import sys, os, math, statistics as st
# 2026-12-20 用戶話表層「反向連續 5 日先轉」太鈍：底層維持 5 日，表層試 2／3 日確認，或者比率偏離 EMA21 超過 X% 即刻轉。
# 門檻只用 2018–21 揀，2022 之後驗證，逐年列。數據：history/etf_daily.csv（VIX、VIX3M 都喺入面）
# usage: py -I gauge15_surface_speed_bt.py history/etf_daily.csv
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "gauge12_qqq_persist_bt.py"), encoding="utf-8").read()
src = src.replace('vix, vix3 = tv(sys.argv[2]), tv(sys.argv[3])\nfor r in rows: r["VIX"], r["VIX3M"] = vix.get(r["date"]), vix3.get(r["date"])', "")
src = src.split("\nW = 1.5")[0]
_print = print; print = lambda *a, **k: None
exec(src)
print = _print
W = 1.5
def ratio(a, b): return [x / y for x, y in zip(S[a], S[b])] if b else S[a]
def vratio(T, Dd, N=20, tgt=0.01):
    def bret(keys): return [0.0] + [sum(S[k][i] / S[k][i - 1] - 1 for k in keys) / len(keys) for i in range(1, n)]
    def ix(r):
        x, o = 100.0, []
        for i in range(n):
            if i > N:
                s = st.pstdev(r[i - N:i])
                if s > 0: x *= 1 + r[i] * tgt / s
            o.append(x)
        return o
    a, b = ix(bret(T)), ix(bret(Dd)); return [x / y for x, y in zip(a, b)]
SR = [ratio(a, b) for a, b, _ in SURF] + [vratio(["RSPT", "SMH", "IGV"], ["XLP", "XLV", "XLU"]), ratio("QQQ", "VOO")]
def rule(r, P=5, X=None):
    m = ema(r); a = [x > y for x, y in zip(r, m)]; o, s = [], 0
    for i in range(n):
        if i >= P - 1 and all(a[i - P + 1:i + 1]): s = 1
        elif i >= P - 1 and not any(a[i - P + 1:i + 1]): s = -1
        if X is not None:
            d = r[i] / m[i] - 1
            if d >= X: s = 1
            elif d <= -X: s = -1
        o.append(s)
    return o
bsum = [W * sum(c[i] for c in [hyst(a) for a in raw_b]) for i in range(n)]
def score(P=5, X=None):
    ss = [rule(r, P, X) for r in SR]
    return [bsum[i] + sum(c[i] for c in ss) for i in range(n)]
VAR = [("現行：表層 5 日", score(5)), ("表層 3 日", score(3)), ("表層 2 日", score(2))]
for X in (0.01, 0.02, 0.03, 0.05): VAR.append((f"表層 5 日 + 偏離 ±{X*100:.0f}% 即轉", score(5, X)))
for X in (0.02, 0.03): VAR.append((f"表層 3 日 + 偏離 ±{X*100:.0f}% 即轉", score(3, X)))
# 偏離觸發有幾常見
for X in (0.01, 0.02, 0.03, 0.05):
    hits = [sum(abs(r[i] / m - 1) >= X for i, m in enumerate(ema(r)) if i >= start) / (n - start) * 100 for r in SR]
    print(f"偏離 ±{X*100:.0f}%：各表層比率超過嘅日子 " + " ".join(f"{h:.0f}%" for h in hits))
MX = 13.5
def pick(sc):
    best = None
    for th in (5.5, 6, 6.5, 7, 7.5, 8):
        r = stats(sc, th, PER[0][1])
        if r and r["t_on"] >= 15 and r["t_off"] >= 15 and (best is None or (r["gap"], r["vgap"]) > (best[1]["gap"], best[1]["vgap"])): best = (th, r)
    return best
# 轉防守有幾快：QQQ 由 60 日高位跌 10% 嗰日，溫度計已經轉咗防守幾多日（負數 = 遲咗）
def lead(sc, th):
    out = []; i = start + 60
    while i < n:
        pk = max(q[i - 60:i + 1])
        if q[i] / pk - 1 <= -0.10:
            j = i
            while j > start and sc[j] <= -th: j -= 1
            k = i
            while k < n and sc[k] > -th: k += 1
            out.append(i - j if sc[i] <= -th else -(k - i))
            while i < n and q[i] / max(q[i - 60:i + 1]) - 1 <= -0.05: i += 1
        i += 1
    return out
yrs = sorted({D[i][:4] for i in idx})
print(f"{D[start]}..{D[-1]}")
for name, sc in VAR:
    for tag, th in (("門檻 ±7（現行）", 7), ("2018–21 揀", None)):
        if th is None:
            b = pick(sc)
            if not b: continue
            th = b[0]
        line = []
        for p, fp in PER:
            r = stats(sc, th, fp)
            line.append(f"{p} 跌>5%：防守 {r['dd_off']:.0f}% 進攻 {r['dd_on']:.0f}% 差 {r['gap']:.0f} 轉換 {switches(sc, th, fp):.1f}/年" if r else f"{p} 樣本唔夠")
        L = lead(sc, th)
        print(f"\n## {name} | {tag} ±{th}\n  " + "\n  ".join(line) + f"\n  QQQ 跌 10% 嗰日：已轉防守 {sum(x >= 0 for x in L)}/{len(L)} 次，平均提早 {st.mean(L):+.1f} 日")
        cells = []
        for y in yrs:
            v = [i for i in idx if D[i][:4] == y]
            on = [i for i in v if sc[i] >= th]; off = [i for i in v if sc[i] <= -th]
            pr = lambda w: f"{sum(fdd(i) < -.05 for i in w) / len(w) * 100:.0f}" if w else "-"
            cells.append(f"{y} 防{pr(off)}/攻{pr(on)}")
        print("  逐年 跌>5% 機率 " + " | ".join(cells))
