import json
import sys
from pathlib import Path

import numpy as np


def fit(root, path):
    scores = {}
    for f in Path(root).glob("*/*.npz"):
        if not (f.parent / "results").exists():
            continue
        d = np.load(f)
        m = json.loads(str(d["record"]))
        if not m["ok"]:
            continue
        x, y = d["a"][:, :2].T
        ix = m["i"]
        v = (m["j"] - 68000) // 100
        first = [
            (x > 9) & (y > 125) & (y < 128),
            (x > 18) & (y > 133) & (y < 142),
            y > 151,
            y > 162,
            y > 175,
            y > 186,
            y > 205,
            y > 220,
        ]
        k = {68: 0, 77: 1, 95: 4, 98: 5}[ix]
        wins = np.array([u.any() for u in first[k : k + 3]])
        bonus = 1 - np.argmax(first[k]) / 400 if wins[0] else 0
        scores.setdefault(ix, {}).setdefault(v, []).append(
            [wins @ np.array([1, 0.75, 0.6]) + 0.3 * bonus, *wins]
        )
    policy = {}
    for i in sorted(scores):
        z = scores[i]
        stats = sorted(
            [
                (
                    round(np.sum(np.array(a)[:, 0]) / (len(a) + 6), 3),
                    j,
                    len(a),
                    *np.sum(a, 0)[1:].astype(int),
                )
                for j, a in z.items()
            ],
            reverse=True,
        )
        print(i, stats[:4], next((u for u in stats if u[1] == 0), None))
        policy[str({68: 2, 77: 3, 95: 4, 98: 5}[i])] = int(stats[0][1])
    policy["1"] = 24
    Path(path).write_text(json.dumps(policy))


if __name__ == "__main__":
    fit(*sys.argv[1:])
