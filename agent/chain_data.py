"""Extract moving waypoint transitions with the approach and exit actions."""

import itertools
import json
import sys
from pathlib import Path

import numpy as np


def moving(d, m):
    p = d["p"]
    a = d["a"]
    hits = m["hits"]
    ids = m["hit_ids"]
    for j, (t, u) in enumerate(itertools.pairwise(hits)):
        if t < 3 or u - t > 1200 or u - t < 12:
            continue
        v = np.linalg.norm(p[t] - p[t - 3]) * 40
        if v <= 1:
            continue
        h = (t + 11) // 12
        b = (u + 11) // 12
        if h >= b or h == 0 or b > len(a):
            continue
        yield ids[j], h, b, float(v), ids[j + 1]


def extract(names):
    rows = []
    idx = []
    weights = []
    labels = []
    valid = 0
    count = 0
    passes = []
    for name in names:
        for f in sorted(Path(name).glob("*/*.npz")):
            count += 1
            with np.load(f) as d:
                m = json.loads(str(d["record"]))
                if not m["ok"]:
                    continue
                valid += 1
                if len(m["hits"]) < 2:
                    continue
                a = d["a"]
                lab = np.zeros(len(a), int)
                weight = np.zeros(len(a))
                for k, h, b, v, to in moving(d, m):
                    start = max(0, h - 12)
                    lab[start:b] = k
                    weight[start:b] = np.maximum(weight[start:b], 1.0)
                    weight[h : min(b, h + 10)] = 2.0
                    passes.append([name, m["i"], m["j"], k, to, h, b, v])
                for l, u in np.flatnonzero(
                    np.diff(np.r_[False, weight > 0, False])
                ).reshape(-1, 2):
                    rows.append(a[l:u])
                    idx.append([name, m["i"], m["j"], int(l), int(u)])
                    labels.append(lab[l:u])
                    weights.append(weight[l:u])
    print(
        count,
        valid,
        len(passes),
        len(rows),
        sum(map(len, rows)),
        len({m[3] for m in passes}),
        flush=True,
    )
    if not rows:
        raise SystemExit("No moving transitions found")
    with Path("chain_data.npz").open("xb") as out:
        np.savez_compressed(
            out,
            rows=np.vstack(rows),
            labels=np.concatenate(labels),
            weights=np.concatenate(weights),
            idx=json.dumps(idx),
            passes=json.dumps(passes),
            hz=10,
        )


if __name__ == "__main__":
    extract(sys.argv[1:])
