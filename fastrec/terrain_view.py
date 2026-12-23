import numpy as np

grid = np.mgrid[-4:5, -4:5].reshape(2, -1).T.astype("f") * 0.75
angles = np.arange(8) * np.pi / 4
ring = 0.42 * np.stack([np.cos(angles), np.sin(angles)], 1).astype("f")


def encode(a, field):
    # Sample a local terrain overlay for the recorded camera view.
    def read(offset):
        offsets = np.clip(offset, -3, 3)
        idx = np.rint((a[:, None, :2] + offsets - [-80, -32]) * 16).astype("i")
        return field[idx[:, :, 1], idx[:, :, 0]].astype("f") / 100

    goal = a[:, 18:20]
    length = np.linalg.norm(goal, axis=1, keepdims=True)
    tip = a[:, 2:4]
    contact = read(tip[:, None, :] + ring)
    v = a[:, 6:12]
    state = np.column_stack(
        [
            tip / 3,
            a[:, 4:6] / 3,
            v / np.array([8, 8, 18, 18, 28, 28], "f"),
            a[:, 12:18] / 3.6,
            goal / np.maximum(0.1, length),
            goal / 8,
            np.linalg.norm(tip, axis=1) / 3,
            ((v[:, 2:4] - v[:, :2]) * tip).sum(1) / 36,
        ]
    )
    return np.column_stack([np.clip(state, -2, 2), read(grid), contact]).astype("f")
