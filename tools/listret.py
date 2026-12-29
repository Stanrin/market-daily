"""強勢股中位數（用戶 2026-12-29）：每日用前一個交易日收市嘅強勢股名單，取嗰批股當日升跌嘅中位數。網頁「先估後睇」將逐日連乘，同 NDX 並列。
The list is the one saved on that day (records/<day>.json), so a later change of the rules never rewrites the past; without that file, data.json history.
usage (repo root, after data.json, chart files and history/filter_days.json are written): python3 tools/listret.py
history/list_ret.json = {"note": ..., "d": {day: [the list day before it, median % change, names counted, names without data]}}
A name that dropped off the list today still counts today (it was on the list at the last close); its chart file is kept as one of the LAST WEEK NAMES.
Same day again: that day is replaced. An empty list the day before = 0 change. Half or more of the names without data: nothing is written."""
import datetime, json, re, statistics, sys
P = "history/list_ret.json"; J = lambda p: json.load(open(p, encoding="utf-8"))
day = lambda t: datetime.datetime.fromtimestamp((t / 1000 if t > 1e11 else t) - 5 * 3600, datetime.timezone.utc).date().isoformat()
def closes(s):
    try: c = J("charts/" + re.sub(r"[^A-Za-z0-9.]", "_", s) + ".json"); return {day(t): v for t, v in zip(c["t"], c["c"]) if v}
    except (OSError, ValueError, KeyError): return {}
def main():
    d = J("data.json"); td = d["tradingDate"]; h = {x["date"]: x["symbols"] for x in d.get("history") or [] if x.get("date") and isinstance(x.get("symbols"), list)}
    if td not in h: sys.exit(f"LISTRET ERROR: data.json history has no {td}")
    p = max((k for k in h if k < td), default=None)
    if not p: sys.exit("LISTRET ERROR: no list day before " + td)
    try: l = J(f"records/{p}.json")["filter"]
    except (OSError, ValueError, KeyError): l = h[p]
    r = []
    for s in l:
        c = closes(s)
        if c.get(p) and c.get(td): r.append((c[td] / c[p] - 1) * 100)
    miss = len(l) - len(r)
    if l and 2 * miss >= len(l): sys.exit(f"LISTRET ERROR: {miss} of {len(l)} names of {p} have no close for {p} and {td}")
    try: o = J(P)
    except OSError: o = {}
    if not isinstance(o.get("d"), dict): o = {"note": "day: [list day before, median % change that day of the names on that list, names counted, names without data]; tools/listret.py", "d": {}}
    o["d"][td] = [p, round(statistics.median(r), 3) if r else 0, len(r), miss]; o["d"] = dict(sorted(o["d"].items()))
    with open(P, "w", encoding="utf-8", newline="") as f: json.dump(o, f, ensure_ascii=False, separators=(",", ":"))
    print("LISTRET done", td, *o["d"][td], "days", len(o["d"]))
if __name__ == "__main__": main()