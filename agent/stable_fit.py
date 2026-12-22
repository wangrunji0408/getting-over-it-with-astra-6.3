"""Learn state-action chains that cross a bottleneck without falling below its entrance."""

import json
import sys
from pathlib import Path

import numpy as np
from gate import stage


def fit(name, roots):
    rows = []
    for root in roots:
        for f in sorted(Path(root).glob("*/*.npz")):
            d = np.load(f)
            if not json.loads(str(d["record"]))["ok"]:
                continue
            a = d["a"]
            if len(a) < 15:
                continue
            x, y = a[:, :2].T
            if y.max() < 100 or y.min() > 220:
                continue
            s = np.array([stage(u, v) for u, v in a[:, :2].astype(float)])
            s[(x >= 0) & (x < 8) & (y >= 120) & (y < 125)] = 4
            val = np.zeros(len(s))
            for g, land, first, window in [
                (3, (x < 13) & (y > 108) & (y < 114), 1, 160),
                (5, (x < -6) & (y > 111) & (y < 119), 2, 140),
                (8, (x < -4) & (y >= 132), 4, 170),
                (10, (x > 9) & (y > 125) & (y < 128), 6, 130),
                (12, (x > 18) & (y >= 133) & (y < 142), 9, 100),
                (14, (x > 18) & (y >= 151) & (y < 160), 10, 150),
                (16, (x < 4) & (y >= 162) & (y < 168), 12, 150),
                (17, (x < 4) & (y >= 176) & (y < 182), 14, 180),
                (19, (x > 3) & (y >= 188) & (y < 198), 16, 150),
                (21, (x > 11) & (y > 209) & (y < 215), 17, 180),
                (23, (x > 25) & (y > 217) & (y < 225), 19, 170),
                (26, (x > 55) & (y > 232), 21, 180),
            ]:
                if not land.any():
                    continue
                for t in np.flatnonzero(land & ~np.r_[True, land[:-1]]):
                    if t + 7 >= len(a) or s[t : t + 8].min() < g - 1:
                        continue
                    lo = max(0, t - window)
                    bad = np.flatnonzero(
                        (s[lo:t] < first) | (s[lo:t] >= g + 1) | land[lo:t]
                    )
                    if len(bad):
                        lo += bad[-1] + 1
                    if lo >= t:
                        continue
                    q = s[lo:t]
                    w = (g - q) * 0.7 + 1.25 * np.exp(-np.arange(t - lo, 0, -1) / 55)
                    val[lo:t] = np.maximum(val[lo:t], w)
            ix = np.flatnonzero((val > 1.42) & (s > 0))
            if len(ix):
                rows.append(
                    np.c_[
                        a[ix, :10],
                        a[ix, 20:23],
                        s[ix],
                        val[ix],
                        np.diff(np.r_[ix, len(a)]) == 1,
                    ].astype("f")
                )
    z = np.vstack(rows)
    print(z.shape, np.bincount(z[:, 13].astype(int)))
    np.savez(name, d=z)


if __name__ == "__main__":
    fit(sys.argv[1], sys.argv[2:])
