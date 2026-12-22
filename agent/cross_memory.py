import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from episodic import scale
from scipy.spatial import cKDTree


# Irreversible milestone crossings: reward entering the landing region, not vertical speed.
def traincross(names, path):
    allrows = []
    labels = []
    for folder in names:
        for f in sorted(Path(folder).glob("*/*.npz")):
            d = np.load(f)
            m = json.loads(str(d["record"]))
            if not m["ok"]:
                continue
            a = d["a"]
            if len(a) < 10:
                continue
            x, y = a[:, :2].T
            goals = [
                (x < 25) & (y > 108),
                (x < -5) & (y > 114),
                (y > 130) & (x < -8),
                (x > 5) & (y > 131) & (y < 146),
                (x > 18) & (y > 131) & (y < 145),
                (y > 151) & (x > 15),
                (y > 165) & (x > 10),
                (x < 0) & (y > 175),
                (y > 186),
                (y > 208),
                (y > 237),
                (y > 257),
                (x < 50) & (y > 258) & (y < 275),
                (x < 19) & (y > 258) & (y < 275),
                (x < 12) & (y > 276),
                (x > 17) & (y > 280),
                (y > 310),
                (y > 340),
                (y > 358),
                (y > 470),
            ]
            use = np.zeros(len(a), int)
            for g, inside in enumerate(goals, 1):
                for t in np.flatnonzero(inside & ~np.r_[True, inside[:-1]]):
                    start = max(0, t - 95)
                    if t < 5 or np.any(inside[start:t]):
                        continue
                    if np.linalg.norm(a[t, :2] - a[start:t, :2], axis=1).max() < 4:
                        continue
                    use[start:t] = g
            ix = np.flatnonzero(use)
            if len(ix):
                allrows.append(a[np.minimum(ix[:, None] + np.arange(14), len(a) - 1)])
                labels.extend(use[ix])
    print("transitions", len(labels), Counter(labels), flush=True)
    a = np.vstack(allrows)
    np.savez(path, z=a[:, :, :10], h=a[:, :, 20:23], labels=labels)


class Cross:
    def __init__(self, name):
        d = np.load(name)
        self.z = d["z"]
        self.h = d["h"]
        self.lab = d["labels"]
        self.tree = cKDTree(self.z[:, 0] / scale)
        self.follow = None

    def act(self, a, t, rng):
        if self.follow and t:
            i, k = self.follow
            if np.linalg.norm((self.z[i, k] - a[:10]) / scale) < 4.6:
                self.follow = (i, k + 1) if k < 13 else None
                return self.h[i, k]
        self.follow = None
        if rng.random() < 0.15:
            return
        dist, ids = self.tree.query(a[:10] / scale, k=8, distance_upper_bound=3.6)
        keep = dist < 4
        if not keep.any():
            return
        i = ids[keep][np.argmin(dist[keep] - 0.5 * rng.gumbel(size=sum(keep)))]
        self.follow = i, 1
        return self.h[i, 0]


if __name__ == "__main__":
    traincross(sys.argv[2:], sys.argv[1])
