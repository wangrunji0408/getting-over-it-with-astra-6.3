"""Run both neural networks on a synthetic observation, without Unity or a dataset."""

from pathlib import Path

import numpy as np
from critic import predict
from general_policy import encode, sample_action


def main():
    weights = Path(__file__).resolve().parents[1] / "weights"
    policy = dict(np.load(weights / "travel1.npz", allow_pickle=False))
    critic = dict(np.load(weights / "risk1.npz", allow_pickle=False))
    obs = np.zeros((1, 20), dtype=np.float32)
    obs[0, 2:6] = [1, -2, 1, -2]  # Hammer and virtual cursor relative to the body
    obs[0, 18:20] = [2, 4]  # Relative goal
    field = np.zeros((600, 1400), dtype=np.int8)
    encoded = encode(obs, field)
    action = sample_action(policy, encoded[0], rng=None)
    candidate = np.column_stack([obs[:, :10], action[None]]).astype(np.float32)
    scores = predict(critic, candidate)
    assert encoded.shape == (1, 111) and scores.shape == (1, 3)
    assert np.isfinite(action).all() and np.isfinite(scores).all()
    print("Target x, y and input cap:", action)
    print("Short progress, later progress and fall score:", scores[0])


if __name__ == "__main__":
    main()
