from collections import deque
from pathlib import Path

import numpy as np
from critic import predict
from cross_memory import Cross
from episodic import Controller, scale
from scipy.spatial import cKDTree

WEIGHTS = Path(__file__).resolve().parents[1] / "weights"
strength = 1.4
bottom = 105
policy = {"2": 18, "3": 19, "4": 11, "5": 13, "1": 24, "7": 53, "8": 53, "9": 55}


def design():
    rng = np.random.default_rng(25986)
    params = []
    for j in range(24):
        params.append(
            [
                float(rng.choice(v))
                for v in [
                    [0.93, 0.99, 1],
                    [1.2, 2.0, 3.2, 4.6],
                    [0.11, 0.24, 0.4, 0.56],
                    [0, 0.4, 0.8, 1.35],
                    [0, 0.9, 1.6, 2.6],
                    [8, 24, 56],
                    [-0.2, 0, 0, 0.25, 0.5],
                    [1, 2],
                ]
            ]
        )
    params[0] = [0.965, 3.2, 0.37, 0.72, 1.4, 24, 0, 2]
    return params


def variations():
    vals = design()
    g = np.random.default_rng(7131)
    ret = []
    for i in [17, 23, 21, 2]:
        p = np.array(vals[i])
        ret.append(p.tolist())
        for j in range(7):
            q = p + g.normal(size=8) * [0.035, 0.45, 0.09, 0.29, 0.67, 0, 0.18, 0]
            q[0] = q[0].clip(0.88, 1)
            q[1] = q[1].clip(0.6, 2.6)
            q[2] = q[2].clip(0.02, 0.35)
            q[3] = q[3].clip(0.05, 1.5)
            q[4] = q[4].clip(0, 4)
            q[5] = g.choice([6, 12, 24, 48, 72])
            q[6] = q[6].clip(-0.25, 0.7)
            ret.append(q.tolist())
    return ret


options = variations() + design()


class Adapt:
    def __init__(self):
        self.base = Controller("episodic1.npz")
        self.elite = Controller("elites.npz")
        self.history = deque(maxlen=65)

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
    def __init__(self, path):
        super().__init__()
        self.cross = Cross(path)

    def get(self, a, t, rng, style):
        x, y = a[:2]
        if y > 105 and (y > 111 or x > 20 or x < 2):
            u = self.cross.act(a, t, rng)
            if u is not None:
                self.base.follow = self.elite.follow = 0
                return u
        return super().get(a, t, rng, style)


class Gate(Trip):
    def __init__(self, model):
        super().__init__("cross1.npz")
        self.model = dict(np.load(WEIGHTS / "risk1.npz"))
        self.rows = np.load(model + ".npz")["d"]
        self.low = self.rows, cKDTree(self.rows[:, :10] / scale)
        z = np.load("durable2.npz")["d"]
        self.high = z, cKDTree(z[:, :10] / scale)
        z = np.load("safe2.npz")["d"]
        self.safe = z, cKDTree(z[:, :10] / scale)
        self.upper = 0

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
    def __init__(self, seed):
        super().__init__("joint1")
        self.seed = seed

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
        b = (
            0
            if y < 105
            else 1
            if y < 125
            else 2
            if x < 8 and y < 145
            else 3
            if y < 160
            else 4
            if y < 177
            else 5
            if y < 212
            else 6
            if y < 258
            else 7
            if y < 277
            else 8
            if y < 316
            else 9
        )
        arm = policy.get(str(b), -1)
        if policy and b == 7 and x < 22:
            arm = policy.get("10", arm)
        if policy and 304 <= y < 333:
            arm = policy.get("11", arm)
        if policy and 111 < y < 131 and x < -3:
            arm = policy.get("shaft", arm)
        if t == 0 or arm < 0 or not (105 < y < 357.9):
            self.follow = None
            return super().get(a, t, rng, style)
        prob, limit, temp, weight, risk, k, gain, mode = options[arm]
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
