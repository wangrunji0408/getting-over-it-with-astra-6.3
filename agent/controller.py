from pathlib import Path

import numpy as np
from critic import predict
from episodic import scale

WEIGHTS = Path(__file__).resolve().parents[1] / "weights"
strength = 1.4
bottom = 105
# Seven deployed settings from the offline search. Fields: probability, follow
# limit, temperature, reward weight, risk weight, neighbors, correction, bank.
REGIONS = (
    (0.93, 2.0, 0.11, 0.4, 1.6, 8, 0.5, 2),
    (
        1.0,
        1.2668341144914217,
        0.3385503484256085,
        1.046872504197996,
        2.703831010000421,
        24,
        0.22100812402189876,
        1,
    ),
    (
        1.0,
        0.6348599365781316,
        0.24024264120731872,
        1.2395146706341094,
        3.049279444232494,
        72,
        -0.07490156428335559,
        1,
    ),
    (
        1.0,
        0.7530463984484376,
        0.1567623134146342,
        1.2158363666447107,
        1.0964547187658558,
        12,
        0.026020943425840992,
        2,
    ),
    (
        0.9456721915158236,
        1.207615674307605,
        0.15505851849703337,
        0.6722334764647575,
        0.8526579724672024,
        72,
        0.009522410143551062,
        2,
    ),
    (1.0, 1.2, 0.24, 0.8, 2.6, 24, 0.25, 1),
    (0.99, 1.2, 0.24, 0.8, 1.6, 56, 0.0, 2),
)


def region(x, y):
    if not 105 < y < 357.9:
        return None
    if y < 125:
        return REGIONS[0]
    if y < 160:
        return REGIONS[1] if x < 8 and y < 145 else REGIONS[2]
    if y < 177:
        return REGIONS[3]
    if y < 212:
        return REGIONS[4]
    if y < 258:
        return None
    return REGIONS[5] if y < 316 else REGIONS[6]


class Adapt:
    def get(self, a, t, rng, style):
        if not t:
            self.history.clear()
            self.stuck = False
            self.cool = 0
            self.base.follow = self.elite.follow = 0
        self.history.append(a[:2].copy())
        x, y = a[:2]
        if t % 120 == 0 and len(self.history) == 65:
            self.stuck = np.linalg.norm(np.ptp(self.history, axis=0)) < 3
        if self.stuck and t % 120 == 0:
            self.cool = rng.integers(6, 18)
            self.center = rng.uniform(-3.14, 3.14)
            self.vel = rng.choice([-1, 1]) * rng.uniform(0.4, 1.3)
        if self.cool > 0:
            self.cool -= 1
            self.center += self.vel
            return 3.6 * np.cos(self.center), 3.6 * np.sin(self.center), 3.0
        if y < 105 and x < 1 and y > 92 and t % 360 < 240:
            return (-2.8 if x > -2 else 2.8), -3, 3
        if y < 111 and x > 22:
            return self.base.get(a, t, rng, style)
        if self.elite.follow or rng.random() < 0.8:
            choice = self.elite.get(a, t, rng, 1)
            if choice is not None:
                self.base.follow = 0
                return choice
        return self.base.get(a, t, rng, style)


class Trip(Adapt):
    def get(self, a, t, rng, style):
        x, y = a[:2]
        if y > 105 and (y > 111 or x > 20 or x < 2):
            u = self.cross.act(a, t, rng)
            if u is not None:
                self.base.follow = self.elite.follow = 0
                return u
        return super().get(a, t, rng, style)


class Gate(Trip):
    def get(self, a, t, rng, style):
        if t == 0:
            self.positions = []
            self.free = 0
            self.chain = self.cross.follow = None
            self.history.clear()
            self.stuck = False
            self.cool = 0
            self.base.follow = self.elite.follow = 0
        if t <= 1860 * 12:
            return super().get(a, t, rng, 1 if t <= 1800 * 12 else style)
        x, y = a[:2]
        upper = 1 if 126 <= y < 358 else 0
        if bottom <= y < 218:
            upper = 2
        if upper != self.upper:
            self.chain = None
        self.upper = upper
        self.rows, self.tree = (self.low, self.high, self.safe)[upper]
        self.positions.append((x, y))
        if len(self.positions) == 60:
            if np.linalg.norm(np.ptp(self.positions, axis=0)) < 2.8:
                self.chain = self.cross.follow = None
                self.free = int(rng.integers(8, 19))
                self.angle = rng.uniform(-3.14, 3.14)
                self.speed = rng.choice([-1, 1]) * rng.uniform(0.6, 1.4)
            self.positions = []
        if self.free:
            self.free -= 1
            self.angle += self.speed
            return 3.5 * np.cos(self.angle), 3.5 * np.sin(self.angle), 3.4
        if (y > 105 or (x > 14 and y > 50)) and y < 358:
            if self.chain:
                i, n = self.chain
                if np.linalg.norm((self.rows[i, :10] - a[:10]) / scale) < 3.2:
                    self.chain = (i + 1, n + 1) if n < 18 and self.rows[i, 15] else None
                    return self.rows[i, 10:13]
            self.chain = None
            if rng.random() < (0.965 if upper else 0.89):
                d, idx = self.tree.query(a[:10] / scale, k=24, distance_upper_bound=4)
                ok = d < 4
                if ok.any():
                    idx = idx[ok]
                    score = (
                        self.rows[idx, 14].clip(max=4) * 0.72
                        - d[ok]
                        + 0.37 * rng.gumbel(size=len(idx))
                    )
                    if strength and y > 125:
                        candidates = np.empty((len(idx), 13), "f")
                        candidates[:, :10] = a[:10]
                        candidates[:, 10:] = self.rows[idx, 10:13]
                        q = predict(self.model, candidates)
                        bonus = q[:, 0] + q[:, 1] * 0.65 - q[:, 2] * 1.1
                        score += strength * np.clip(bonus - np.median(bonus), -1, 1)
                    i = idx[score.argmax()]
                    self.chain = (i + 1, 1) if self.rows[i, 15] else None
                    self.cross.follow = None
                    return self.rows[i, 10:13]
        return Trip.get(self, a, t, rng, style)


class Optimist(Gate):
    def get(self, a, t, rng, style):
        if t == 0:
            self.follow = None
            self.trace = []
            self.reset_left = 0
            self.repeats = 0

        if t == 1800 * 12:
            rng.bit_generator.state = np.random.default_rng(
                1000000 + self.seed
            ).bit_generator.state
            print("independent rollout", self.seed, flush=True)
        x, y = a[:2]
        if t > 1860 * 12:
            self.trace.append((x, y))
            if len(self.trace) == 50:
                size = np.linalg.norm(np.ptp(self.trace, axis=0))
                self.trace = []
                if size < 3.5:
                    self.repeats += 1
                    self.follow = self.chain = self.cross.follow = None
                    self.reset_left = int(rng.integers(6, 14)) + min(
                        10, self.repeats * 2
                    )
                    self.rot = rng.choice([-1, 1]) * rng.uniform(0.37, 1.4)
                    self.theta = rng.uniform(-3.14, 3.14)
                else:
                    self.repeats = 0
            if self.reset_left:
                self.reset_left -= 1
                self.theta += self.rot
                return 3.75 * np.cos(self.theta), 3.75 * np.sin(self.theta), 3.6
        settings = region(x, y) if t else None
        if settings is None:
            self.follow = None
            return super().get(a, t, rng, style)
        prob, limit, temp, weight, risk, k, gain, mode = settings
        if self.follow:
            rows, i, n = self.follow
            if np.linalg.norm((rows[i, :10] - a[:10]) / scale) < limit and n < 16:
                self.follow = (rows, i + 1, n + 1) if rows[i, 15] else None
                u = rows[i, 10:13].copy()
                u[:2] += gain * (rows[i, :2] - a[:2])
                return u
        self.follow = None
        rows, tree = (
            self.safe if mode == 2 and y < 215 else self.high if y > 126 else self.low
        )
        if rng.random() < prob:
            d, idx = tree.query(a[:10] / scale, k=int(k), distance_upper_bound=4.0)
            ok = d < 4
            if ok.any():
                idx = idx[ok]
                score = (
                    weight * rows[idx, 14].clip(max=4)
                    - d[ok]
                    + temp * rng.gumbel(size=len(idx))
                )
                if risk:
                    cand = np.empty((len(idx), 13), "f")
                    cand[:, :10] = a[:10]
                    cand[:, 10:] = rows[idx, 10:13]
                    q = predict(self.model, cand)
                    bonus = q[:, 0] + q[:, 1] * 0.65 - q[:, 2] * 1.1
                    score += risk * np.clip(bonus - np.median(bonus), -1, 1)
                i = idx[score.argmax()]
                self.follow = (rows, i + 1, 1) if rows[i, 15] else None
                self.chain = None
                return rows[i, 10:13]
        return super().get(a, t, rng, style)
