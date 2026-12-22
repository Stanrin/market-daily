import urllib.request, json, datetime, sys, urllib.parse, time
# 2026-12-22: daily OHLCV (Yahoo, split-adjusted, no dividend adjustment, like TradingView) for the Mega 8 score check. usage: mega8_dl.py <out.json>
S = {}
for k in "AAPL MSFT NVDA AMZN META GOOG TSLA CSCO INTC ORCL QCOM IBM ^NDX".split():
    u = "https://query1.finance.yahoo.com/v8/finance/chart/%s?period1=1136073600&period2=1798000000&interval=1d" % urllib.parse.quote(k)
    j = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=60))["chart"]["result"][0]
    q = j["indicators"]["quote"][0]
    S[k.strip("^")] = [[datetime.datetime.fromtimestamp(t + 21600, datetime.timezone.utc).strftime("%Y-%m-%d"), h, l, c, v] for t, h, l, c, v in zip(j["timestamp"], q["high"], q["low"], q["close"], q["volume"]) if h and l and c and v is not None]
    print(k, len(S[k.strip("^")]), S[k.strip("^")][0][0], S[k.strip("^")][-1][0]); time.sleep(.4)
json.dump(S, open(sys.argv[1], "w"))
