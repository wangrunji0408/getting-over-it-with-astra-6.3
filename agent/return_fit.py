import json
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import maximum_filter1d, minimum_filter1d


def fit(model, base, folders):
    rows = [np.load(base + ".npz")["d"]]
    for root in folders:
        for f in sorted(Path(root).glob("*/*.npz")):
            d = np.load(f)
            meta = json.loads(str(d["record"]))
            if not meta["ok"] or meta["i"] == 52:
                continue
            a = d["a"]
            if len(a) < 25:
                continue
            x, y = a[:, :2].T
            k = np.select(
                [
                    y < 50,
                    y < 63,
                    y < 78,
                    (y < 84) & (x < 33),
                    y < 88,
                    y < 95,
                    y < 102,
                    y < 107,
                    (x > 31) & (y < 113),
                ],
                np.arange(9),
                9,
            )
            floor = minimum_filter1d(k, 6, origin=-3, mode="nearest")
            val = np.zeros(len(a))
            for n in [24, 55, 100, 160]:
                v = maximum_filter1d(floor, n, origin=-(n // 2), mode="nearest") - k
                val = np.maximum(val, v * 0.8 + np.log(160 / n) * 0.27)
            ok = (
                (val >= 1)
                & (x > 14)
                & (y >= 50)
                & (y < 102)
                & (np.arange(len(k)) < len(k) - 5)
            )
            ix = np.flatnonzero(ok)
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
    print(sum(map(len, rows[1:])), flush=True)
    np.savez(model, d=np.vstack(rows))


if __name__ == "__main__":
    fit(sys.argv[1], sys.argv[2], sys.argv[3:])
