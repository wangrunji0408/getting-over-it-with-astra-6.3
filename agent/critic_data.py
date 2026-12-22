import json
import sys
from pathlib import Path

import numpy as np
from gate import stage


def build(name, folders):
    rows = []
    for root in folders:
        for f in sorted(Path(root).glob("*/*.npz")):
            d = np.load(f)
            if not json.loads(str(d["record"]))["ok"]:
                continue
            a = d["a"]
            if len(a) < 40:
                continue
            x, y = a[:, :2].T
            k = np.array([stage(u, v) for u, v in a[:, :2].astype(float)])
            ix = np.flatnonzero(
                (y > 105) & (y < 358) & (np.arange(len(y)) < len(y) - 12)
            )
            if not len(ix):
                continue
            # Multi-scale outcomes: prefer climbing with forward displacement and avoid losing a ledge.
            score = k * 0.7 + 0.073 * y
            score -= (
                0.058
                * x
                * ((y < 117) | ((y > 160) & (y < 168)) | ((y > 258) & (y < 272)))
            )
            score += 0.045 * x * ((y >= 126) & (y < 134))
            q = np.minimum(ix[:, None] + [4, 8, 14, 23, 37, 58], len(y) - 1)
            ret = (score[q] - score[ix, None]).clip(-3, 3)
            loss = (y[q] - y[ix, None] < -7).astype(float)
            rows.append(
                np.c_[
                    a[ix, :10],
                    a[ix, 20:23],
                    np.mean(ret[:, :3], 1),
                    np.mean(ret[:, 3:], 1),
                    loss.max(1),
                ].astype("f")
            )
    z = np.vstack(rows)
    print(z.shape, flush=True)
    np.savez_compressed(name, a=z.astype("f2"))


if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2:])
