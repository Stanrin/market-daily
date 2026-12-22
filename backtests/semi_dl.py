"""Universe and prices for the Semi-Liquid leader test (2026-12-22): today's screener (30-day turnover >= US$120M, close >= 8)
plus churn_universe.json. Yahoo daily bars 2016-06 to 2026-12-21.  usage: py -I semi_dl.py <session transcript jsonl> <out dir>"""
import datetime, json, os, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
OUT = sys.argv[2]; os.makedirs(OUT, exist_ok=True); H = os.path.dirname(os.path.abspath(__file__))
def rows(x):
    if isinstance(x, dict):
        for v in x.values(): yield from rows(v)
    elif isinstance(x, list):
        for v in x: yield from rows(v)
    elif isinstance(x, str) and '"totalCount":796' in x and x.startswith('{"data"'): yield x
scr = []
for line in open(sys.argv[1], encoding="utf-8"):
    if "totalCount" in line and "796" in line:
        for t in rows(json.loads(line)): scr = [r["symbol"] for r in json.loads(t[t.index("{"):t.rindex("}") + 1])["data"]["rows"]]
U = json.load(open(H + r"\churn_universe.json", encoding="utf-8"))
S = ["INDEX:NDX"] + list(dict.fromkeys(U + scr)); print("screener", len(scr), "universe", len(S) - 1)
json.dump(S[1:], open(H + r"\semi_universe.json", "w"))
ny = lambda t: (datetime.datetime.fromtimestamp(t, datetime.timezone.utc) - datetime.timedelta(hours=5)).strftime("%Y-%m-%d")
def get(s):
    f = os.path.join(OUT, s.replace(":", "_") + ".json")
    if os.path.exists(f): return None
    tk = "^NDX" if s == "INDEX:NDX" else s.split(":")[1].replace(".", "-")
    u = f"https://query1.finance.yahoo.com/v8/finance/chart/{tk}?period1=1464739200&period2={int(time.time())}&interval=1d"
    for k in range(4):
        try:
            j = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30))["chart"]["result"][0]
            q = j["indicators"]["quote"][0]
            r = [[ny(t), *x] for t, *x in zip(j["timestamp"], q["open"], q["high"], q["low"], q["close"], q["volume"]) if None not in x and ny(t) <= "2026-12-21"]
            json.dump(r, open(f, "w"), separators=(",", ":")); time.sleep(0.6); return None
        except Exception: time.sleep(3 + 4 * k)
    return s
with ThreadPoolExecutor(4) as p: print("failed", [x for x in p.map(get, S) if x])
