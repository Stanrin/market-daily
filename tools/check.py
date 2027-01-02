"""對數（用戶 2026-12-29「先搞準確」）：每朝檢查 email 之前行，睇網頁啲數互相對唔對得上。淨係讀，乜都唔改。
usage (repo root, after the text routine): python3 tools/check.py  -> prints one PROBLEM line (Cantonese) per fault, then CHECK done.
It finds numbers that disagree, missing labels and stale files. It cannot tell whether a definition is right.
Left out on purpose: COINBASE:BTCUSD (its own routine runs later)."""
import datetime, json, os, re, statistics, sys
SKIP = {"COINBASE:BTCUSD"}; bad, n = [], 0
def J(p):
    try: return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError): return None
def ok(c, msg):
    global n; n += 1
    if not c: bad.append(msg)
    return bool(c)
tk = lambda s: s.split(":")[-1]
names = lambda v: "、".join(sorted(tk(s) for s in v)[:6]) + (" 等" if len(v) > 6 else "")
day = lambda t: datetime.datetime.fromtimestamp((t / 1000 if t > 1e11 else t) - 5 * 3600, datetime.timezone.utc).date().isoformat()
near = lambda a, b, tol: a is not None and b is not None and abs(a - b) <= tol
chart = lambda s: J("charts/" + re.sub(r"[^A-Za-z0-9.]", "_", s) + ".json")

def dates(D, T, S, td):
    g = lambda o, *k: (g((o or {}).get(k[0]), *k[1:]) if len(k) > 1 else (o or {}).get(k[0])) if isinstance(o or {}, dict) else None
    for name, v in (("強勢股名單（screen.json）", g(S, "date")), ("焦點板塊總數", g(D, "pool", "date")), ("廣度", g(D, "breadth", "date")), ("風險溫度計", g(D, "gauge", "asOf")), ("板塊頁", g(D, "sectorRel", "date")),
                    ("Semi-Liquid", g(D, "smallCap", "asOf")), ("非 IT 合格", g(D, "others", "asOf")), ("細分行業標籤", g(T, "date")), ("Group move 標籤", g(T, "sync", "date")), ("延伸位", g(J("ext.json"), "date"))):
        ok(v == td, f"{name}未更新（仲係 {v}）")
    u = g(J("gap.json"), "updated") or ""; ok(u[:16] >= td + "T21:00", f"跳空高走未更新（上次 {u[:10] or '冇記錄'}）")

def lists(D, T, S, td):
    f = {x["s"] for x in D["filter"]["items"]}; H = D["history"]; H = sorted(H, key=lambda x: x["date"]); last, prev = H[-1], H[-2]
    ok(last["date"] == td and set(last["symbols"]) == f, "歷史名單最新一日同今日強勢股名單唔同")
    r = J(f"records/{td}.json"); ok(r and set(r.get("filter") or []) == f, "今日存低嘅紀錄同強勢股名單唔同")
    q = ((J("history/filter_days.json") or {}).get("days") or {}).get(td); ok(q is not None and set(q) == f, "名單日檔同今日強勢股名單唔同")
    a, b = f - set(prev["symbols"]), set(prev["symbols"]) - f; d = D["diff"]; ok(d.get("prevDate") == prev["date"] and set(d["added"]) == a and set(d["removed"]) == b, "今日新入同跌出名單嘅股數錯咗")
    X = D["smallCap"]; ok({x["s"] for x in X["items"]} == set(X["pass"]), "Semi-Liquid 細圖同名單唔同"); m = f & set(X["pass"]); ok(not m, "同時出現喺主頁同 Semi-Liquid：" + names(m))
    ok({x["s"] for x in D["others"]["items"]} >= set(D["others"]["nonIT"]), "非 IT 合格有股冇數據")

def labels(D, T, S, td):
    sub, biz = T.get("sub") or {}, T.get("biz") or {}; f = [x["s"] for x in D["filter"]["items"]]; X = D["smallCap"]
    for who, l in (("主頁", set(f) | set(D["liquid"]) | {x["s"] for x in D["mag7"]}), ("Semi-Liquid ", set(X["pass"]) | set(X["rest"]))):
        m = {s for s in l if not sub.get(s)}; ok(not m, f"{who}有股冇細分行業標籤：" + names(m)); m = {s for s in l if not biz.get(s)}; ok(not m, f"{who}有股冇底層業務：" + names(m))
    m = {x["s"] for x in D["others"]["items"] if x["s"] in D["others"]["nonIT"] and not (x.get("sub") and x.get("biz") or biz.get(x["s"]))}; ok(not m, "非 IT 合格有股冇標籤：" + names(m))
    # 2027-01-01 用戶問點避免一隻股自己一組（SNOW）：科技股嘅細分行業，全部認得嘅科技股入面要有 5 隻或以上，唔係就永遠湊唔夠 3 隻
    N = J("tools/it_names.json") or {}; t = {x["s"] for x in D["filter"]["items"] if x.get("sector") == "資訊科技"} | set(X["pass"]); u = {**(N.get("sub") or {}), **sub}; k = {}
    for s in set(N.get("it") or []) | t: k[u.get(s)] = k.get(u.get(s), 0) + 1
    m = sorted(s for s in t if u.get(s) and k[u[s]] < 5); ok(N and not m, "科技股分咗入太細嘅細分行業，湊唔成組：" + ("、".join(f"{tk(s)}（{u[s]}）" for s in m[:6]) or "讀唔到 tools/it_names.json"))
    # 2027-01-01 SN：網頁寫零售，it_names.json 寫家電，兩份標籤唔同冇人發現
    w = {**sub, **{x["s"]: x.get("sub") for x in D["others"]["items"] if x["s"] in D["others"]["nonIT"]}}; m = sorted(s for s, v in w.items() if v and (N.get("sub") or {}).get(s, v) != v)
    ok(not m, "網頁嘅細分行業同 it_names.json 唔同：" + "、".join(f"{tk(s)}（{w[s]}／{N['sub'][s]}）" for s in m[:6]))

def counts(D, T, S, td):
    sub = T.get("sub") or {}; f = [x["s"] for x in D["filter"]["items"]]; X = D["smallCap"]
    def by(l):
        o = {}
        for s in l: o[sub.get(s) or "冇標籤"] = o.get(sub.get(s) or "冇標籤", 0) + 1
        return o
    c, u = by(f), by(set(f) | set(D["liquid"])); P = {x["sub"]: x for x in D["subPerf"]}
    for k in sorted(set(P) | set(u)):
        p = P.get(k) or {}; ok(p.get("n", 0) == u.get(k, 0) and p.get("inFilter", 0) == c.get(k, 0), f"細分行業表現：{k}寫 {p.get('n', 0)} 隻（{p.get('inFilter', 0)} 隻喺名單），數返係 {u.get(k, 0)} 隻（{c.get(k, 0)} 隻）")
    for who, key, l in (("主頁", "main", c), ("Semi-Liquid ", "semi", by(X["pass"]))):
        y, o = (T.get("sync") or {}).get(key) or {}, (D.get("pool") or {}).get(key) or {}
        for k in sorted(set(y) | {k for k, v in l.items() if v >= 3}): ok((y.get(k) or {}).get("n") == l.get(k, 0), f"{who}{k} Group move 用咗 {(y.get(k) or {}).get('n')} 隻去計，名單係 {l.get(k, 0)} 隻")
        for k, v in sorted(l.items()): ok(v < 3 or o.get(k) is None or o[k] >= v, f"{who}{k} 焦點板塊寫 {v}/{o.get(k)} 隻，分母細過分子")

def prices(D, T, S, td):
    seen = set(); miss, old, diff = [], [], {}
    for x in D["market"] + D["mag7"] + D["filter"]["items"] + D["smallCap"]["items"] + D["others"]["items"]:
        s = x["s"]
        if s in SKIP or s in seen: continue
        seen.add(s); c = chart(s)
        if not c or not c.get("c"): miss.append(s); continue
        k = c["c"]
        if x.get("barDate") != td or (not s.startswith("TVC:") and day(c["t"][-1]) != td): old.append(s); continue
        for w, v, r in (("收市價", x.get("close"), k[-1]), ("今日升跌", x.get("chg"), (k[-1] / k[-2] - 1) * 100 if len(k) > 1 else None), ("20 日升跌", x.get("perf20"), (k[-1] / k[-21] - 1) * 100 if len(k) > 20 else None),
                        ("SMA50", x.get("sma50"), sum(k[-50:]) / 50 if len(k) >= 50 else None), ("SMA200", x.get("sma200"), sum(k[-200:]) / 200 if len(k) >= 200 else None)):
            if v is None or r is None: continue
            if not near(v, r, .06 if w[-2:] == "升跌" else abs(r) * .001 + .006): diff.setdefault(w, []).append(s)
    ok(not miss, "冇圖：" + names(miss)); ok(not old, "圖或者數據唔係今日：" + names(old))
    for w in ("收市價", "今日升跌", "20 日升跌", "SMA50", "SMA200"): ok(w not in diff, f"{w}同圖對唔上：" + names(diff.get(w, [])))

def near_out(D, T, S, td):
    """「留意」格「可能跌出名單」用嘅價位：每隻名單股都要有，而且名單股收市應該高過晒（低過就即係佢唔應該仲喺名單，或者價位計錯）"""
    lv = (J("ext.json") or {}).get("lv") or {}; I = D["filter"]["items"] + D["smallCap"]["items"]
    m = [x["s"] for x in I if not (isinstance(lv.get(x["s"]), list) and len(lv[x["s"]]) == 5)]; ok(not m, "「可能跌出名單」冇價位可以比：" + names(m)); lo = []
    for x in I:
        v = lv.get(x["s"]); c = x.get("close")
        if x["s"] in m or c is None: continue
        if any(p is not None and c < p * t for p, t in ([(v[0], .995), (v[1], .985), (v[2], .995)] if x.get("sma200") is not None else [(v[0], .995)])) or (v[3] > 0) != (x.get("ema21") is not None and c <= x["ema21"]): lo.append(x["s"])
    ok(not lo, "「可能跌出名單」用嘅價位同名單對唔上：" + names(lo))

def market(D, T, S, td):
    g, b = D["gauge"], D["breadth"]; h = g.get("netHist") or []; ok(h and h[-1][0] == g["asOf"] and near(h[-1][1], g["net"], .051), "溫度計總分同每日紀錄唔同")
    ok(near(sum(r["s"] * r["w"] for r in g["ratios"]), g["net"], .11), f"溫度計逐項加埋唔等於總分 {g['net']}")
    for k, w in (("s5fi", "S&P500"), ("ndfi", "NQ"), ("r2fi", "IWM")): v = (g.get(k) or {}).get("v"); ok(near(v, b.get(k), .011) and near(v, ((g.get("brHist") or {}).get(k) or [None])[-1], .06), f"{w} 廣度兩處寫得唔同")
    st = (D["brief"].get("stance") or {}).get("level"); ok(st and (J("stance.json") or {}).get(td) == st, "今日模式冇存入每日紀錄，或者兩處唔同")
    R = D["sectorRel"]; r = R["sec"] + R["tech"]; ok(len(r) == 14 and all(isinstance(x.get("br"), (int, float)) and 0 <= x["br"] <= 100 and len(x.get("b3") or []) == 3 for x in r), "板塊頁有 ETF 冇廣度"); ok(all(len(x.get("a") or []) == 3 and x.get("read") for x in r), "板塊頁有 ETF 冇波幅調整：" + names([x["s"] for x in r if not x.get("a")])); ec = {x["s"]: x["chg"] for x in D["gauge"]["etfRel"]["rows"]}; off = [x["s"] for x in r if not isinstance(x.get("chg"), (int, float)) or abs(x["chg"] - ec.get(x["s"], x["chg"])) > .05]; ok(not off, "板塊頁今日升跌冇咗，或者同主頁唔同：" + names(off))

def volume(D, T, S, td):
    """2027-01-02 用戶要求：三個指數用成交量，其他用成交額"""
    X = ("NASDAQ:NDX", "SP:SPX", "DJ:DJI"); m = [x["s"] for x in D["market"] if x["s"] in X and not (x.get("vol") and x.get("volAvg") and x.get("vr") and near(x["vol"] / x["volAvg"], x["vr"], .02) and "dv" not in x)]
    ok(not m, "指數成交量未計到：" + names(m)); m = [x["s"] for x in D["market"] + D["mag7"] + D["filter"]["items"] + D["smallCap"]["items"] + D["others"]["items"] if "vol" in x and x["s"] not in X]; ok(not m, "唔係指數但用咗成交量：" + names(m))

def strong(D, T, S, td):
    L = (J("history/list_ret.json") or {}).get("d") or {}; H = sorted(x["date"] for x in D["history"]); k = sorted(L)
    if not ok(k and k[-1] == td and L[td][0] == H[-2], "強勢股中位數未更新，或者漏咗一日"): return
    ok(all(L[b][0] == a for a, b in zip(k, k[1:])), "強勢股中位數中間斷咗"); p = L[td][0]; l = (J(f"records/{p}.json") or {}).get("filter") or []; r = []
    for s in l:
        c = chart(s); q = {day(t): v for t, v in zip(c["t"], c["c"])} if c else {}
        if q.get(p) and q.get(td): r.append((q[td] / q[p] - 1) * 100)
    ok(not r or near(statistics.median(r), L[td][1], .01), "強勢股中位數同圖對唔上")

def main():
    D, T, S = J("data.json"), J("tags.json") or {}, J("screen.json") or {}
    if not D or not D.get("tradingDate"): print("PROBLEM 讀唔到 data.json"); print("CHECK done 1 problems"); return
    td = D["tradingDate"]
    for name, f in (("日期", dates), ("名單", lists), ("標籤", labels), ("隻數", counts), ("股價", prices), ("可能跌出名單", near_out), ("大市", market), ("成交量", volume), ("強勢股中位數", strong)):
        try: f(D, T, S, td)
        except (KeyError, TypeError, IndexError, AttributeError, ValueError, ZeroDivisionError) as e: bad.append(f"{name}有一格數據唔見咗，對唔到（{type(e).__name__} {e}）")
    for x in bad: print("PROBLEM 對數：" + x)
    print("CHECK done", td, n, "checks", len(bad), "problems")
if __name__ == "__main__": main()