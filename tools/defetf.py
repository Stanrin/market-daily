import sys, json, re, zipfile, datetime, xml.etree.ElementTree as ET
# 2026-12-14 (user request): which stocks XLU / XLV / XLP really hold, for the red ETF tag on the Filter and Liquid lists.
# usage: python3 tools/defetf.py <out defetf.json> <XLU.xlsx> <XLV.xlsx> <XLP.xlsx>
# The xlsx files are SSGA's daily holdings files:
#   https://www.ssga.com/library-content/products/fund-data/etfs/us/holdings-daily-us-en-<xlu|xlv|xlp>.xlsx
# Writes the file only when all three parse and each has at least 15 stock tickers; otherwise exits 1 and leaves it unchanged.
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}

def rows_of(path):
    z = zipfile.ZipFile(path)
    ss = []
    if "xl/sharedStrings.xml" in z.namelist():
        ss = ["".join(t.itertext()) for t in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS)]
    sheet = sorted(n for n in z.namelist() if n.startswith("xl/worksheets/sheet"))[0]
    out = []
    for r in ET.fromstring(z.read(sheet)).iter("{%s}row" % NS["m"]):
        vals = []
        for c in r.findall("m:c", NS):
            v, isx = c.find("m:v", NS), c.find("m:is", NS)
            if c.get("t") == "s" and v is not None: vals.append(ss[int(v.text)])
            elif isx is not None: vals.append("".join(isx.itertext()))
            else: vals.append(v.text if v is not None else "")
        out.append([x.strip() for x in vals])
    return out

def parse(path, etf):
    rows = rows_of(path)
    tick = next((r[1] for r in rows if len(r) > 1 and r[0].lower().startswith("ticker symbol")), "")
    if tick.upper() != etf: raise SystemExit(f"STOP: {path} is {tick!r}, expected {etf}")
    asof = next((r[1] for r in rows if len(r) > 1 and r[0].lower().startswith("holdings")), "")
    m = re.search(r"(\d{1,2}-[A-Za-z]{3}-\d{4})", asof)
    asof = datetime.datetime.strptime(m.group(1), "%d-%b-%Y").strftime("%Y-%m-%d") if m else ""
    hdr = next(i for i, r in enumerate(rows) if any(x.lower() == "ticker" for x in r))
    ti = [x.lower() for x in rows[hdr]].index("ticker")
    tk = [r[ti] for r in rows[hdr + 1:] if len(r) > ti and re.fullmatch(r"[A-Z]{1,5}(\.[A-Z])?", r[ti])]
    if len(tk) < 15: raise SystemExit(f"STOP: {etf} has only {len(tk)} tickers")
    return asof, tk

out, files = sys.argv[1], dict(zip(("XLU", "XLV", "XLP"), sys.argv[2:5]))
res = {e: parse(f, e) for e, f in files.items()}
o = {"asOf": max(a for a, _ in res.values()), "source": "SSGA daily holdings files", **{e: t for e, (_, t) in res.items()}}
json.dump(o, open(out, "w", encoding="utf-8"), separators=(",", ":"))
print("defetf", o["asOf"], " ".join(f"{e} {len(o[e])}" for e in ("XLU", "XLV", "XLP")))
