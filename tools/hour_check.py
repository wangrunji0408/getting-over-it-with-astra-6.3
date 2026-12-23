"""Audit an entire set of 60 minute attempts; only accept real credits without discontinuities."""

import json
import sys
from pathlib import Path

import numpy as np


def commands(d):
    if "decisions" in d:
        return d["decisions"][:, -3:]
    return d["a"][:, 20:23]


def audit(f, *, initial="seeds/origin.xml", origin=(-44.281, -2.422), strict=False):
    d = np.load(f)
    z = d["z"]
    m = json.loads(str(d["record"]))
    if "decisions" in d:
        p = z[:, :2]
        assert len(commands(d)) == len(p[:-1:12])
        assert abs(m["seconds"] - (len(z) - 1) / 120) < 1e-5
        assert (f.parent / "sections.bin").read_bytes()[4:] == Path(
            initial
        ).read_bytes()
        assert (f.parent / "initializations.events").exists()
        m["i"], m["j"] = 1, m["seed"]
    else:
        p = d["p"]
        assert np.array_equal(d["a"][:, :2], p[:-1:12])
    assert m["i"] == 1 and z.shape == (len(p), 11)
    assert np.array_equal(p, z[:, :2]) and np.isfinite(z).all()
    assert np.linalg.norm(p[0] - origin) < 0.02
    assert len(p) <= 432001 and len(p) > 120
    assert abs(z[:, 9] - 1 / 120).max() < 1e-7
    assert abs(np.diff(z[:, 8]) - 1 / 120).max() < 0.001
    u = np.repeat(commands(d).astype(float), 12, axis=0)[: len(z) - 1]
    v = u[:, :2] + p[:-1] - z[:-1, 4:6]
    g = np.minimum(3, u[:, 2] / np.maximum(0.001, np.linalg.norm(v, axis=1)))
    err = abs(v * g[:, None] - z[:-1, 6:8]).max()
    assert err < 0.0001
    credits = bool(z[-1, 10] == 1)
    assert not z[:-1, 10].any() and credits == m["credits"]
    if credits:
        t, e = np.loadtxt(f.parent / "credits.events")
        assert e == 1 and abs(t - z[-1, 8]) < 0.002
    if Path(initial).is_file():
        assert (f.parent / "sections.bin").read_bytes()[4:] == Path(
            initial
        ).read_bytes()
    jump = np.linalg.norm(np.diff(p, axis=0), axis=1)
    init = f.parent / "initializations.events"
    if init.exists():
        loads = np.loadtxt(init, ndmin=1)
        assert len(loads) == 1 and loads[0] < z[0, 8]
    valid = bool(m.get("ok", strict) and jump.max() < 1.2)
    indices = np.flatnonzero(jump >= 1.2)
    telemetry = f.parent / "teleport.events"
    if len(indices) and telemetry.exists() and init.exists():
        events = np.loadtxt(telemetry, usecols=0, ndmin=1)
        assert len(events) == len(indices)
        for i, t in zip(indices, events):
            before, after = z[i : i + 2]
            assert before[8] - 0.002 <= t <= after[8] + 0.002
            assert 357.9 <= before[1] <= 472.6 and abs(after[1] - before[1]) < 1.2
            dx = after[0] - before[0]
            assert 76 < abs(dx) < 86
            assert abs(after[0] - (103.444626 if dx > 0 else 22.544628)) < 0.05
            assert abs(after[2] - before[2] - dx) < 1.2
            assert abs(after[4] - before[4] - dx) < 1.2
        # Same initial-state and timing checks as the strict run, discount only these engine events.
        assert abs(z[0, 6:8]).max() <= 5 and m["i"] == 1
        valid = True
    peaks = [float(p[: i * 7200 + 1, 1].max()) for i in [15, 30, 45, 60]]
    print(
        f,
        m["j"],
        round((len(p) - 1) / 120, 2),
        np.round(peaks, 1),
        "credits",
        credits,
        "valid",
        valid,
        "jump",
        round(float(jump.max()), 3),
    )
    if strict:
        assert valid and (credits or len(z) == 432001)
    return valid and credits


if __name__ == "__main__":
    for folder in sys.argv[1:]:
        files = sorted(Path(folder).glob("**/1-*.npz"))
        files += sorted(Path(folder).glob("**/trace.npz"))
        count = sum(map(audit, files))
        if len(files) == 3:
            histories = [commands(np.load(f)) for f in files]
            for i, a in enumerate(histories):
                b = histories[i - 1]
                n = min(len(a), len(b))
                assert np.count_nonzero((a[:n] != b[:n]).any(1)) > 100, (
                    "duplicate control histories"
                )
        print(folder, count, len(files))
