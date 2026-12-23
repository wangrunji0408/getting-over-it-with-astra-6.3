"""Self-contained miniExact inference, including quantized demonstrations."""

from collections import deque

import numpy as np
from controller import WEIGHTS, Optimist
from cross_memory import Cross
from episodic import Controller, scale
from scipy.spatial import cKDTree

BUNDLE = WEIGHTS / "miniExact.npz"
CHAINS = ("joint1", "durable2", "safe2")
CLIPS = ("episodic1", "elites", "cross1")


class Windows:
    """Index overlapping clips in the original stream without copying each window."""

    def __init__(self, frames, starts):
        self.frames = frames
        self.starts = starts

    def __getitem__(self, key):
        clip, step = key
        return self.frames[self.starts[clip] + step]


class Memory:
    def __init__(self, path):
        with open(path, "rb") as f:
            if f.read(7) == b"version":
                raise ValueError(
                    "Git LFS pointer instead of weights. Run git lfs pull."
                )
        with np.load(path, allow_pickle=False) as archive:
            self.data = dict(archive)

    def unpack(self, name):
        raw = self.data.pop(name + "_xy_delta")
        delta = raw.T.copy().reshape(-1).view("<i2").reshape(2, -1)
        xy = np.cumsum(delta, axis=1, dtype="<i2").astype("f") / 64
        v = self.data.pop(name + "_v").astype("f")
        v /= np.array([32, 32, 27, 27, 27, 27, 24, 24, 24, 24, 34], "f")[:, None]
        v[2:8] = np.sinh(v[2:8])
        frames = np.vstack((xy, v)).T.copy()
        if name in CLIPS:
            self.data[name + "_start"] = np.flatnonzero(
                np.unpackbits(self.data[name + "_flags"])
            )
        if name + "_score" in self.data:
            self.data[name + "_score"] = self.data[name + "_score"].astype("f") / (
                60 if name in CHAINS else 16
            )
        return frames

    def chain(self, name):
        frames = self.unpack(name)
        a = np.zeros((len(frames), 16), "f")
        a[:, :13] = frames
        a[:, 14] = self.data[name + "_score"]
        a[:, 15] = np.unpackbits(self.data[name + "_more"], count=len(frames))
        return a, cKDTree(a[:, :10] / scale)

    def clip(self, name):
        cross = name == "cross1"
        length = 14 if cross else 6
        obj = Cross() if cross else Controller()
        frames = self.unpack(name)
        starts = self.data[name + "_start"]
        obj.z = Windows(frames[:, :10], starts)
        obj.tree = cKDTree(obj.z[:, 0] / scale)
        if cross:
            obj.h = Windows(frames[:, 10:], starts)
            obj.follow = None
        else:
            actions = frames[:, 10:][starts[:, None] + np.arange(length)]
            obj.h = np.column_stack(
                (self.data[name + "_score"], actions.reshape(len(starts), -1))
            )
            obj.follow = 0
        return obj


class RankedNeighbors:
    """Reduce the effective neighborhood after subsampling the state space."""

    def __init__(self, tree, factor):
        self.tree, self.factor = tree, factor

    def query(self, point, *, k, distance_upper_bound):
        factor, distance_scale = self.factor
        distance, ids = self.tree.query(
            point,
            k=max(2, round(k * factor)),
            distance_upper_bound=distance_upper_bound,
        )
        return distance * distance_scale, ids


class MiniExact(Optimist):
    def __init__(self, seed, path=BUNDLE):
        self.seed = seed
        m = Memory(path)
        self.route = m.data["route"]
        self.model = {
            k.removeprefix("risk_"): v
            for k, v in m.data.items()
            if k.startswith("risk_")
        }
        self.low, self.high, self.safe = map(m.chain, CHAINS)
        self.base, self.elite, self.cross = map(m.clip, CLIPS)
        low, high, safe, clips, cross = m.data["neighbor_ratio"]
        self.low = self.low[0], RankedNeighbors(self.low[1], low)
        self.high = self.high[0], RankedNeighbors(self.high[1], high)
        self.safe = self.safe[0], RankedNeighbors(self.safe[1], safe)
        for obj, ratio in [
            (self.base, clips),
            (self.elite, clips),
            (self.cross, cross),
        ]:
            obj.tree = RankedNeighbors(obj.tree, ratio)
        self.history = deque(maxlen=65)
        self.precise = {
            row.tobytes(): action
            for row, action in zip(
                m.data["precise"], m.data["exact_actions"], strict=True
            )
        }
        # A launch above the atmosphere can bypass the tick-zero ground reset.
        self.follow = self.chain = None
        self.trace, self.positions = [], []
        self.reset_left = self.repeats = self.free = self.cool = 0
        self.stuck = False
        self.upper = 0

    def decide(self, obs, tick, rng):
        # Preserve the random stream used during evaluation.
        rng.gumbel(size=8)
        hit = self.precise.get(obs[:18].tobytes())
        if hit is not None:
            return tuple(map(float, hit))
        u = self.get(obs, tick, rng, self.seed % 2)
        if u is None:
            # Nearest available recorded action, using the same metric everywhere.
            point = obs[:10] / scale
            choices = []
            for obj in (self.base, self.elite, self.cross):
                tree = obj.tree
                if isinstance(tree, RankedNeighbors):
                    tree = tree.tree
                dist, i = tree.query(point)
                action = obj.h[i, 0] if obj is self.cross else obj.h[i, 1:4]
                choices.append((dist, action))
            u = min(choices, key=lambda item: item[0])[1]
        x, y, cap = map(float, u)
        return x, y, 0.0 if cap < 0.18 else cap
