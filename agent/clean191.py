"""Derive training-only views, keeping all original episode files untouched."""

import json
from pathlib import Path

import numpy as np

dst = Path.cwd()


def load(n):
    return np.load(dst / (n + ".npz"))


def index(d):
    return json.loads(str(d["index"]))


def balanced(seg):
    return np.maximum(20, np.bincount(seg)[seg]) ** -0.6


groups = []


def add(name, a, w=None):
    groups.append((name, a, np.ones(len(a)) if w is None else w))


d = load("chain_data")
add("chain", d["rows"], d["weights"] * balanced(d["labels"]))
d = load("redtrain191")
i = d["idx"]
add("red", d["rows"], balanced(np.repeat(i[:, 0], i[:, 2])))
s, h = load("sample191a"), load("hard191")
add(
    "segments",
    np.vstack([s["rows"], h["rows"]]),
    balanced(np.repeat(*np.vstack([s["idx"], h["idx"]]).T)),
)
d = load("success10")
m = index(d)
hit = np.repeat([v[-1] in ["hit", "flight_finish"] for v in m], [v[4] for v in m])
seg = np.repeat([v[3] for v in m], [v[4] for v in m])
add(
    "verified", d["rows"][hit], np.maximum(500, np.bincount(seg[hit])[seg[hit]]) ** -0.5
)
edge = load("edge4-train")
m = index(edge)
direct = np.repeat([v[3] in ["hit", "finish"] for v in m], [v[4] for v in m])
mask = load("facing-beam-mask")
basin = load("basin10data")
k = 0
keep = []
raw = basin["rows"]
for _, _, _, n, ok in index(basin):
    x, y = np.floor((raw[k, :2] - mask["box"][[0, 2]]) * int(mask["res"])).astype(int)
    if ok and mask["mask"][y, x] == 2:
        keep.append(raw[k : k + n])
    k += n
add("terrain", np.vstack([edge["rows"][direct], *keep]))
a = np.vstack([a for _, a, _ in groups])
assert np.isfinite(a).all() and np.all((a[:, 22] >= 0) & (a[:, 22] <= 3.601))


def unique(z, counts=False):
    z = np.ascontiguousarray(z)
    return np.unique(
        z.view("V" + str(z.dtype.itemsize * z.shape[1])).ravel(),
        return_index=True,
        return_inverse=counts,
        return_counts=counts,
    )


seen = np.zeros(len(a), bool)
seen[unique(a + np.float32(0))[1]] = True
# Remove only completely inert no-input frames; retain pauses and ballistic motion.
idle = (a[:, 22] == 0) & (np.max(abs(a[:, 6:18]), axis=1) < 0.001)
report = {}
k = 0
out = {}
for name, z, w in groups:
    sel = seen[k : k + len(z)] & ~idle[k : k + len(z)]
    q = z[sel]
    weight = w[sel]
    # Downweight branches only when both state/goal and command nearly coincide.
    scale = np.array([0.05] * 6 + [0.2] * 6 + [0.1] * 6 + [0.05] * 2 + [0.1] * 3)
    _, _, ix, n = unique(np.rint(q / scale).astype("i"), True)
    weight = weight / np.sqrt(n[ix.ravel()])
    out[name] = q
    out[name + "_w"] = weight
    report[name] = [len(z), len(q), int((n - 1).sum())]
    k += len(z)
print(report, "idle", idle.sum(), "duplicates", sum(~seen), flush=True)
with (dst / "clean191.npz").open("xb") as f:
    np.savez(f, **out)
