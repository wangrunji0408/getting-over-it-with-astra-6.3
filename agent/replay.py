"""Check miniExact decisions against a Linux rollout without running Unity."""

import json
import sys

import numpy as np
from mini import MiniExact


def check(path):
    with np.load(path) as data:
        record = json.loads(str(data["record"]))
        actions = data["a"]
    agent = MiniExact(record["j"])
    rng = np.random.default_rng(record["initial_seed"])
    for i, row in enumerate(actions):
        out = agent.decide(row[:20], 12 * i, rng)
        if not np.allclose(out, row[20:], atol=1e-5):
            raise ValueError((i, out, row[20:]))
    print("Matched decisions:", len(actions))


if __name__ == "__main__":
    check(sys.argv[1])
