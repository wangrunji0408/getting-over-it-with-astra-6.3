"""Prepare the synchronized panel stream consumed by hud.cpp."""

import json
import struct
from pathlib import Path

import numpy as np
from observation import encode, svg

run = np.load("fastrec/run-14083.npz")
z = run["z"]
a = run["a"]
assert np.array_equal(z[:-1:12, :2], a[:, :2])
v = encode(a[:, :20], np.load("fastrec/field.npz")["field"])
# Little endian: physics positions, length-prefixed polygons (0 terminator),
# then one length-prefixed SVG per 12 physics ticks.
terrain = json.loads(Path("headless/terrain.json").read_text())
with open("fastrec/hud.dat", "wb") as f:

    def num(n):
        f.write(struct.pack("<i", n))

    num(len(z))
    f.write(z[:, :4].astype("<f").tobytes())
    for name, layer, trigger, p in terrain:
        if (
            not trigger
            and layer in (0, 10)
            and not name.startswith(("Ground", "OuterWall"))
            and len(p) > 1
        ):
            num(len(p))
            f.write(np.array(p, "<f").tobytes())
    num(0)
    for r, b in zip(a, v):
        data = svg(r, b).encode()
        num(len(data))
        f.write(data)
