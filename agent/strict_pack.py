"""Validate ordered waypoint hits and pack the decisions leading up to them."""

import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

points = json.loads(Path("points191.json").read_text())
xy = np.array([[v["x"], v["y"]] for v in points])
rad = np.array([v["radius"] for v in points])
rows = []
idx = []
seen = set()
for root in sys.argv[1:]:
    hits = Counter()
    valid = 0
    for f in sorted(Path(root).glob("*/*.npz")):
        with np.load(f) as d:
            m = json.loads(str(d["record"]))
            if not m["ok"]:
                continue
            valid += 1
            if not m["hits"]:
                continue
            p = d["p"]
            a = d["a"]
            i = m["i"]
            prev = 0
            for k, t in zip(m["hit_ids"], m["hits"]):
                h = (prev + 11) // 12
                b = (t + 11) // 12
                assert k == i + 1 and np.linalg.norm(p[t] - xy[i]) < rad[i] + 1e-4
                if b > h and np.linalg.norm(p[prev] - xy[i]) > rad[i]:
                    v = a[h:b]
                    assert (
                        np.isfinite(v).all()
                        and np.max(
                            np.linalg.norm(v[:, :2] + v[:, 18:20] - xy[i], axis=1)
                        )
                        < 0.001
                    )
                    key = (i, np.round(v, 4).tobytes())
                    if key not in seen:
                        seen.add(key)
                        hits[i] += 1
                        rows.append(v)
                        idx.append([i, len(v), m["i"], m["j"], prev, t])
                prev = t
                i = k
    print(root, valid, sum(hits.values()), sorted(hits.items()))
if not rows:
    raise SystemExit("No verified hits found")
with Path("strict_add.npz").open("xb") as out:
    np.savez_compressed(out, idx=idx, rows=np.vstack(rows), hz=10)
print(sum(map(len, rows)))
