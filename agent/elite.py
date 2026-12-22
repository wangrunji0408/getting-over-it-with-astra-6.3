import json
import sys
from pathlib import Path

import numpy as np
from progress_data import progress


def distill(names):
    x = []
    v = []
    for name in names:
        for f in Path(name).glob("*/*.npz"):
            d = np.load(f)
            m = json.loads(str(d["record"]))
            if not m["ok"]:
                continue
            a = d["a"]
            if len(a) < 5:
                continue
            p = a[:, :2]
            s, _k = progress(p)
            n = len(s)
            ix = np.arange(n)
            # Score later sustained progress, bounded to avoid credit for projection discontinuities.
            step = np.minimum(
                ix[:, None] + np.array([4, 10, 18, 25, 32, 40, 52, 66, 80, 100]), n - 1
            )
            ret = s[step] - s[:, None]
            gain = np.clip(ret, -20, 28)
            w = (
                0.5 * gain[:, :6].max(1)
                + 0.3 * gain[:, 3:7].mean(1)
                + 0.2 * gain[:, 7:].mean(1)
            )
            ok = (w > 3.6) & (ix < n - 6) & (ret.max(1) < 44) & (ret.min(1) > -10)
            if not ok.any():
                continue
            z = a[ix[ok, None] + np.arange(6)]
            x.append(z[:, :, :10])
            v.append(np.c_[w[ok], z[:, :, 20:23].reshape(len(z), -1)])
    z = np.vstack(x)
    h = np.vstack(v)
    print("samples", len(z), flush=True)
    np.savez("elites.npz", z=z, h=h)


if __name__ == "__main__":
    distill(sys.argv[1:])
