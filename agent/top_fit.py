import json
import sys
from pathlib import Path

import numpy as np


def fit(root, path):
    scores = {}
    for f in Path(root).glob("*/*.npz"):
        d = np.load(f)
        m = json.loads(str(d["record"]))
        if not m["ok"]:
            continue
        x, y = d["a"][:, :2].T
        ix = m["i"]
        v = (m["j"] - 68000) // 100
        goals = {
            55: [(x < 22) & (y > 107), (x < 0) & (y > 108), y > 116],
            68: [(x < -5) & (y > 130), (x > 9) & (y > 125), (x > 18) & (y > 132)],
            108: [(x > 38) & (y > 221), y > 238, y > 255],
            138: [(x < 42) & (y > 257), (x < 23) & (y > 257), (x < 16) & (y > 265)],
            150: [(x < 14) & (y > 265), y > 278, y > 290],
            154: [y > 292, y > 315, y > 338],
            160: [y > 321, y > 330, y > 345],
            175: [y > 357.9, y > 380, y > 420],
        }[ix]
        wins = np.array([u.any() for u in goals])
        bonus = sum((1 - u.argmax() / 400) for u in goals if u.any())
        scores.setdefault(ix, {}).setdefault(v, []).append(
            [wins @ np.array([1, 0.85, 0.75]) + 0.23 * bonus, *wins]
        )
    policy = json.loads(Path("picks8.json").read_text())
    for i in sorted(scores):
        z = scores[i]
        stats = sorted(
            [
                (
                    round(np.sum(np.array(a)[:, 0]) / (len(a) + 5), 3),
                    j,
                    len(a),
                    *np.sum(a, 0)[1:].astype(int),
                )
                for j, a in z.items()
            ],
            reverse=True,
        )
        print(i, stats[:3], next((u for u in stats if u[1] == 0), None))
        if i != 68:
            policy[str({138: 7, 150: 10, 154: 8, 160: 11, 175: 9}[i])] = int(
                stats[0][1]
            )
        else:
            policy["shaft"] = int(stats[0][1])
    Path(path).write_text(json.dumps(policy))


if __name__ == "__main__":
    fit(*sys.argv[1:])
