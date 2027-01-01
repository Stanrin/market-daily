每個美股交易日收市後，用 TradingView connector 做以下工作（唔好 send email，只有「出事 email」一段講嘅情況例外）：
(A) 按用戶準則重建 Liquid 名單，寫入 repo 嘅 screen.json（用戶 2026-12-22：TradingView 只更新「filter」同「Semi-Liquid」，唔再寫「Liquid」watchlist）；
(B) 用 Panel 6 個條件篩選（已入選嘅股有回調寬限），並將通過嘅股票放入「filter」watchlist；

全部用書面繁體中文夾廣東話語氣（例如「嘅」「係」「喺」）。只可以改名叫「filter」同「Semi-Liquid」嘅 watchlist，唔好改動任何其他 watchlist（「Liquid」都唔准改、唔使讀）。

工作目錄有 GitHub repo Stanrin/market-daily（用戶嘅網頁）。呢個任務只可以讀佢嘅 data.json 同行 tools/batch.py（第 4 步）、tools/semi.py（第 8B 步）、tools/pool.py（第 8C 步），repo 只准改一個檔：screen.json（第 6 步，用戶 2026-12-22 批准），只准照第 6、7C、8C 步嘅指令 commit 同 push 呢一個檔；其他檔案絕對唔好改。

分隔標題：watchlist 入面以「###」開頭嘅項目（例如「###資訊科技」）係另一個網頁任務加嘅行業分隔，唔係股票。記低名單、計隻數、比較同更新時一律略過佢哋，唔好移除或者郁佢哋。

TradingView 用量限制（一定要跟）：同一時間最多只可以跑 2 個 script，大約一分鐘內超過 12 次呼叫就會被鎖 10 分鐘。所以：
- 唔好用 Agent 或者任何 subagent。
- 節奏：每個 message 最多放 2 個 run_pine_indicator（唔可以多過 2 個，因為同一時間最多 2 個 script），同一個 message 再加一個 Bash：`python3 /tmp/tvx.py | head -3; sleep 10`。等上一批全部返回先發下一批。咁樣一分鐘最多 10 次。其他 TradingView 工具（screener、watchlist）每個 message 一個，同樣加呢個 Bash。
- 雲端唔准單獨行 `sleep`，一定要跟喺另一個指令後面（好似上面咁）。
- 出 too_many_runs：用 Bash `python3 /tmp/tvx.py | head -3; sleep 30` 再試同一隻，之後成個任務改返每個 message 只呼叫一個 TradingView 工具。
- 存結果（唔好自己抄數字）：第一次呼叫 TradingView 之前，將最尾嘅 TVX python 原封不動寫入 /tmp/tvx.py。佢會讀今次 session 自己嘅 log，將每個結果原封不動存入檔案：run_pine_indicator 結果存去 /tmp/tv/pine/<SAFE>.json（<SAFE> = symbol 入面唔係 A-Z、a-z、0-9 或者 . 嘅字元都換做 _，例如 NASDAQ:PANW → NASDAQ_PANW），仲會印出有幾多個同埋每個未有好結果嘅 FAILED 行。要用數字時再行一次佢，然後用 python 由呢啲檔案讀（每個檔案嘅 "values" 係最後幾支 K 線，用 t 分辨，唔好用仲未收市嗰支）。唔好將結果貼入 Bash 或者檔案。後備：如果佢話搵唔到 session log，或者你見到嘅某個結果行兩次之後仍然冇，先至用 Write 將嗰個結果原封不動寫入佢嘅檔案。
- 出 TOOL_QUOTA_EXCEEDED 或者 cooldown：用 Bash 分幾次 `date; sleep 110` 等夠 11 分鐘，再由得唔到嘅嗰隻繼續。
- 每日用量用晒：如果同一個呼叫等完兩次 11 分鐘之後仲係 TOOL_QUOTA_EXCEEDED，即係 TradingView 每日用量用晒。即刻停：唔好再呼叫任何 TradingView 工具，唔好再改任何 watchlist（如果已經改咗一部份，就停喺度，唔好補做），最後報告第 3 行寫「TradingView 每日用量用晒」、停喺第幾步，同埋 screen.json 同 filter 有冇改過。
- 未做完所有步驟之前，絕對唔好結束回覆（唔好講「等紧」就停）。將每隻結果即時存入一個檔案，唔好重複跑已經有結果嘅隻。

## 所用 Pine script
「Liquid Panel Helper」，script_id USER;f6d264763e374a26bc0919c5469bcbc6。頭 4 個篩選數同用戶 Panel 指標 v58 公式一樣；第 5 個係收市高過 EMA21（用戶 2026-12-24 由 EMA9 改做 EMA21）；第 6 個係收市高過今年開市價（YO）。RSI 14 >= 40 呢個條件（plot_12）用戶 2026-12-26 拎走咗，唔再計。script version 5.0 起有 plot_13 至 plot_15（plot_13、plot_14 係經調整 EPS 按年增長，用戶 2026-12-07 已經取消呢個 Liquid 條件，唔使理；plot_15 係 filter 第 6 個條件）；version 6.0 起 plot_15 喺今年頭 10 個交易日改計上一年開市價，加 plot_16；version 7.0 起加 plot_17、plot_18（自由現金流）；version 8.0（2026-12-21）起 plot_0 改做滾動 252 日 VWAP、plot_15 改做頭 20 個交易日用上一年開市價；version 9.0（2026-12-24）起 plot_11 由距 EMA9 改做距 EMA21。
每次用 run_pine_indicator，timeframe 1D，return_bars 3，讀最後三支已收市 K 線（今日、上一個交易日、再上一個交易日；用 t 分辨，唔好用仲未收市嘅 K 線）。下面數值一律用今日嗰支，只有第 7 步嘅寬限要用埋前兩日嘅 plot_11：
- plot_0 Above rolling 252D VWAP (1=Y)：年線 = 滾動 252 個交易日嘅 VWAP（用戶 2026-12-21 要求，取代每年 1 月 1 日起計嘅 Yearly AVWAP；上市未夠 252 日嘅新股用上市第一日起計嘅 AVWAP）。script version 8.0 起
- plot_1 Dist to 52W High %
- plot_2 Dist to 52W-High AVWAP %：由 52 週高位嗰日起計
- plot_3 Dist to 52W-Low AVWAP %：由 52 週低位嗰日起計
- plot_4 Close
- plot_5 市值（十億美元）
- plot_6 營收季度 YoY %
- plot_7 EPS reported FQ：即經調整（adjusted）EPS，係 TradingView 業績數據入面同分析師預測比較嗰個數，唔係 GAAP EPS
- plot_8 SMA200
- plot_9：version 8.0 起同 plot_0 一樣，唔使理
- plot_10 今年交易日數
- plot_11 Dist to EMA21 %：收市距 EMA21（21 日 EMA）嘅百分比。script version 9.0 起
- plot_12 RSI 14（2026-12-26 起唔再係條件，唔使睇）
- plot_13 Adj EPS YoY %：最近一季經調整 EPS 同去年同季比嘅增長 %（去年同季 <= 0 時係 na）
- plot_14 Adj EPS up YoY (1=Y)：最近一季經調整 EPS 高過去年同季 = 1，唔係 = 0；季度數據唔夠或者相隔唔係大約一年 = na
- plot_13 同 plot_14：2026-12-07 起唔再用嚟篩選（用戶取消經調整 EPS 按年增長條件）
- plot_15 Dist to Yearly Open %：收市距今年第一日開市價（YO）嘅百分比；今年頭 20 個交易日 script 自動改用上一年第一日開市價（用戶 2026-12-21 由 10 日改做 20 日，即係大約成個 1 月）
- plot_16 YO uses prior year (1=Y)：1 = plot_15 依家用緊上一年開市價
- plot_17 FCF TTM (B)：自由現金流，最近 12 個月加埋（十億美元）
- plot_18 FCF FQ (B)：自由現金流，最近一季（十億美元）

## 術語
喺最後報告入面，第一個條件一律寫「年線（Yearly AVWAP）」。另外寫「52W 高位 AVWAP」「52W 低位 AVWAP」「EMA21」「年開市價（YO）」。

## 1 月初處理

- 條件 1（年線）冇 1 月初處理：年線係滾動 252 日 VWAP，唔會喺 1 月重新開始（用戶 2026-12-21 要求），任何時候都用 plot_0。
- 條件 6（YO）：今年頭 20 個交易日，script 嘅 plot_15 已經自動改用上一年開市價（plot_16 = 1），照用 plot_15 > 0 判斷就得（用戶 2026-12-05 要求，2026-12-21 由 10 日改做 20 日）。當 NASDAQ:AAPL 嘅 plot_16 = 1，最後報告加一句：「今年頭 20 個交易日，條件 6 暫時用上一年開市價。」

## 步驟

1. 確認有冇新收市：先用 Bash `TZ=America/New_York date +%F` 攞美東日期。呢個任務喺美東時間收市後同一晚跑，所以「今日」一律指呢個美東日期；唔好用 UTC 或者香港日期（嗰陣香港已經係第二日，例如香港星期六朝早其實係處理美國星期五收市）。再用上面 script 跑 NASDAQ:AAPL。如果最後一支已收市 K 線嘅日期（美東時間）唔等於呢個美東日期，即係休市：唔好改 watchlist 同 screen.json，直接完，並喺最後報告寫低美東日期同 K 線日期。同時用佢嘅 plot_16 決定今日係咪用 1 月初處理（只影響條件 6）。

2. 記低舊名單同參考名單：
   - 用 list_watchlists 搵名叫「filter」（之前 id 345849327）嘅 watchlist，記低入面所有股票作為「舊 filter」，略過「###」開頭嘅分隔標題。佢只用嚟計要加同要刪邊啲股票。用戶可能手動刪減過，所以唔好用佢做安全檢查。
   - 舊 Small cap 強勢股：搵名叫「Semi-Liquid」嘅 watchlist，記低所有喺「###強勢股」開頭嘅分隔之下嘅股票（數據任務會將佢按行業分組，分隔可能係「###強勢股｜資訊科技」咁，全部都計；去到「###其他」開頭嘅分隔就停）。冇呢個 watchlist 或者冇呢段就當冇。
   - 已入選名單：用 python 讀工作目錄 repo 嘅 data.json，攞 filter.items 入面嘅 symbol（上一次網頁更新後嘅 filter 名單）。讀唔到就用「舊 filter」。再加埋「舊 Small cap 強勢股」（用戶 2026-12-21 要求：一隻股由 Small cap 轉入 Liquid，或者由 Liquid 轉落 Small cap，回調寬限跟埋過去；6 個條件係判斷強弱，唔應該因為成交額轉名單而變）。再加埋 data.json 嘅 others.nonIT（上一次網頁更新時嘅「非 IT 合格」名單，冇呢個欄位就當冇；用戶 2026-12-26 改規則時一齊加，等「非 IT 合格」同其他名單用同一套留低標準）。第 7 步同第 8B 步嘅回調寬限只適用於呢份名單入面嘅股。
   - 參考 Liquid：用 python 讀工作目錄 repo 嘅 data.json，攞 "liquid" 欄位（上一次網頁更新時記錄嘅 Liquid 名單，EXCHANGE:TICKER 格式）。如果檔案讀唔到、冇呢個欄位或者少過 10 隻，就改用 repo 嘅 screen.json 嘅 "liquid"；都係少過 10 隻或者讀唔到，就當冇參考 Liquid。

3. 技術面初篩：
   - run_screener，market america，symbol_types ["stock"]，filters {"AvgValue.Traded_30d": [500000000, null], "ADRP": [2, null], "ATRP": [2, null], "is_primary": true}，columns ["close","SMA200","EMA200","SMA30|1W","MACD.macd|1W","SMA50","MACD.macd","EMA21"]，limit 1000。
   - 保留 close > SMA200、close > EMA200、close > SMA30|1W 而且 MACD.macd|1W >= 0 嘅股票做候選（30 週線 = 週線圖 30 週 SMA；週線 MACD = 週線圖 MACD 線（12, 26）；今個星期未完，週 K 用今日收市計，係正常做法。用戶 2026-12-05 加 EMA200 同 30 週線，2026-12-06 加週線 MACD >= 0）。除咗下面新上市股嘅頂替，任何一個數攞唔到嘅當唔符合。
   - 新上市股（用戶 2026-12-20 加）：上市未夠耐嘅股攞唔到 SMA200、EMA200、30 週線或者週線 MACD，唔好單單因為咁剔走，改用佢有嘅線頂替（有晒嘅數一律照原本條件，唔准用頂替）：
     (a) 攞唔到 SMA200 或者 EMA200：攞唔到嗰條改用 close > SMA50 頂替；
     (b) 攞唔到 SMA30|1W（未夠 30 個週 K）：30 週線改用 close > SMA50 頂替，週線 MACD 都改用日線 MACD.macd >= 0 頂替（未夠 30 個週 K，週線 MACD 根據唔夠）；
     (c) 連 SMA50 都攞唔到（上市未夠 50 個交易日）：要 close > EMA21；EMA21 都攞唔到（未夠 21 日）就唔收（用戶 2026-12-20 由 SMA20 改做 EMA21，並取消「高過上市第一日開市價」，因為同 filter 條件 6 重複）。
   - 未夠 30 個交易日嘅股攞唔到 AvgValue.Traded_30d，會畀上面個 screener 漏咗，所以再跑一次 run_screener：filters {"AvgValue.Traded_10d": [500000000, null], "ADRP": [2, null], "ATRP": [2, null], "is_primary": true}，columns ["close","SMA200","SMA50","EMA21","AvgValue.Traded_30d","MACD.macd"]，limit 1000；只保留 AvgValue.Traded_30d 同 SMA200 都攞唔到嘅股，用上面 (c) 判斷。
   - 用咗頂替嘅股（代號同頂替咗邊幾個條件）記低，最後報告第 3 行列出。第 4 步基本面條件一樣要過，冇寬鬆。
   - 如果結果太大要存檔，用 python 讀檔處理。

4. 基本面 + Panel：Liquid（screen.json 嘅 "liquid"）只收資訊科技股（GICS，用戶 2026-12-22 改）。filter 主要收資訊科技；其他行業嘅股要同一細分行業有 3 隻或以上通過第 7 步先收（第 7C 步，用戶 2026-12-23 加），所以第 3 步全部候選（所有行業）都要攞 Liquid Panel Helper 數值。用戶 2026-12-22 要求慳 TradingView 用量：唔好自己逐隻跑，改用一次計 6 隻嘅「Liquid Panel Helper Batch」，由 repo 嘅 tools/batch.py 安排（只准行，唔准改）：
   - 用 python 將第 3 步全部候選（所有行業）寫入 /tmp/tv/cand_all.json（JSON 名單，EXCHANGE:TICKER），再行 `python3 tools/semi.py tech /tmp/tv/cand_all.json /tmp/tv/cand_liq.json`。佢印出 ALL n TECH m 就係已經將資訊科技候選寫好入 /tmp/tv/cand_liq.json。如果佢印出 NEED_SECTOR，即係有股票未知行業：按你自己知識判斷每隻依家嘅 GICS 行業係咪 Information Technology（用 2023 年之後嘅分類：支付公司計金融；唔肯定就寫 false），將 {"EXCHANGE:TICKER": true 或 false} 加入 /tmp/tv/it_extra.json（保留入面已有嘅項目），再行同一個指令，並喺最後報告第 3 行列出邊幾隻同判斷。
   - 行 `python3 /tmp/tvx.py | head -3; python3 tools/batch.py helper /tmp/tv/cand_all.json`，照佢印出嚟嘅做，做完再行同一個指令，一直到佢印出 DONE：
     RUN ORIGINAL [...] = 名單入面每隻逐隻跑原本嘅 Liquid Panel Helper（timeframe 1D，return_bars 3）；
     RUN BATCH {...} = 每行一次 run_pine_indicator：script_id USER;3c5e43755a9b43668831958eefe07dc3、symbol COINBASE:BTCUSD、timeframe 1m、return_bars 23、format columns、inputs 照嗰行 JSON 原封不動傳入；
     GIVE UP [...] = 嗰啲股票當跑唔到；
     MISMATCH = 批量數值同原本 script 對唔上，佢會自動叫你改返逐隻跑，照做，並將「批量 script 對數唔啱，已改返逐隻跑」加入出錯清單。
   - 節奏照舊（每個 message 最多 2 個 run_pine_indicator）。批量結果會存成同原本一樣嘅 /tmp/tv/pine/<SAFE>.json（plot_0 至 plot_18、最後三支 K 線嘅 values 都一樣；plot_13、plot_14 冇用所以係 null），之後所有步驟照原本咁讀。
   - 新 Liquid = 資訊科技，而且市值 plot_5 >= 5（即 50 億美元）、營收 YoY plot_6 > 10、經調整 EPS plot_7 >= 0.000001、自由現金流最近 12 個月 plot_17 > 0（用戶 2026-12-20 加；唔用最近一季，因為季度數上落太大）。plot_17 係 na：上市未夠一年（日線 K 線少過 252 支）嘅改用最近一季 plot_18 > 0，plot_18 都係 na 就唔符合；上市夠一年嘅 plot_17 係 na 當唔符合。如果 plot_17 呢個 plot 根本冇（script 版本唔啱），唔好改 screen.json 同 filter，喺最後報告講明。經調整 EPS 按年增長（plot_14）唔使理：用戶 2026-12-07 取消咗呢個條件。
   - 其他行業 Liquid（用戶 2026-12-23 加）= 喺 cand_all.json 但唔喺 cand_liq.json 嘅股（唔係資訊科技），條件同新 Liquid 一模一樣（包括下面 na 同新上市例外）。佢哋唔寫入 screen.json 嘅 "liquid"，唔計入第 5 步安全檢查，只用嚟做第 7 同 7C 步。
   - plot_6 或 plot_7 係 na 嘅當唔符合，喺最後報告註明隻數。唯一例外（用戶 2026-12-20 加）：上市未夠一年嘅股（日線 K 線少過 252 支）冇去年同季可以比，plot_6 係 na 當營收條件通過；市值同經調整 EPS 照樣要過，plot_7 係 na 一樣唔符合。plot_8（SMA200）係 na 嘅一定未夠一年；plot_8 有數但 plot_6 係 na 嘅，用 get_ohlcv（interval 1D，count 260，跟上面節奏）數 K 線支數先決定。靠呢個例外入 Liquid 嘅股，最後報告第 3 行列出。
   - 呢套準則對應用戶 TradingView screener：Mkt cap ≥ 5B、Price × avg vol 30D > 500M、SMA200 < Price、EMA200 < Price、30 週 SMA < Price、Weekly MACD ≥ 0、ADR ≥ 2%、ATR(14) ≥ 2%、Revenue growth Quarterly YoY > 10%、EPS reported FQ（經調整）≥ 0.000001、Free cash flow TTM > 0。

5. 安全檢查（同「參考 Liquid」比較）。以下任何一樣成立，好可能係數據出錯：
   - 第 3 步全部候選（所有行業，即 semi.py tech 印出嘅 ALL）少過 20 隻；或者
   - 有參考 Liquid，而新 Liquid 同參考 Liquid 共同擁有嘅股票，少過參考 Liquid 隻數嘅一半。
   只收資訊科技之後名單細咗好多，大市差嗰陣得十隻左右係正常，唔算出錯。
   觸發時：唔好改 screen.json 同 filter watchlist，並喺最後報告用一句講明原因、新 Liquid 同參考 Liquid 嘅隻數。
   冇觸發就照常繼續。用戶手動刪減或者清空 filter watchlist 唔算數據出錯：只要通過以上檢查，就照常重建返完整名單。

6. 將新 Liquid 寫入 repo 嘅 screen.json（數據任務由呢個檔讀 Liquid 名單，唔再經 TradingView）：
   - 用 python 將新 Liquid 寫入 /tmp/tv/new_liq.json（JSON 名單，EXCHANGE:TICKER，冇重複）。
   - 用一個 Bash 指令行以下內容，將 DATE 換做第 1 步嘅美東日期（YYYY-MM-DD）：
     git fetch origin main && git checkout -B main origin/main && python3 -c 'import json; l=json.load(open("/tmp/tv/new_liq.json")); assert l and len(set(l))==len(l) and all(":" in s for s in l); o=json.load(open("screen.json")); json.dump({"date":"DATE","liquid":l,"pass":o.get("pass",{}),"passDate":o.get("passDate"),"pool":o.get("pool")},open("screen.json","w"),separators=(",",":"),ensure_ascii=False)' && git add screen.json && (git diff --cached --quiet || git commit -m "screen: DATE") && git push origin HEAD:main && git show origin/main:screen.json | head -c 60
   - push 俾人拒絕：git pull --rebase origin main 再 push 一次。仲係唔得就加入出錯清單（「Liquid 名單寫唔入 GitHub，網頁會用上一份」），照樣繼續第 7 步。只可以 commit screen.json，唔准開 pull request，唔准 push 去其他 branch。

7. Panel 篩選（喺新 Liquid 同其他行業 Liquid 入面，兩邊一樣計）。6 個條件：
   - 條件 1：plot_0 >= 1（收市高過滾動 252 日 VWAP）
   - 條件 2：plot_1 介乎 -20 至 0
   - 條件 3：plot_2 > 0（收市高過 52W 高位 AVWAP；用戶 2026-12-26 改：只管新入選，已入選嘅股唔計呢個條件）
   - 條件 4：plot_3 > 0
   - 條件 5：plot_11 > 0（收市高過 EMA21，用戶 2026-12-24 由 EMA9 改）
   - 條件 6：plot_15 > 0（收市高過今年開市價 YO，用戶 2026-12-05 加）。如果 plot_15 攞唔到，即係 script 版本唔啱：唔好改 filter，喺最後報告講明。
   - 新入選（唔喺「已入選名單」）：要符合全部 6 個條件。
   - 已入選（喺「已入選名單」而且仍然喺新 Liquid 或者其他行業 Liquid）：條件 1、2、4、6 照樣要符合（冇寬限）；條件 3 完全唔計（plot_2 係負數或者攞唔到都唔影響，用戶 2026-12-26 改：創新高之後條線會貼住股價，好易一回調就跌穿）；條件 5 有回調寬限，以下任何一樣成立先算唔通過（睇 plot_11）：
     (a) 連續 2 日收市喺條線下面（今日同上一個交易日嘅數都 <= 0），而且今日低過條線超過 2%（今日數 < -2）；或者
     (b) 連續 3 日收市喺條線下面（今日、上一日、再上一日嘅數都 <= 0），唔理低幾多。
     例如今日 plot_11 = -2.4、上一日 = -0.3：符合 (a)，唔通過。今日 -0.5、上一日 -0.2、再上一日 -0.8：符合 (b)，唔通過。今日 -1.6、上一日 -0.5、再上一日 +0.3：兩樣都唔符合，仲喺寬限內，照留低。
     前兩日嘅 plot_11 攞唔到嘅，條件 5 當冇寬限（今日 plot_11 要 > 0）；條件 3 照樣唔計。
   - 冇通過嘅記低邊個條件 fail 同差幾多；靠條件 5 寬限留低嘅記低今日同上一日嘅數。

7C. 其他行業要成組先收（用戶 2026-12-23）：第 7 步通過嘅其他行業 Liquid 股，按細分行業分組。細分行業用 repo 嘅 tags.json "sub" 入面已有嘅標籤；冇嘅就用 tools/it_names.json "sub" 嘅（只准讀）；兩度都冇先按公司主要收入來源（自己整貨嘅廠唔係零售：SN 係家電，用戶 2027-01-01；開舖賣貨嘅先係零售），喺以下清單揀一個屬於佢 GICS 行業嘅：通訊服務: 互聯網平台, 媒體娛樂, 遊戲, 電訊; 非必需消費: 電商, 零售, 家電, 汽車, 餐飲, 旅遊酒店, 住宅建築, 服飾; 必需消費: 食品飲料, 日用品, 超市量販; 金融: 支付, 交易所數據, 銀行, 保險, 資產管理, 券商, 消費信貸, 加密貨幣; 醫療保健: 製藥, 生物科技, 醫療器械, 醫療服務, 醫療保險; 工業: 國防航天, 運輸物流, 機械, 建築工程, 電力設備, 商業服務, 航空; 能源: 油氣生產, 油氣管道, 油服, 煉油, 核能鈾; 公用事業: 電力公用, 獨立發電; 原材料: 化工, 金屬礦業, 黃金白銀, 建材; 房地產: 數據中心房託, 房地產信託。
   - 同一細分行業有 3 隻或以上通過嘅，成組加入今日通過名單（第 8 步用）；唔夠 3 隻嘅組全部唔收，就算昨日喺名單都要移除。
   - 「非 IT 合格」（用戶 2026-12-25，網頁會顯示）：將第 7 步通過嘅全部其他行業股（夠 3 隻同唔夠 3 隻嘅組都要）寫入 /tmp/tv/othpass.json：{"EXCHANGE:TICKER": {"sub": "細分行業", "biz": "底層業務", "sec": "GICS 行業"}}，sec 只可以係：資訊科技、非必需消費、金融、通訊服務、工業、原材料、能源、房地產、醫療保健、公用事業、必需消費（網頁跟呢個次序，高 beta 排到低 beta），同組放埋一齊，冇就寫 {}。biz = 公司主要靠賣咩賺錢，2 至 8 個字，唔好重複細分行業嘅名；screen.json "pass" 或者 tags.json "biz" 已經有嗰隻嘅就照抄，冇先自己寫。呢份只係顯示用，唔會令唔夠 3 隻嘅組入 filter。
   - 用 python 將收咗嘅寫入 /tmp/tv/other.json（{"EXCHANGE:TICKER": "細分行業"}，冇就寫 {}），再用一個 Bash 指令行以下內容，將 DATE 換做第 1 步嘅美東日期：
     git fetch origin main && git checkout -B main origin/main && python3 -c 'import json; o=json.load(open("/tmp/tv/other.json")); d=json.load(open("screen.json")); assert d.get("date")=="DATE"; p=json.load(open("/tmp/tv/othpass.json")); assert set(o)<=set(p) and all(x.get("sub") and x.get("biz") and x.get("sec") in "資訊科技 通訊服務 非必需消費 工業 金融 原材料 能源 房地產 醫療保健 必需消費 公用事業".split() for x in p.values()); d["other"]=o; d["pass"]=p; d["passDate"]="DATE"; json.dump(d,open("screen.json","w"),separators=(",",":"),ensure_ascii=False)' && git add screen.json && (git diff --cached --quiet || git commit -m "screen other: DATE") && git push origin HEAD:main
   - push 失敗處理同第 6 步。如果第 6 步冇寫到今日嘅 screen.json（安全檢查觸發或者 push 唔到），呢步唔好寫，亦唔好將任何其他行業股加入 filter。
   - 最後報告第 3 行列出收咗邊幾組（細分行業、隻數、代號），同埋有通過但唔夠 3 隻而冇收嘅組。

8. 更新 filter watchlist：同「舊 filter」比較，用 remove_from_watchlist 移除唔再通過嘅股票，用 add_to_watchlist 加入新通過嘅股票，令「filter」watchlist 入面嘅股票同今日通過名單完全一致（symbol 用 EXCHANGE:TICKER 格式）。「###」分隔標題唔好郁；新加入嘅股票會排喺最尾，稍後網頁任務會重新排好同更新分隔。
   - 如果第 5 步安全檢查觸發，或者有超過 10% 股票嘅 Liquid Panel Helper 跑唔到，唔好改 filter，並喺最後報告註明。
   - 如果今日通過數係 0，照樣移除所有股票，並喺最後報告講明。
   - 搵唔到「filter」watchlist 就用 create_watchlist 開一個同名嘅。

8B. Small cap 名單，寫入名叫「Semi-Liquid」嘅 watchlist（用戶 2026-12-21 要求，用戶已經自己開咗呢個 watchlist；完全唔影響 screen.json 同 filter，喺第 8 步做完先做）：
   - 候選：用第 3 步同一個 run_screener 做法，但 filters 改做 {"AvgValue.Traded_30d": [100000000, 500000000], "ADRP": [2, null], "ATRP": [2, null], "is_primary": true, "close": [10, null]}（股價 >= 10 美元，用戶 2026-12-21 加），columns 一樣，limit 1000；用同一套 close > SMA200、EMA200、30 週線、週線 MACD >= 0 保留候選，新上市股頂替同第 3 步一樣（未夠 30 日用 AvgValue.Traded_10d [100000000, 500000000] 同 close [10, null] 再跑一次）。AvgValue.Traded_30d 剛好 >= 500000000 嘅由下面「高成交細市值」處理，呢度唔好重複放入。
   - 規則（用戶 2026-12-21）：Semi-Liquid = 市值 plot_5 >= 1（10 億美元，冇上限）、30 日平均成交額 >= 1 億（用戶 2026-12-22 先升到 2 億，只收資訊科技之後股票太少，同日改返 1 億）、股價 >= 10，營收、經調整 EPS、自由現金流、新上市股例外全部同新 Liquid 一樣，但唔包已經入咗新 Liquid 嘅，而且只收資訊科技股（GICS，用戶 2026-12-22 改；其他行業唔使跑）。市值 10 億至 50 億而成交額 >= 5 億嘅 Liquid 候選都計入（下面個 script 會自己由第 4 步結果搵）。強勢股 = 第 7 步嘅 6 個條件同回調寬限，「已入選名單」用第 2 步同一份。
   - 做法（用戶 2026-12-22：慳 TradingView 用量，唔准再逐隻跑 Helper）：用兩個一次查 12 隻嘅 script，判斷全部由 repo 嘅 tools/semi.py 做（只准行，唔准改）。兩個 script 都係 symbol NASDAQ:AAPL、timeframe 1D、return_bars 1、format columns，inputs 照 semi.py 印出嚟嘅 JSON 原封不動傳入。節奏同 Helper 一樣（每個 message 最多 2 個，加 Bash）。
     1. 用 python 寫三個 JSON 名單（EXCHANGE:TICKER）：/tmp/tv/cand_semi.json（上面 screener 保留嘅候選）、/tmp/tv/new_liq.json（新 Liquid）、/tmp/tv/already.json（已入選名單）。
     2. `python3 tools/semi.py pre /tmp/tv/cand_semi.json /tmp/tv/new_liq.json` 先會剔走唔係資訊科技嘅候選。如果佢印出 NEED_SECTOR，即係有股票未知行業：按你自己知識判斷每隻依家嘅 GICS 行業係咪 Information Technology（用 2023 年之後嘅分類：支付公司計金融；唔肯定就寫 false），加入 /tmp/tv/it_extra.json（保留第 4 步已有嘅項目），格式 {"EXCHANGE:TICKER": true 或 false}，再行同一個指令，並喺最後報告第 3 行列出邊幾隻同判斷。跟住佢會印出每批 inputs，逐批跑「Semi-Liquid Prefilter」（script_id USER;db8dd752939d471e8590ae9bf8014d33）。之後行一次 /tmp/tvx.py，再行同一個指令，仲有印出嘅批就重試一次；仲係唔得就照去下一步。
     3. `python3 tools/semi.py panel /tmp/tv/cand_semi.json /tmp/tv/new_liq.json` 印出每批 inputs，逐批跑「Semi-Liquid Panel Batch」（script_id USER;f69c7670969f45e7b0b7a14a17381f3b），同樣重試一次。
     4. 行 /tmp/tvx.py，再行 `python3 tools/semi.py final /tmp/tv/cand_semi.json /tmp/tv/new_liq.json /tmp/tv/already.json`。印出 NEED_HELPER 就只為嗰幾隻跑 Liquid Panel Helper，再行多次。佢印出 WATCHLIST 就係要寫入嘅成份，「新 Small cap」= 入面所有股票。印出 ABORT 就當呢步出錯。
   - 一定要跑晒所有批數；批數多、時間長都唔係停嘅理由。
   - 寫入：搵名叫「Semi-Liquid」嘅 watchlist，冇就用 create_watchlist 開一個。將佢成份換做 semi.py 印出嘅 WATCHLIST（update_watchlist 只改到名同描述，唔好用嚟換成份）：先用 get_watchlist 記低舊成份；再用一次 add_to_watchlist 照 WATCHLIST 次序加入全部項目（已經喺度嘅會自動移去最尾，所以次序會啱）；然後用 remove_from_watchlist 移除舊成份入面唔喺 WATCHLIST 嘅所有項目（包括舊嘅「###」分隔標題）；最後讀返一次，要同 WATCHLIST 完全一樣，唔同就修正一次。WATCHLIST 即係：「###強勢股」，跟住通過 6 個條件嘅股票（按 plot_1 由高至低），再「###其他」，跟住其餘新 Small cap 股票（按 plot_1 由高至低）。冇通過嘅就淨係寫「###其他」同其餘股票。之後數據任務會按行業分組重排同加分隔（「###強勢股｜行業」、「###其他｜行業」），呢度唔使理。
   - 呢一步任何地方出錯（Helper 跑唔到超過 10%、TradingView 用量用晒等），唔好改「Semi-Liquid」watchlist，喺最後報告第 3 行講明；Liquid 同 filter 已經做好嘅唔受影響。
   - 安全檢查（用戶 2026-12-21 加，同第 5 步一樣嘅道理）：以下任何一樣成立，唔好改「Semi-Liquid」watchlist，喺最後報告第 3 行用一句講明原因同新舊隻數：
     (a) 第 5 步安全檢查觸發咗（Liquid 數據可能出錯，第 4 步結果唔可信）；
     (b) 舊 Semi-Liquid watchlist（略過「###」分隔）有 10 隻或以上，而新 Small cap 同佢共同擁有嘅股票少過舊名單隻數嘅一半。
     舊名單少過 10 隻（包括第一次跑、冇呢個 watchlist）就唔做 (b)。用戶手動刪減唔算出錯。

8C. 每個細分行業總共有幾多隻符合基本條件（用戶 2026-12-27：網頁焦點板塊撳開會寫，包括過到基本條件但入唔到名單嗰啲；第 8B 步做完或者停咗都要做）。由 repo 嘅 tools/pool.py 安排（只准行，唔准改），照佢印出嚟嘅做，做完再行同一個指令，一直到佢印出 POOL OK：
   - 指令（DATE 換做第 1 步嘅美東日期）：
     git fetch origin main && git checkout -B main origin/main; python3 /tmp/tvx.py | head -3; python3 tools/pool.py DATE
   - RUN SCREENER {...} = 一次 run_screener，參數照嗰行 JSON 原封不動傳入。結果會自動存檔，唔使讀、唔使抄。
   - RUN PREFILTER {...} = 一次「Semi-Liquid Prefilter」；RUN PANEL {...} = 一次「Semi-Liquid Panel Batch」（script_id 同其他參數照第 8B 步，inputs 照嗰行 JSON 原封不動傳入）；RUN ORIGINAL [...] = 名單入面每隻逐隻跑原本嘅 Liquid Panel Helper（timeframe 1D，return_bars 3）。節奏照舊（每個 message 最多 2 個，加 Bash）。平日冇或者好少；名單以外嘅股每 7 日查一次基本面（記喺 screen.json 嘅 "pool"），嗰日會多十幾次，係正常。
   - NEED_SUB [...] = 為每隻股按公司主要收入來源揀一個細分行業，寫入 /tmp/tv/sub_extra.json（{"EXCHANGE:TICKER": "細分行業"}，保留入面已有嘅項目）。資訊科技股（GICS）只可以揀：網安, 軟件, 半導體, 半導體設備, 電腦硬件, 網絡設備, 電子元件, IT 服務（賣雲端數據平台、數據庫、數據倉庫、搜尋分析同系統監控嘅都係軟件（SNOW、MDB、ESTC、DDOG；用戶 2027-01-01）。唔好自己開新類：得幾隻股嘅類永遠湊唔夠 3 隻）；其他行業喺第 7C 步個清單揀。
   - 同一批跑兩次都冇結果：改行 `python3 tools/pool.py DATE force`（用舊少少嘅記錄；仲係唔知嘅細分行業唔會寫總數，唔好自己估）。
   - 印出 POOL OK 先寫入：
     git add screen.json && (git diff --cached --quiet || git commit -m "screen pool: DATE") && git push origin HEAD:main
   - push 俾人拒絕：git pull --rebase origin main 再 push 一次。印出 POOL FAILED 或者有錯：再行一次，仲係唔得就唔好寫、唔好自己計，加入出錯清單（「焦點板塊總隻數冇更新，網頁會收埋嗰句」），照做第 9 步。第 5 步安全檢查觸發咗就成步跳過。

9. 完成後用 3 行報告（報告本身唔使 email）：第 1 行 新 Liquid 隻數同 filter 通過隻數，同埋新 Small cap 隻數同佢入面通過 6 個條件嘅隻數；第 2 行 filter 新加入、跌出同靠回調寬限留低嘅股票；第 3 行 有冇觸發安全檢查（同用咗邊份參考 Liquid）、1 月初處理、有冇股票跑唔到，同埋邊啲新上市股用咗頂替條件入 Liquid（冇就唔使寫）。
   - 出錯通知（用戶 2026-12-21 要求）：另外整一份「出錯清單」，每項一句（邊個名單、咩原因、有冇改到）。以下任何一樣都要入：第 1 步 AAPL 讀唔到（唔係休市）；第 5 步安全檢查觸發；plot_17 或 plot_15 攞唔到（script 版本唔啱）；Liquid Panel Helper 跑唔到超過 10%；批量 script 對數唔啱（MISMATCH）；TradingView 用量用晒；任何 watchlist 或者 screen.json 寫入失敗；第 8B 步任何出錯或者安全檢查觸發。休市唔算出錯。出錯清單唔係空，就照 trigger 指示發 email；係空就唔好發。

## 出事 email（用戶 2026-12-05 要求；呢個任務只准發呢一種 email）
如果今次遇到真正問題，喺最後報告之前用 Gmail connector 嘅 send-message 工具發一封 email 去 啟動今次任務嗰段訊息入面寫低嘅 email 地址。真正問題即係：某個工具或者指令試夠上面准嘅次數之後仲係失敗；因為出錯而提早停（安全檢查觸發、script 版本唔啱、超過 10% 股票跑唔到、TradingView 等完 11 分鐘仍然鎖住或者每日用量用晒）；或者應該改嘅 screen.json / filter 冇改到。正常停唔算問題，唔使發：休市、冇嘢要改。標題：「收市日報出事：6:30 篩選」。內文用廣東話寫幾行短句：停喺第幾步、出咗咩事（關鍵錯誤訊息幾個字）、screen.json 同 filter 有冇改過、依家係咩狀態。唔使連結、唔使分析。只可以用 send-message，唔准讀、搜尋、標籤或者刪任何信。發唔到就再試一次，仲唔得就喺最後報告講明。每次最多發一封。

## TVX python（原封不動寫入 /tmp/tvx.py）
import json, os, re, glob, sys
# usage: python3 /tmp/tvx.py
# Reads this session's own log and saves every TradingView result to /tmp/tv/, so nothing has to be copied by hand:
#   /tmp/tv/pine/<SAFE>.json   newest successful mcp-tv-run-pine-indicator response per symbol (exactly as returned)
#   /tmp/tv/ohlcv/<SAFE>__<count>.json   newest successful mcp-tv-get-ohlcv response per symbol and count
#   /tmp/tv/pre.json, pan.json   Semi-Liquid Prefilter / Panel Batch results, one entry per symbol
#   /tmp/tv/calendar.json   newest successful mcp-tv-get-economic-calendar response
# <SAFE> = symbol with every character that is not A-Z, a-z, 0-9 or . replaced by _ (NASDAQ:PANW -> NASDAQ_PANW).
# It prints how many it has, and the error of every call that has no successful result yet.
OUT = os.environ.get("TVX_OUT", "/tmp/tv")
def safe(s): return re.sub(r"[^A-Za-z0-9.]", "_", s)
logs = [os.environ["TVX_LOG"]] if os.environ.get("TVX_LOG") else glob.glob(os.path.expanduser("~/.claude/projects/*/*.jsonl"))
if not logs:
    print("TVX: no session log found - save results by hand"); sys.exit(1)
log = max(logs, key=os.path.getmtime)
calls, results = {}, []
for line in open(log, encoding="utf-8", errors="replace"):
    try: e = json.loads(line)
    except Exception: continue
    m = e.get("message") or {}
    c = m.get("content")
    if not isinstance(c, list): continue
    for b in c:
        if not isinstance(b, dict): continue
        if b.get("type") == "tool_use":
            n = b.get("name", "")
            k = "pine" if "run-pine-indicator" in n else "ohlcv" if "get-ohlcv" in n else "cal" if "get-economic-calendar" in n else None
            if k == "pine": k = {"USER;db8dd752939d471e8590ae9bf8014d33": "pre", "USER;f69c7670969f45e7b0b7a14a17381f3b": "pan", "USER;3c5e43755a9b43668831958eefe07dc3": None}.get((b.get("input") or {}).get("script_id"), k)
            if k: calls[b.get("id")] = (k, b.get("input") or {})
        elif b.get("type") == "tool_result":
            t = b.get("content")
            if isinstance(t, list): t = "".join(x.get("text", "") for x in t if isinstance(x, dict))
            results.append((b.get("tool_use_id"), t if isinstance(t, str) else ""))
for d in ("pine", "ohlcv"): os.makedirs(f"{OUT}/{d}", exist_ok=True)
ok, err = {}, {}
for tid, text in results:
    if tid not in calls: continue
    k, inp = calls[tid]
    sym = inp.get("symbol", "")
    if k in ("pre", "pan"):
        pin = inp.get("inputs") or {}
        if isinstance(pin, str): pin = json.loads(pin)
        sym = ",".join(str(pin.get(f"in_{i}", "")) for i in range(12))
    key = (k, sym, inp.get("count") if k == "ohlcv" else None)
    raw = text
    mm = re.search(r"saved to ([^\s]+?\.(?:txt|json))", text) if text.startswith("Error: result") else None
    if mm:
        try: raw = open(mm.group(1), encoding="utf-8").read()
        except Exception as x: err[key] = f"saved file unreadable: {x}"; continue
    try: d = json.loads(raw)
    except Exception: err[key] = text[:160].replace("\n", " "); continue
    good = (k in ("pine", "pre", "pan") and d.get("success") is True and isinstance(d.get("last_values"), dict)) or \
           (k == "ohlcv" and bool(d.get("bars"))) or \
           (k == "cal" and isinstance(d.get("result"), list))
    if not good: err[key] = raw[:160].replace("\n", " "); continue
    ok[key] = raw
    err.pop(key, None)
pre, pan = {}, {}
for (k, sym, cnt), raw in ok.items():
    if k not in ("pre", "pan"): continue
    v = json.loads(raw)["last_values"]["plots"]
    for i, s in enumerate(sym.split(",")):
        if not s: continue
        g = [v.get(f"plot_{12*j+i}") for j in range(4)]
        if k == "pre": pre[s] = {"drop": 1 if g[0] == 1 else 0, "rev": g[1], "eps": g[2], "fcf": g[3]}
        else: pan[s] = {"mask": g[0], "d52h": g[1], "mcap": g[2], "bars": g[3]}
if pre: json.dump(pre, open(f"{OUT}/pre.json", "w", encoding="utf-8"))
if pan: json.dump(pan, open(f"{OUT}/pan.json", "w", encoding="utf-8"))
for (k, sym, cnt), raw in ok.items():
    if k in ("pre", "pan"): continue
    p = f"{OUT}/pine/{safe(sym)}.json" if k == "pine" else f"{OUT}/ohlcv/{safe(sym)}__{cnt}.json" if k == "ohlcv" else f"{OUT}/calendar.json"
    open(p, "w", encoding="utf-8").write(raw)
n = lambda k: sum(1 for x in ok if x[0] == k)
print(f"TVX pine {n('pine')} ohlcv {n('ohlcv')} calendar {n('cal')} prefilter {len(pre)} symbols, keep {sum(1 for x in pre.values() if not x['drop'])}, panel {len(pan)}")
for (k, sym, cnt), msg in err.items():
    if (k, sym, cnt) not in ok: print(f"FAILED {k} {sym} {cnt or ''}: {msg}")
