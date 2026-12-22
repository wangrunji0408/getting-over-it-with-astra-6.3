import json
import sys
from pathlib import Path

import numpy as np
from progress_data import geometry, progress
from scipy.spatial import cKDTree

scale = np.array([0.55, 0.55, 0.62, 0.62, 1.5, 1.5, 3, 3, 10, 10], dtype="f")


def train(names, path):
    arc = geometry()[-1]
    store = []
    hist = []
    for folder in names:
        for f in Path(folder).glob("*/*.npz"):
            d = np.load(f)
            m = json.loads(str(d["record"]))
            if not m["ok"]:
                continue
            a = d["a"]
            if len(a) < 5:
                continue
            p = a[:, :2]
            s, _k = progress(p)
            # Geometric barriers: don't reward cutting behind the rock under the beam.
            x, y = p.T
            upper = (x > 20) & (x < 45) & (y > 80) & (y < 115)
            s[upper] = (
                arc[54]
                + y[upper]
                - 108.3
                + np.where(y[upper] > 105, (43 - x[upper]) * 0.8, 0)
            )
            n = len(s)
            ix = np.arange(n)
            delta = np.stack(
                [
                    s[(ix + j).clip(max=n - 1)] - s
                    for j in [4, 8, 12, 16, 22, 28, 36, 46, 60, 80]
                ],
                axis=1,
            )
            merit = (
                0.5 * delta.max(1)
                + 0.3 * delta[:, 3:7].mean(1)
                + 0.2 * delta[:, 7:].mean(1)
            )
            ok = (merit > 2) & (delta.min(1) > -8) & (delta.max(1) < 36) & (ix < n - 4)
            if not ok.any():
                continue
            # Each observation is an action with the next five decisions available.
            steps = a[(ix[ok, None] + np.arange(6)).clip(max=n - 1)]
            store.append(steps[:, :, :10])
            hist.append(np.c_[merit[ok], steps[:, :, 20:23].reshape(len(steps), 18)])
    z = np.vstack(store)
    h = np.vstack(hist)
    print(z.shape, h.shape, flush=True)
    np.savez(path, z=z, h=h)


class Controller:
    def __init__(self, path):
        d = np.load(path)
        self.z = d["z"]
        self.h = d["h"]
        self.tree = cKDTree(self.z[:, 0] / scale)
        self.follow = 0

    def get(self, a, t, rng, style):
        if self.follow and t:
            i, k = self.follow
            if np.linalg.norm((self.z[i, k] - a[:10]) / scale) < 3.6:
                self.follow = (i, k + 1) if k < 5 else 0
                return self.h[i, 1:].reshape(6, 3)[k]
            self.follow = 0
        if rng.random() < 0.18:
            return
        dist, ids = self.tree.query(
            a[:10] / scale, k=12, distance_upper_bound=3.4 if style else 2.1
        )
        valid = dist < 10
        if not valid.any():
            return
        ids = ids[valid]
        dist = dist[valid]
        score = (
            -dist * 1.9
            + np.minimum(self.h[ids, 0], 15) * 0.23
            + rng.gumbel(size=len(ids)) * 0.65
        )
        i = ids[score.argmax()]
        self.follow = (i, 1)
        return self.h[i, 1:4]


if __name__ == "__main__":
    train(sys.argv[2:], sys.argv[1])
