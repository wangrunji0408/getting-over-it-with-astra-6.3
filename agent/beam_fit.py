import json
import sys
from pathlib import Path

import numpy as np


def train(out, base, roots):
    init = np.load(base + ".npz")["d"]
    rows = [init]
    for root in roots:
        for f in sorted(Path(root).glob("*/*.npz")):
            d = np.load(f)
            if not json.loads(str(d["record"]))["ok"]:
                continue
            a = d["a"]
            if len(a) < 10:
                continue
            x, y = a[:, :2].T
            score = np.zeros(len(a))
            for cutoff, v in ((36, 1.1), (31, 1.4), (26, 1.7), (21, 2.5), (16, 3.0)):
                reached = (x < cutoff) & (y > 108) & (y < 114)
                for t in np.flatnonzero(reached & ~np.r_[True, reached[:-1]]):
                    start = max(0, t - 165)
                    if t < 4 or reached[start:t].any():
                        continue
                    start += (
                        max(
                            np.flatnonzero(
                                (y[start:t] < 99) | (x[start:t] < cutoff - 1)
                            ),
                            default=-1,
                        )
                        + 1
                    )
                    if t == start:
                        continue
                    score[start:t] = np.maximum(
                        score[start:t], v + np.exp(-np.arange(t - start, 0, -1) / 55)
                    )
            ix = np.flatnonzero((x > 18) & (y > 99) & (y < 114) & (score > 0))
            if len(ix):
                rows.append(
                    np.c_[
                        a[ix, :10],
                        a[ix, 20:23],
                        np.ones(len(ix)),
                        score[ix],
                        np.diff(np.r_[ix, len(a)]) == 1,
                    ].astype("f")
                )
    print("beam", sum(map(len, rows[1:])))
    np.savez(out, d=np.vstack(rows))


if __name__ == "__main__":
    train(sys.argv[1], sys.argv[2], sys.argv[3:])
