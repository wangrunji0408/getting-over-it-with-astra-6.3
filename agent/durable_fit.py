import json
import sys
from pathlib import Path

import numpy as np
from gate import stage
from scipy.ndimage import maximum_filter1d, minimum_filter1d


def fit(path, roots):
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
            if y.max() < 125:
                continue
            s = np.array([stage(u, v) for u, v in a[:, :2].astype(float)], dtype=float)
            s[(x < 9) & (y > 125) & (y < 132) & (x > 0)] = 9
            s[(x > 18) & (y > 146) & (y < 151)] = 13.5
            s[(x < 1) & (y > 169) & (y < 174)] = 16.5
            s[(x < 4) & (y > 179) & (y < 182)] = 17.5
            s[(x > 18) & (x < 28) & (y > 215) & (y < 222)] = 22.9
            s[(x > 31) & (y > 217) & (y < 221)] = 23.1
            floor = minimum_filter1d(s, 10, origin=-5, mode="nearest")
            val = np.zeros(len(a))
            for n in [30, 60, 120, 200]:
                peak = maximum_filter1d(floor, n, origin=-(n // 2), mode="nearest")
                future = minimum_filter1d(s, n // 2, origin=-(n // 4), mode="nearest")
                reward = (peak - s).clip(0, 5) - 0.6 * (s - future - 0.5).clip(0, 4)
                val = np.maximum(val, reward + 0.45 * np.log(200 / n))
            # Never imitate a downward exit, even if a previous checkpoint is regained much later.
            ix = np.flatnonzero(
                (s >= 7) & (y < 358) & (val >= 1.5) & (np.arange(len(s)) < len(s) - 6)
            )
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
    print(len(z), np.bincount(z[:, 13].astype(int)), flush=True)
    np.savez(path, d=z)


if __name__ == "__main__":
    fit(sys.argv[1], sys.argv[2:])
