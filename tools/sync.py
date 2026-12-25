"""Group move needs price co-movement too (the user, 2026-12-26; backtests/2026-12-26-group-sync-label.md).
For every sub-sector with 3 or more names on a list: the average correlation of each two names' daily returns over the last 60 bars, after taking out the market (VOO) part.
A label starts at 0.30 or more and stays until it falls below 0.20 (state = the tags.json of the last commit). A pair needs 20 common bars.
"odd" (the user, 2026-12-26) = members of a labelled group whose own average with the other members is below 0.20: the page names them, so the label is not read as "all of them".
usage (repo root, after tags.json is written): python3 tools/sync.py  -> adds "sync" to tags.json, prints one SYNC line per group."""
import json, re, subprocess, sys
W, MINB, ON, OFF = 60, 20, .30, .20

def rets(s):
    try: c = json.load(open("charts/" + re.sub(r"[^A-Za-z0-9.]", "_", s) + ".json", encoding="utf-8"))
    except (OSError, ValueError): return {}
    return {c["t"][k]: c["c"][k] / c["c"][k - 1] - 1 for k in range(1, len(c["t"])) if c["c"][k] and c["c"][k - 1]}

def resid(r, m, ts):
    a, b = [r[t] for t in ts], [m[t] for t in ts]; n = len(ts); ma, mb = sum(a) / n, sum(b) / n
    a, b = [x - ma for x in a], [x - mb for x in b]; vb = sum(y * y for y in b); k = sum(x * y for x, y in zip(a, b)) / vb if vb else 0
    return [x - k * y for x, y in zip(a, b)]

def pair(x, y, m):
    ts = sorted(set(x) & set(y) & set(m))[-W:]
    if len(ts) < MINB: return None
    p, q = resid(x, m, ts), resid(y, m, ts); d = (sum(v * v for v in p) * sum(v * v for v in q)) ** .5
    return sum(u * v for u, v in zip(p, q)) / d if d else None

def old_state(day):
    try: o = json.loads(subprocess.run(["git", "show", "HEAD:tags.json"], capture_output=True, check=True).stdout.decode("utf-8")).get("sync")
    except (OSError, ValueError, subprocess.CalledProcessError): o = None
    if not o: return {}
    if o.get("date") == day: return o.get("prev") or {}          # same day again: use the state of the day before
    return {k: [u for u, x in (o.get(k) or {}).items() if x.get("on")] for k in ("main", "semi", "oth")}

def main():
    D, T = json.load(open("data.json", encoding="utf-8")), json.load(open("tags.json", encoding="utf-8")); sub, day = T.get("sub") or {}, D["tradingDate"]
    X, O = D.get("smallCap") or {}, D.get("others") or {}; ob = {i["s"]: i.get("sub") for i in O.get("items") or []}
    L = {"main": [(i["s"], sub.get(i["s"])) for i in (D.get("filter") or {}).get("items") or []],
         "semi": [(s, sub.get(s)) for s in (X.get("pass") or [])] if X.get("asOf") == day else [],
         "oth": [(s, ob.get(s)) for s in O.get("nonIT") or []]}
    m, prev, R, out = rets("AMEX:VOO"), old_state(day), {}, {"date": day}
    if not m: sys.exit("SYNC ERROR: charts/AMEX_VOO.json missing or empty")
    for k, l in L.items():
        g = {}; out[k] = {}
        for s, u in l:
            if u: g.setdefault(u, []).append(s)
        for u, v in g.items():
            if len(v) < 3: continue
            for s in v:
                if s not in R: R[s] = rets(s)
            q = {(a, b): pair(R[a], R[b], m) for i, a in enumerate(v) for b in v[:i]}; c = [z for z in q.values() if z is not None]
            # at least half of the pairs must have enough bars, otherwise no judgement
            a = round(sum(c) / len(c), 2) if c and 2 * len(c) >= len(v) * (len(v) - 1) / 2 else None
            on = a is not None and a >= (OFF if u in (prev.get(k) or []) else ON)
            own = lambda s: [z for p, z in q.items() if s in p and z is not None]
            odd = [s for s in v if on and 2 * len(own(s)) >= len(v) - 1 and sum(own(s)) / len(own(s)) < OFF]
            out[k][u] = dict({"n": len(v), "c": a, "on": on}, **({"odd": odd} if odd else {})); print("SYNC", k, u, len(v), a, "on" if on else "off", *odd)
    out["prev"] = prev; T["sync"] = out
    with open("tags.json", "w", encoding="utf-8", newline="") as f: json.dump(T, f, ensure_ascii=False, separators=(",", ":"))
    print("SYNC done", day, sum(len(out[k]) for k in L), "groups")

if __name__ == "__main__": main()
