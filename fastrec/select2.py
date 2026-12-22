from collections import deque
from pathlib import Path

import controller as c
import numpy as np
from scipy.spatial import cKDTree


class Fast(c.Optimist):
    def __init__(self, seed):
        super().__init__(seed)
        self.fast_chain = None
        self.recent = deque(maxlen=16)
        self.escape_left = 0
        self.escape_count = 0
        self.last_tick = -12
        d = np.load(
            Path(__file__).resolve().parents[1] / "models/general/sprint63/route.npz"
        )
        self.bank = d["d"]
        self.keys = d["k"]
        self.nt = cKDTree(self.bank[self.keys, :10] / c.scale)

    def get(self, a, t, rng, style):
        x, y = a[:2]
        if t == 0 or t - self.last_tick != 12 or y > 355:
            self.recent.clear()
            self.escape_left = self.escape_count = 0
        self.last_tick = t
        if y <= 355:
            self.recent.append(a[:4].copy())
            if len(self.recent) == 16 and not self.escape_left:
                span = np.ptp(self.recent, axis=0)
                if np.linalg.norm(span[:2]) < 0.12 and np.linalg.norm(span[2:]) < 0.18:
                    self.fast_chain = self.follow = self.chain = self.cross.follow = (
                        None
                    )
                    self.base.follow = self.elite.follow = self.cool = self.free = (
                        self.reset_left
                    ) = 0
                    self.escape_count += 1
                    self.escape_left = 10
                    self.heading = np.arctan2(a[3], a[2])
                    print("unstick", t / 120, x, y, self.escape_count, flush=True)
                elif np.linalg.norm(span[:2]) > 1:
                    self.escape_count = 0
            if self.escape_left and t != 21600:
                # Release the existing contact, then sweep past it. Reverse on retries.
                i = 10 - self.escape_left
                self.escape_left -= 1
                self.recent.clear()
                angle = (
                    self.heading
                    + np.pi
                    + max(0, i - 2) * (0.74 if self.escape_count % 2 else -0.74)
                )
                return 3.75 * np.cos(angle), 3.75 * np.sin(angle), 3.6
        if t in (0, 21600) or y > 355:
            self.fast_chain = None
            return super().get(a, t, rng, style)
        if t < 21600:
            prob, limit, temp, gain, weight, k, dist, span = (
                0.88,
                1.9,
                0.18,
                0.15,
                0.42,
                24,
                2.4,
                14,
            )
        else:
            if not (y < 174 or 258 < y < 276):
                self.fast_chain = None
                return super().get(a, t, rng, style)
            prob, limit, temp, gain, weight, k, dist, span = (
                0.80,
                1.45,
                0.11,
                0.12,
                0.45,
                16,
                1.05,
                11,
            )
        if self.fast_chain:
            i, n = self.fast_chain
            r = self.bank[i]
            if n < span and np.linalg.norm((r[:10] - a[:10]) / c.scale) < limit:
                self.fast_chain = (i + 1, n + 1) if r[15] else None
                u = r[10:13].copy()
                u[:2] += gain * (r[:2] - a[:2])
                return u
        self.fast_chain = None
        if prob and (t >= 21600 or rng.random() < prob):
            d, j = self.nt.query(a[:10] / c.scale, k=k, distance_upper_bound=dist)
            keep = d < dist
            if t >= 21600:
                keep[keep] = self.bank[self.keys[j[keep]], 14] > 1.85
            if keep.any() and (t < 21600 or rng.random() < prob):
                idx = self.keys[j[keep]]
                r = self.bank[idx]
                score = weight * r[:, 14] - d[keep] + temp * rng.gumbel(size=len(idx))
                i = idx[score.argmax()]
                self.follow = self.chain = self.cross.follow = None
                self.fast_chain = (i + 1, 1) if self.bank[i, 15] else None
                return self.bank[i, 10:13]
        return super().get(a, t, rng, style)
