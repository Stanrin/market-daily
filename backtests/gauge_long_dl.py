# dates = UTC + 6h: futures, FX and DXY bars are stamped at local midnight, so the exchange offset put summer bars one day early
import urllib.request, json, datetime, sys, urllib.parse, time
# 2026-12-22: long daily history for the gauge check (Yahoo, adjusted). usage: gauge_long_dl.py <out.json>
SY = {"HYG":"HYG","IEF":"IEF","CPER":"CPER","GLD":"GLD","HG":"HG=F","UUP":"UUP","MOVE":"^MOVE","VIX":"^VIX","VIX3M":"^VIX3M","XLY":"XLY","XLP":"XLP","SPHB":"SPHB","SPLV":"SPLV","IWM":"IWM","SPY":"SPY","RSP":"RSP","RSPT":"RSPT","SMH":"SMH","IGV":"IGV","XLV":"XLV","XLU":"XLU","NDX":"^NDX","SPX":"^GSPC"}
S = {}
for k, y in SY.items():
    u = "https://query1.finance.yahoo.com/v8/finance/chart/%s?period1=1136073600&period2=1798000000&interval=1d" % urllib.parse.quote(y)
    try:
        j = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=60))["chart"]["result"][0]
        c = j["indicators"].get("adjclose", [{}])[0].get("adjclose") or j["indicators"]["quote"][0]["close"]; off = j["meta"].get("gmtoffset", 0)
        S[k] = {datetime.datetime.fromtimestamp(t + 21600, datetime.timezone.utc).strftime("%Y-%m-%d"): x for t, x in zip(j["timestamp"], c) if x and x > 0}
        print(k, len(S[k]), min(S[k]), max(S[k]))
    except Exception as e: print(k, "FAIL", e)
    time.sleep(.4)
json.dump(S, open(sys.argv[1], "w"))
