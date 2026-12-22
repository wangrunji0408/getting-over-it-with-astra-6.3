"""Index action sequences with sustained route progress and limited falls."""

import json
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import maximum_filter1d, minimum_filter1d
from scipy.spatial import cKDTree

points = np.array(
    [[p["x"], p["y"]] for p in json.loads(Path("points191.json").read_text())[:183]]
)
line = np.diff(points, axis=0)
arc = np.r_[0, np.cumsum(np.linalg.norm(line, axis=1))]
axis = np.arange(0, arc[-1], 0.22)
tree = cKDTree(np.column_stack([np.interp(axis, arc, x) for x in points.T]))
rows = []
times = []
episodes = 0
if len(sys.argv) < 2:
    raise SystemExit("usage: route_fit.py RUN_DIRECTORY ...")
files = sorted(str(f) for root in sys.argv[1:] for f in Path(root).glob("*/*.npz"))
for f in files:
    d = np.load(f)
    if "record" not in d.files or "a" not in d.files:
        continue
    m = json.loads(str(d["record"]))
    if not m.get("ok") or m.get("i") != 1:
        continue
    a = d["a"]
    if (
        len(a) < 100
        or a.shape[1] != 23
        or a[:, 1].max() < 105
        or not np.isfinite(a).all()
    ):
        continue
    if abs(a[0, 0] + 44.28) > 1:
        continue
    episodes += 1
    times.append((np.argmax(a[:, 1] > 105) / 10, f))
    dist, idx = tree.query(a[:, :2])
    y = a[:, 1]
    s = axis[idx] - 0.5 * dist
    s[y >= 358] = arc[-1] + 0.22 * (y[y >= 358] - 358)

    def lo(x, t):
        return minimum_filter1d(x, t, origin=-(t // 2), mode="nearest")

    def hi(x, t):
        return maximum_filter1d(x, t, origin=-(t // 2), mode="nearest")

    sec = lo(s, 22)
    gain = np.maximum.reduce(
        [
            (hi(sec, t) - s) * w
            for t, w in [(22, 1.8), (55, 1.35), (110, 1), (180, 0.77)]
        ]
    )
    gain = np.maximum(gain, 0)
    reward = (
        0.12 * gain.clip(0, 30)
        + 0.025 * (hi(sec, 360) - s).clip(0, 45)
        - 0.18 * (s - lo(s, 40) - 3).clip(0, 10)
    )
    ok = (
        (dist < 8)
        & (gain > 4)
        & (lo(s, 160) > s - 11)
        & (lo(y, 280) > y - 16)
        & (y < 358)
        & (reward > 0.75)
    )
    ok[-12:] = False
    j = np.flatnonzero(ok)
    if len(j):
        rows.append(
            np.column_stack(
                [a[j, :10], a[j, 20:23], s[j], reward[j], ok[j + 1]]
            ).astype("f")
        )
print(episodes, sorted(times)[:6])
if not rows:
    raise SystemExit("No eligible actions")
data = np.vstack(rows)
_, k = np.unique(data[:, :13], axis=0, return_index=True)
print(data.shape, len(k), flush=True)
out = Path(__file__).resolve().parents[1] / "models/general/sprint63/route.npz"
out.parent.mkdir(parents=True, exist_ok=True)
with out.open("xb") as file:
    np.savez(file, d=data, k=k)
