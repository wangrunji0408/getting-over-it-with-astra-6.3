import json
import sys
from pathlib import Path

import numpy as np
from gate import stage


# Value of the next stable foothold, conditioned on the approach from below.
def fit(name, roots):
    rows = []
    for root in roots:
        for f in sorted(Path(root).glob("*/*.npz")):
            d = np.load(f)
            if not json.loads(str(d["record"]))["ok"]:
                continue
            a = d["a"]
            if len(a) < 10:
                continue
            x, y = a[:, :2].T
            if y.max() < 114:
                continue
            k = np.array([stage(u, v) for u, v in a[:, :2].astype(float)])
            val = np.zeros(len(k))
            # crossing index, landing, earliest approach, credit horizon
            for b, land, low, h in [
                (6, (x < -6) & (y > 115) & (y < 121), 2, 180),
                (8, (x < -6) & (y > 130) & (y < 140), 5, 130),
                (10, (x > 8) & (y > 125) & (y < 128), 7, 150),
                (12, (x > 18) & (y > 132) & (y < 145), 9, 150),
                (14, (x > 17) & (y > 151) & (y < 159), 10, 160),
                (16, (x < 4) & (y > 162) & (y < 166), 12, 200),
                (17, (x < 2) & (y > 174) & (y < 180), 14, 210),
                (19, (x > 1) & (y > 190) & (y < 200), 16, 140),
                (21, y > 209, 17, 160),
                (28, y > 258, 22, 150),
                (32, (x < 31) & (y > 258) & (y < 272), 28, 210),
                (35, (x < 15) & (y > 274) & (y < 279), 31, 150),
                (36, (x > 18) & (y > 281), 33, 140),
                (41, y > 320, 35, 140),
                (46, y > 358, 40, 210),
            ]:
                if not land.any():
                    continue
                for t in np.flatnonzero(land & ~np.r_[True, land[:-1]]):
                    l = max(0, t - h)
                    if t < 6 or np.any(land[l:t]):
                        continue
                    q = k[l:t]
                    # Discard any earlier actions before falling out of the region.
                    start = (
                        max(np.flatnonzero((q < low) | (q >= b + 1)), default=-1) + 1
                    )
                    l += start
                    if l >= t:
                        continue
                    q = k[l:t]
                    v = (
                        1
                        + np.minimum(3, b - q) * 0.55
                        + np.exp(-np.arange(t - l, 0, -1) / 50)
                    )
                    val[l:t] = np.maximum(val[l:t], v)
            ix = np.flatnonzero((val > 1) & (k > 0))
            if len(ix):
                rows.append(
                    np.c_[
                        a[ix, :10],
                        a[ix, 20:23],
                        k[ix],
                        val[ix],
                        np.diff(np.r_[ix, len(a)]) == 1,
                    ].astype("f")
                )
    z = np.vstack(rows)
    print(len(z), np.bincount(z[:, 13].astype(int)))
    np.savez(name, d=z)


if __name__ == "__main__":
    fit(sys.argv[1], sys.argv[2:])
