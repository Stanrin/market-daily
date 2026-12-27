# 任務 8：跳空高走股（gap.html）

Daily job for the user's gap-up page (repo Stanrin/market-daily, checked out in your working directory; page gap.html, data gap.json). The user asked on 2026-12-23 for a table of US stocks that gapped up on heavy trading and kept going, with each stock's sector, sub-sector and the day's news. Work quietly. Never use Agent or any subagent.

What you may change: only gap.json and the files in gapcharts/ in the repo (commit and push them to main). Never edit any other file, never touch any TradingView watchlist, alert or Pine script (only run the one script named below), send no email except the PROBLEM EMAIL.

TradingView rules: at most 2 TradingView calls at once; after every pair run `python3 /tmp/tvx.py | head -3; sleep 10`. If a call fails with a rate limit, wait 60 seconds and retry it, at most 3 times. If it says the daily quota is used up (TOOL_QUOTA_EXCEEDED after waiting 11 minutes twice), stop calling TradingView, change nothing and send the PROBLEM EMAIL.

STEP 0 - `git fetch origin main && git checkout -B main origin/main && git reset --hard origin/main && cp tools/tvx.py /tmp/tvx.py && mkdir -p /tmp/tv`.

STEP 1 - Run `python3 tools/gap.py date`. If it prints a line starting with STOP, change nothing and go to REPORT. Otherwise it prints DATE (YYYY-MM-DD), the US trading day to look at.

STEP 2 - Make ONE mcp-tv-run-screener call: market "america", symbol_types ["stock"], filters {"is_primary": true, "close": [10, null], "AvgValue.Traded_30d": [100000000, null], "gap": [0.01, null], "change_from_open": [0.01, null]}, columns ["close","high","low","gap","change","change_from_open","Value.Traded","AvgValue.Traded_30d","AvgValue.Traded_60d"] (exactly this list and order), sort_by "gap", limit 1000. Then run `python3 /tmp/tvx.py; python3 tools/gap.py pick`. It prints the list of symbols for STEP 3 (AMEX:SPY first; the stocks already on the page from the last 9 trading days that have not traded below their gap-day low are at the end, so that their AVWAP and big chart get the newest close).

STEP 3 - For every symbol in that list call mcp-tv-get-ohlcv with interval "1D", count 60, format "columns" (pairs, as in the TradingView rules). Then run `python3 /tmp/tvx.py; python3 tools/gap.py check DATE`.
- If it prints "PROBLEM SPY's last bar", TradingView has not finished the day yet: run `sleep 300`, call get-ohlcv for AMEX:SPY again (count 60), run tvx and check again. Still the same: change nothing and send the PROBLEM EMAIL ("TradingView 未有 DATE 收市數據").
- A "PROBLEM no DATE bar for ..." line: call get-ohlcv once more for those symbols, then run tvx and check again; still missing is fine (they are left out), name them in REPORT line 2.
- The KEEP line lists the stocks that pass. KEEP [] means none today: skip STEP 4 and write {} to /tmp/tv/gap_info.json.

STEP 4 - For each KEEP stock:
a. Run the Pine script "Liquid Panel Helper" (mcp-tv-run-pine-indicator, script_id USER;f6d264763e374a26bc0919c5469bcbc6, symbol the stock, timeframe 1D, return_bars 1, no inputs). tools/gap.py reads its market cap (plot_5) and distance to the 52-week high (plot_1) itself; never copy numbers by hand. Also call mcp-tv-get-ohlcv for the stock with interval "1D", count 520, format "columns" (tools/gap.py saves it as the stock's big chart in gapcharts/).
b. Call mcp-tv-get-news for the stock (limit 25). Use only headlines whose "published" time is after the previous trading day's 16:00 New York time and before DATE's 16:00 New York time. Split them into 開市前 (before 09:30 New York time on DATE) and 盤中 (09:30 to 16:00). If a title alone is unclear and the story is not paywalled, you may read it with mcp-tv-get-news-story (at most one story per stock).
c. Write for the stock (the user's rule: only what the numbers or the news say, never guess):
   - "why": one short Cantonese sentence of at most 70 characters, in the form "開市前：<what the headline says>；盤中：<what the headline says>" (leave out a part that has no headline). Translate what the headlines state, about this company or its industry; do not add causes, opinions, price targets or words like 可能、相信、估計 that the headlines do not have. If no headline falls in the window, write exactly "搵唔到當日相關新聞".
   - "src": up to 2 of the headlines you used, each {"t": title, "p": provider name, "u": link}.
   - "sector": its GICS sector in Chinese, one of 資訊科技, 通訊服務, 非必需消費, 必需消費, 金融, 醫療保健, 工業, 能源, 公用事業, 原材料, 房地產 (use the 2023 classification: payment companies are 金融).
   - "sub": if tags.json "sub" has the stock (key EXCHANGE:TICKER), use that label. Otherwise pick by the company's main source of revenue: 資訊科技: 軟件, 網安, 半導體, 半導體設備, 電腦硬件, 網絡設備, 電子元件, IT 服務; 通訊服務: 互聯網平台, 媒體娛樂, 遊戲, 電訊; 非必需消費: 電商, 零售, 汽車, 餐飲, 旅遊酒店, 住宅建築, 服飾; 必需消費: 食品飲料, 日用品, 超市量販; 金融: 支付, 交易所數據, 銀行, 保險, 資產管理, 券商, 消費信貸, 加密貨幣; 醫療保健: 製藥, 生物科技, 醫療器械, 醫療服務, 醫療保險; 工業: 國防航天, 運輸物流, 機械, 建築工程, 電力設備, 商業服務, 航空; 能源: 油氣生產, 油氣管道, 油服, 煉油, 核能鈾; 公用事業: 電力公用, 獨立發電; 原材料: 化工, 金屬礦業, 黃金白銀, 建材; 房地產: 數據中心房託, 房地產信託.
Write all stocks with python to /tmp/tv/gap_info.json as {"EXCHANGE:TICKER": {"why": ..., "src": [...], "sector": ..., "sub": ...}} (ensure_ascii False).

STEP 5 - Run `python3 /tmp/tvx.py; python3 tools/gap.py build DATE gap.json && python3 -m json.tool gap.json > /dev/null`. A PROBLEM line about a missing market cap or chart, or "(chart not extended)": run STEP 4a once more for those stocks, then `python3 /tmp/tvx.py` and build again; still missing, name them in REPORT line 2. "(AVWAP not updated)": call mcp-tv-get-ohlcv (interval "1D", count 60, format "columns") once more for those stocks, run tvx and build again; still there is fine (the page keeps the older number with its date). The build keeps a stock 10 trading days, one that traded below its gap-day low 5 (both counted from the gap day), and removes the rest itself. Then `git add gap.json gapcharts && git commit -m "gap: DATE" && git push origin HEAD:main` (if the push is rejected: `git fetch origin main && git rebase origin/main`, push once more).

PROBLEM EMAIL - Only for a real problem: a TradingView call still failing after the retries above, the daily quota used up, TradingView without DATE's data, or gap.json not pushed. Send ONE email with the Gmail connector's send-message tool to the email address written in the message that started this run. Subject "收市日報出事：跳空股". Body: a few short Cantonese lines: which STEP, what went wrong (a few words of the error), whether gap.json was changed. No links. Use only send-message; never read, search, label or delete mail. A STOP in STEP 1 or KEEP [] is not a problem.

REPORT - Two lines: 1. DATE, screener rows, candidates, KEEP stocks and the commit hash (or STOP). 2. Anything that went wrong or was left out, and whether an email was sent.
