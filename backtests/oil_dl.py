# dates = UTC + 6h: futures, FX and DXY bars are stamped at local midnight, so the exchange offset put summer bars one day early
import urllib.request, json, datetime, sys, urllib.parse, time
# 2026-12-22: daily closes for the oil test (Yahoo, adjusted). usage: oil_dl.py <out.json>
out = sys.argv[1]
SY = ["USO","CL=F","BZ=F","XLE","XOP","OIH","JETS","TIP","IEF","DBC","^OVX","RB=F","HO=F","FXC","CADUSD=X","NOKUSD=X","XLI","IYT"]
S = {}
for k in SY:
    u = "https://query1.finance.yahoo.com/v8/finance/chart/%s?period1=1420070400&period2=1798000000&interval=1d" % urllib.parse.quote(k)
    try:
        j = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=60))["chart"]["result"][0]
        c = j["indicators"].get("adjclose", [{}])[0].get("adjclose") or j["indicators"]["quote"][0]["close"]
        off = j["meta"].get("gmtoffset", 0)
        S[k] = {datetime.datetime.fromtimestamp(t + 21600, datetime.timezone.utc).strftime("%Y-%m-%d"): x for t, x in zip(j["timestamp"], c) if x and x > 0}
        print(k, len(S[k]), min(S[k]), max(S[k]))
    except Exception as e: print(k, "FAIL", e)
    time.sleep(.4)
json.dump(S, open(out, "w"))
