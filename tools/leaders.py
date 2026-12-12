import json, os, re, sys, datetime
# 前領導股觀察區 (2026-12-12, the user's request). Tracks how the leaders at QQQ's latest 252-day closing high hold up afterwards.
# usage:
#   python3 tools/leaders.py fetchlist                      -> prints NASDAQ:QQQ and the list's symbols, one per line (fetch each with count 260)
#   python3 tools/leaders.py build <ohlcv dir> <prev data.json> <QQQ lastClosedT> <out.json>
# The list lives in history/leaders.json. Whenever QQQ's last closed bar is a new 252-day closing high, the list is replaced:
# the 15 tech-related names (sector 資訊科技 or 通訊服務) of the previous day's Panel Filter with the highest perf20,
# and history/leaders.json is rewritten (the routine commits it). The first list (QQQ high 2026-10-06, before the daily
# records began) was picked from TradingView closes: among about 140 tech stocks, the 15 with the best 63-day return on 2026-10-06
# that were within 10% of their own 52-week high and above their SMA50.
# Per name (last closed bar): d52h = % from its own 252-day closing high; vsPeak = % change since QQQ's high day;
# above EMA21 / SMA50 / SMA200; rsHigh = close / QQQ at a 50-day high; status 企穩 (above SMA50 and within 15% of its high),
# 失守 (below SMA200 or more than 30% off its high), else 受壓.
# Backtest note (backtests/2026-12-12-group-sync.md round 2): how many leaders hold up did not predict QQQ's next 40 days,
# so the page describes, it does not forecast.
STATE = os.environ.get("LEADERS_STATE") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "history", "leaders.json")
TECH_SECTORS = {"資訊科技", "通訊服務"}
N = 15


def safe(s): return re.sub(r"[^A-Za-z0-9.]", "_", s)
def day(t): return datetime.datetime.fromtimestamp(t + 7200, datetime.timezone.utc).strftime("%Y-%m-%d")


def bars(folder, sym, last):
    f = os.path.join(folder, safe(sym) + "__260.json")
    if not os.path.exists(f): return None
    j = json.load(open(f, encoding="utf-8"))
    b = j.get("bars", j)
    if isinstance(b, list):
        b = {k: [x[k] for x in b] for k in ("t", "c")}
    return [(day(t), c) for t, c in zip(b["t"], b["c"]) if c is not None and day(t) <= last]


def ema(x, n):
    k, e = 2 / (n + 1), None
    for v in x: e = v if e is None else v * k + e * (1 - k)
    return e


def main():
    st = json.load(open(STATE, encoding="utf-8"))
    if sys.argv[1] == "fetchlist":
        print("NASDAQ:QQQ")
        for s in st["list"]: print(s)
        return
    folder, prev, last_t, out = sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5]
    last = day(last_t)
    q = bars(folder, "NASDAQ:QQQ", last)
    if not q or q[-1][0] != last or len(q) < 252: sys.exit("leaders: QQQ bars missing or stale")
    qd = dict(q); qc = [c for _, c in q]
    changed = False
    if qc[-1] >= max(qc[-252:]) and last > st["peak"]:
        try:
            items = json.load(open(prev, encoding="utf-8"))["filter"]["items"]
            pick = sorted([x for x in items if x.get("sector") in TECH_SECTORS and x.get("perf20") is not None], key=lambda x: -x["perf20"])[:N]
        except Exception as ex:
            pick = []; print("leaders: cannot read previous Panel Filter:", ex)
        if pick:
            st = {"peak": last, "qqqPeak": round(qc[-1], 2), "list": [x["s"] for x in pick],
                  "how": "QQQ " + last + " 創 252 日收市新高：前一日 Panel Filter 入面資訊科技／通訊服務、20 日表現最好嘅 " + str(len(pick)) + " 隻"}
            json.dump(st, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1); changed = True
    rows = []
    for s in st["list"]:
        b = bars(folder, s, last)
        if not b or b[-1][0] != last or len(b) < 200:
            rows.append({"s": s, "missing": True}); continue
        c = [x for _, x in b]; dates = [d for d, _ in b]
        hi = max(c[-252:]); s50 = sum(c[-50:]) / 50; s200 = sum(c[-200:]) / 200; e21 = ema(c, 21)
        pk = dict(b).get(st["peak"])
        rs = [x / qd[d] for d, x in b[-50:] if d in qd]
        d52h = (c[-1] / hi - 1) * 100
        status = "企穩" if c[-1] > s50 and d52h > -15 else "失守" if c[-1] < s200 or d52h < -30 else "受壓"
        rows.append({"s": s, "close": round(c[-1], 4), "d52h": round(d52h, 2), "vsPeak": None if pk is None else round((c[-1] / pk - 1) * 100, 2),
                     "e21": c[-1] > e21, "s50": c[-1] > s50, "s200": c[-1] > s200, "rsHigh": len(rs) == 50 and rs[-1] >= max(rs), "status": status})
    ok = [r for r in rows if not r.get("missing")]
    qdd = (qc[-1] / st["qqqPeak"] - 1) * 100
    res = {"asOf": last, "peak": st["peak"], "qqqPeak": st["qqqPeak"], "qqqVsPeak": round(qdd, 2), "how": st.get("how"), "newList": changed,
           "n": len(ok), "hold": sum(r["status"] == "企穩" for r in ok), "lost": sum(r["status"] == "失守" for r in ok),
           "s50": sum(r["s50"] for r in ok), "beatQqq": sum(r["vsPeak"] is not None and r["vsPeak"] > qdd for r in ok),
           "rows": sorted(ok, key=lambda r: -r["d52h"]) + [r for r in rows if r.get("missing")]}
    json.dump(res, open(out, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("leaders", last, "peak", st["peak"], "n", res["n"], "hold", res["hold"], "lost", res["lost"], "newList", changed)


if __name__ == "__main__":
    main()
