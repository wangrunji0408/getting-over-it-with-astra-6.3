import json
import sys
from pathlib import Path

import numpy as np


def load_route():
    with open("points191.json") as f:
        return np.array([[v["x"], v["y"]] for v in json.load(f)])[:183]


def geometry():
    route = load_route()
    delta = np.diff(route, axis=0)
    length = np.linalg.norm(delta, axis=1)
    return route, delta, length, np.r_[0, np.cumsum(length)]


def progress(p):
    route, delta, length, s = geometry()
    disp = p[:, None, :] - route[:-1]
    t = np.clip(np.sum(disp * delta, 2) / length**2, 0, 1)
    dist = np.linalg.norm(disp - t[:, :, None] * delta, axis=2)
    ix = dist.argmin(1)
    z = np.arange(len(ix))
    return s[ix] + length[ix] * t[z, ix] - 0.25 * dist[z, ix], ix


def collect(folder):
    rows = []
    values = []
    counts = {}
    events = []
    for f in sorted(Path(folder).glob("*/*.npz")):
        d = np.load(f)
        m = json.loads(str(d["record"]))
        if not m["ok"]:
            continue
        a = d["a"]
        p = a[:, :2]
        i = m["i"]
        prog, k = progress(p)
        counts.setdefault(i, []).append(
            [int(k.max()) + 1, round(float(p[:, 1].max()), 2)]
        )

        # Evaluate actual travel along the surface route, penalizing falls after reaching a point.
        def ahead(n, prog=prog):
            return prog[np.minimum(len(prog) - 1, np.arange(len(prog)) + n)] - prog

        ret = np.stack([ahead(z) for z in [5, 10, 15, 20, 25, 30, 40, 50]], 1)
        w = 0.45 * ret[:, :4].mean(1) + 0.25 * ret.max(1) + 0.3 * ret[:, 4:].mean(1)
        ok = (w > 1.8) & (ret.max(1) > 3) & (ret.min(1) > -9) & (abs(ret).max(1) < 45)
        rows.append(a[ok])
        values.append(np.c_[k[ok], w[ok]])
        events.append([i, m["j"], int(ok.sum())])
    print(folder, len(events), sum(map(len, rows)), flush=True)
    print(
        " ".join(
            f"{i}:{int(np.median(np.array(v)[:, 0]))}/{max(x[0] for x in v)}"
            for i, v in sorted(counts.items())
        ),
        flush=True,
    )
    np.savez_compressed(
        folder + "_good.npz",
        rows=np.vstack(rows),
        values=np.vstack(values),
        events=events,
    )


if __name__ == "__main__":
    for n in sys.argv[1:]:
        collect(n)
