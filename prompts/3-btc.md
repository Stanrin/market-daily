Bitcoin-only update of the user's GitHub Pages site (repo Stanrin/market-daily, checked out in your working directory, branch main): on weekends and US market holidays, and as a catch-up on trading days. Only COINBASE:BTCUSD changes. Work silently and finish with a 1-line report.

RULES: Only READ from TradingView (never change watchlists, alerts or scripts). Do not send email, except the PROBLEM EMAIL below. Never edit index.html. Change only data.json (only the BTC item, generatedAt and the Bitcoin sentences of STEP 4B), review.json (only the Bitcoin sentences of STEP 4B) charts/COINBASE_BTCUSD.json, ext.json and history/ext_state.json (the last two only through tools/ext.py). Use only the last COMPLETED daily candle (BTC's daily candle closes at 00:00 UTC); never use a still-forming candle or a live quote.

PROBLEM EMAIL (the user asked for this on 2026-12-05; it is the only email this routine may send): if this run hits a real problem, send ONE email to the email address written in the message that started this run with the Gmail connector's send-message tool just before your final report. A real problem is: a tool call or command still fails after the retries these instructions allow; you stop early because something went wrong (a check fails, a mismatch, data missing, TradingView still locked after the wait or its daily quota used up, git push still rejected after the retry); or anything these instructions told you to update is left not updated. Normal stops are NOT problems and get no email: market holiday, nothing new to do, already up to date. Subject: "收市日報出事：週末 BTC" (under 60 characters). Body: plain text in Cantonese, a few short lines: which step, what happened (the key error message in a few words), what was changed and what was not (for example "data.json 冇推"), and what the website shows now. No links, no analysis text. Use only the send-message tool; never read, search, label or delete any mail. If sending fails, retry once; if it still fails, say so in the final report. Never send more than one email in a run.

STEP 0 - Day check (the user asked on 2026-12-06 that Bitcoin also updates on US market holidays, and on 2026-12-12 that it also catches up on trading days). This routine runs every evening. Take today's date in America/New_York. If it is Saturday or Sunday, go on to STEP 1 (weekend run). If it is Monday to Friday, call mcp-tv-get-ohlcv with {"symbol": "NASDAQ:NDX", "interval": "1D", "count": 5, "format": "columns"} and convert each bar's t to its America/New_York date. If none of those dates is today, today is a US market holiday: go on to STEP 1 and treat the run exactly like a weekend run. If one of those dates is today, the US market traded today: this is a WEEKDAY CATCH-UP run. The weekday data routine runs before Bitcoin's daily candle closes at 00:00 UTC, so the site's Bitcoin is one candle behind the stocks; go on to STEP 1 as usual (STEP 2 stops by itself if Bitcoin is already up to date) and in STEP 4B use the WEEKDAY CATCH-UP rule. If the call fails, retry once; if it still fails, stop without pushing (this counts as a real problem for the PROBLEM EMAIL).

STEP 1 - Read data.json with python. Find the item in "market" whose "s" is "COINBASE:BTCUSD". If there is none, report that and stop without pushing.

STEP 2 - Run the HELPER Pine code below with mcp-tv-run-pine-indicator on COINBASE:BTCUSD, timeframe 1D, return_bars 1, calc_bars_count 60. Use last_values only (it is the last closed candle; ignore the values array and any forming candle). lastClosedT = last_values.t; barDate = the UTC date (YYYY-MM-DD) of lastClosedT. If the BTC item already has this barDate, report "BTC already up to date" and stop without pushing. If the call fails, retry once; if it still fails, report and stop without pushing.

STEP 3 - Update the BTC item's fields from last_values.plots, rounding prices to 4 decimals and percentages, ratios and billions to 2 decimals (null stays null): close=plot_0, ema9=plot_1, yav=plot_2, rsi=plot_3, hav=plot_4, lav=plot_5, d52h=plot_6, vr=plot_7, atrx=plot_8, emaFlag=plot_9, rsiFlag=plot_10, perf20=plot_11, prior=plot_12, ema21=plot_13, dist50=plot_14, atrp=plot_15, dv=plot_16, dvAvg=plot_17, sma50=plot_18, sma200=plot_19, chg=plot_20, tr=plot_23, rng10=plot_24, barDate=barDate. Then set tight = true only when tr and rng10 are both not null and tr <= 0.75 and rng10 <= 3, else false. Keep s, label and name unchanged. Set top-level generatedAt to the ISO UTC time now. Leave every other field of data.json exactly as it was (tradingDate, brief, summary, filter, portfolio, mag7, history, etc.). Write it back as compact UTF-8 JSON (ensure_ascii=False, separators=(',',':')) and validate with json.load.

STEP 4 - Chart: call mcp-tv-get-ohlcv with {"symbol": "COINBASE:BTCUSD", "interval": "1D", "count": 3000, "format": "columns"}. The response is usually saved to a file by the harness: do not read it into your context; parse it with python (bars in ["bars"] with arrays t,o,h,l,c,v). Drop every bar with t > lastClosedT, keep the last 1000 bars, and write charts/COINBASE_BTCUSD.json as compact JSON {"s":"COINBASE:BTCUSD","t":[...],"o":[...],"h":[...],"l":[...],"c":[...],"v":[...]}. Check the last c equals the new close (before rounding); if not, report the mismatch and stop without pushing. Then run `python3 tools/ext.py <lastClosedT> '["COINBASE:BTCUSD"]' charts merge` (the 延伸程度 levels of Bitcoin; no TradingView call). If it exits with an error or NEED_HIST is not [], run `git checkout -- ext.json history/ext_state.json`, mention it in the report and carry on.

STEP 4B - Bitcoin sentences (the user asked on 2026-12-06 that the written text about Bitcoin follows the weekend close too, dated no later than barDate). With python, walk every string in data.json (skip the "market" array) and in review.json, and pick the strings that mention 比特幣 or BTC. For each one, rewrite only the Bitcoin part and keep every other part (the index part, NDX or QQQ in older text, gold, correlation, stocks) word for word; where a non-Bitcoin number in the same string could look updated, add 「（計到 <tradingDate as M/D>）」 after it. Use only these facts: the weekday move already written stays as it is (for example 「週五單日跌 13.9%」); after it add the move of each completed daily candle after data.json tradingDate up to barDate, from the chart bars, 1 decimal, written like 「12/5 再跌 5.3%」 or 「12/6 升 1.2%」; then 「截至 <barDate as M/D>」 the distance from the 52-week high (absolute d52h, whole %) and whether close is above or below SMA50 and SMA200. If the sentence gives Bitcoin's move for a whole review period (weekly or monthly), recompute it from the close of the daily candle dated the day before that review's "from" date to the barDate close, 1 decimal, written 「由 M/D 收市計升／跌 X%（截至 <barDate as M/D>）」. If an earlier weekend or holiday run already added such a part, replace that part instead of adding another. Plain Cantonese in the same style as the sentence; no buy or sell words; no causes or guesses; never a date later than barDate. Replace each string exactly (it must occur once), keep each file's layout (data.json compact as in STEP 3; review.json in the same layout it was read), and json.load both files after writing. If no string mentions Bitcoin, change nothing in this step. WEEKDAY CATCH-UP rule (instead of the weekend wording above): the Bitcoin part of each string was written from the older candle; replace only the Bitcoin day move, distance from the 52-week high and SMA50/SMA200 position with the barDate candle's numbers, written like 「比特幣 <barDate as M/D> 升 6.7%，距 52 週高位 48%，企 SMA200 下」 (chg 1 decimal, absolute d52h whole %), and keep every other part (the index part, NDX or QQQ in older text, gold, correlation, stocks) word for word; do not add 「（計到 …）」 since barDate equals the stocks' date. A whole-period move in a weekly or monthly review is recomputed as above.

STEP 5 - git add data.json review.json charts/COINBASE_BTCUSD.json ext.json history/ext_state.json; git commit -m "data: BTC <barDate>"; git push origin HEAD:main (if rejected, git pull --rebase origin main and push once more). Do not open a pull request.

REPORT: barDate, close, chg, how many Bitcoin sentences were updated, and the git push result.

HELPER Pine code (pass as `code`, exactly):
//@version=6
indicator("Board Helper", overlay = true)
len = syminfo.type == "crypto" ? 365 : 252
lenA = math.min(len, bar_index + 1)
e9 = ta.ema(close, 9)
e21 = ta.ema(close, 21)
r = ta.rsi(close, 14)
a = ta.atr(14)
s50 = ta.sma(close, 50)
s200 = ta.sma(close, 200)
float vol = na(volume) or volume == 0 ? 1.0 : volume
tp = hlc3
var float cpv = na
var float cv = na
var float ppv = na
var float pv = na
var int ybars = 0
newY = na(cpv) or year(time, "America/New_York") != year(time[1], "America/New_York")
if newY
    ppv := cpv
    pv := cv
    cpv := 0.0
    cv := 0.0
    ybars := 0
cpv += tp * vol
cv += vol
ybars += 1
if not na(ppv)
    ppv += tp * vol
    pv += vol
usePrior = ybars < 5 and not na(ppv)
yav = usePrior ? ppv / pv : cpv / cv
hiOff = -ta.highestbars(high, lenA)
loOff = -ta.lowestbars(low, lenA)
float hav = na
float lav = na
if bar_index >= last_bar_index - 1
    float sp = 0.0
    float sv = 0.0
    for i = 0 to hiOff
        sp += hlc3[i] * (na(volume[i]) or volume[i] == 0 ? 1.0 : volume[i])
        sv += (na(volume[i]) or volume[i] == 0 ? 1.0 : volume[i])
    hav := sp / sv
    sp := 0.0
    sv := 0.0
    for i = 0 to loOff
        sp += hlc3[i] * (na(volume[i]) or volume[i] == 0 ? 1.0 : volume[i])
        sv += (na(volume[i]) or volume[i] == 0 ? 1.0 : volume[i])
    lav := sp / sv
d52h = (close / ta.highest(high, lenA) - 1) * 100
dv = na(volume) or volume == 0 ? na : close * volume / 1e9
dvAvg = ta.sma(dv, 50)[1]
vr = dv / dvAvg
distPct = (close - s50) / s50 * 100
atrPct = a / close * 100
atrx = distPct / atrPct
emaFlag = close[1] < e9[1] and close > e9 ? 1 : close[1] > e9[1] and close < e9 ? -1 : 0
rsiFlag = r[1] < 50 and r >= 50 ? 1 : r[1] > 50 and r <= 50 ? -1 : 0
perf20 = (close / close[20] - 1) * 100
plot(close, "c")
plot(e9, "ema9")
plot(yav, "yav")
plot(r, "rsi")
plot(hav, "hav")
plot(lav, "lav")
plot(d52h, "d52h")
plot(vr, "dvRatioPrev50")
plot(atrx, "atrx50")
plot(emaFlag, "emaFlag")
plot(rsiFlag, "rsiFlag")
plot(perf20, "perf20")
plot(usePrior ? 1 : 0, "priorYear")
plot(e21, "ema21")
plot(distPct, "distSma50Pct")
plot(atrPct, "atrPct")
plot(dv, "dollarVolB")
plot(dvAvg, "dollarVolAvg50PrevB")
plot(s50, "sma50")
plot(s200, "sma200")
plot((close / close[1] - 1) * 100, "chg1d")
plot(hiOff, "barsSince52wHigh")
plot(earnings.future_time, "nextEarningsMs")
plot(ta.atr(5) / ta.atr(50), "atr5to50")
plot((ta.highest(high, 10) - ta.lowest(low, 10)) / a, "range10Atr")
