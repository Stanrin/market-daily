"""Decode the 「IND CODE」 Pine outputs (2026-12-12) into backtests/group_industry.json.

IND CODE (USER;e2fda93acb194b4683a2078d1bd273ee, source backtests/ind_code.pine) gives 40 symbols per batch:
plot_0 = batch number; plot_i = symbol i; bar k from the last = characters 3k..3k+2, each 2 digits = index in A + 1, 00 = end; -1 = symbol not readable.
The runs came back inline, so this script reads them out of the Claude Code session log (.jsonl).

Usage: py -I ind_decode.py <session .jsonl>
"""
import json, os, sys

A = " ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz&/-,.'()0123456789:"
HERE = os.path.dirname(os.path.abspath(__file__))


def texts(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for v in o.values():
            yield from texts(v)
    elif isinstance(o, list):
        for v in o:
            yield from texts(v)


def decode(vals):
    out = []
    for v in reversed(vals):
        if v is None:
            break
        v = int(round(v))
        if v < 0:
            return None
        for c in (v // 10000, (v // 100) % 100, v % 100):
            if c == 0:
                return "".join(out)
            out.append(A[c - 1])
    return "".join(out)


def main(log):
    uni = json.load(open(os.path.join(HERE, "churn_universe.json"), encoding="utf-8"))
    got = {}
    for line in open(log, encoding="utf-8"):
        if "IND CODE" not in line or "plot_40" not in line:
            continue
        try:
            rec = json.loads(line)
        except Exception:
            continue
        for t in texts(rec):
            if not t.startswith("{") or '"IND CODE"' not in t:
                continue
            try:
                r = json.loads(t)
            except Exception:
                continue
            if not r.get("success") or "values" not in r:
                continue
            pl = r["values"]["plots"]
            b = int(pl["plot_0"][-1])
            for i in range(40):
                k = b * 40 + i
                if k >= len(uni) or f"plot_{i + 1}" not in pl:
                    continue
                got[uni[k]] = decode(pl[f"plot_{i + 1}"])
    miss = [s for s in uni if s not in got]
    bad = sorted(s for s, v in got.items() if not v)
    ind = {s: v for s, v in got.items() if v}
    json.dump(ind, open(os.path.join(HERE, "group_industry.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)
    cnt = {}
    for v in ind.values():
        cnt[v] = cnt.get(v, 0) + 1
    print(f"decoded {len(ind)}/{len(uni)}; unreadable {bad}; not fetched {len(miss)} {miss[:10]}")
    print(f"industries {len(cnt)}; with >=4 members {sum(c >= 4 for c in cnt.values())}")
    for k, c in sorted(cnt.items(), key=lambda x: -x[1])[:25]:
        print(f"  {c:3d} {k}")


if __name__ == "__main__":
    main(sys.argv[1])
