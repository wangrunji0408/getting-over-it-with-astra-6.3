"""Exercise both exact matching and ordinary retrieval without Unity."""

import numpy as np
from mini import MiniExact


def main():
    agent = MiniExact(1734)
    rng = np.random.default_rng(803743)
    key = min(
        agent.precise,
        key=lambda b: np.linalg.norm(np.frombuffer(b, "f", count=2) - agent.route[0]),
    )
    state = np.frombuffer(key, "f").copy()
    print("Exact match:", agent.decide(state, 0, rng))
    state[0] += 0.01
    print("Nearby state:", agent.decide(state, 12, rng))


if __name__ == "__main__":
    main()
