"""Recompute decisions from a recorded rollout, without starting Unity."""

import json
import sys
from pathlib import Path

import numpy as np
from navigation import adaptive_goal
from run import WEIGHTS, Optimist, decide, inside


def check(path):
    d = np.load(path)
    seed = json.loads(str(d["record"]))["j"]
    z = d["z"]
    a = d["a"]
    route = (
        json.loads(Path("points191.json").read_text())[:182]
        + json.loads(Path("seeds/plans.json").read_text())[0][99:]
    )
    xy = np.array([[v["x"], v["y"]] for v in route])
    net = dict(np.load(WEIGHTS / "travel1.npz"))
    field = np.load("field.npz")["field"]
    agent = Optimist(seed)
    rng = np.random.default_rng(792823 + 10000 + 901)
    for i, row in enumerate(a):
        tick = i * 12
        pos = row[:2]
        flying = inside(pos)
        target = (
            xy[-1]
            if flying
            else adaptive_goal(pos, xy, tick, 901 if tick <= 21600 else seed)
        )
        np.testing.assert_allclose(target - pos, row[18:20], atol=1e-4)
        out = decide(
            agent,
            net,
            field,
            rng,
            row[:20],
            tick,
            flying,
            xy[-1],
            tick >= 120 and np.linalg.norm(pos - z[tick - 120, :2]) < 0.03,
        )
        if not np.allclose(out, row[20:], atol=1e-5):
            raise ValueError((i, out, row[20:]))
    print("Matched decisions:", len(a))


if __name__ == "__main__":
    check(sys.argv[1])
