"""Sample waypoint transitions from an isolated Linux game save."""

import argparse
import json
import socket
import struct
from pathlib import Path

import numpy as np
from general_policy import encode, sample_action
from run import WEIGHTS, game_session


def collect(sock, xy, radius, start, seconds, seed, field, net):
    rng = np.random.default_rng(seed)
    warm = 480
    z = np.zeros((warm + 120 * seconds + 1, 11), "f")
    actions, hits, ids = [], [], []
    target = start  # One-based start ID is the zero-based index of the next point.
    for t in range(len(z)):
        buf = sock.recv(128, socket.MSG_WAITALL)
        if len(buf) != 128:
            raise EOFError("Missing physics frame")
        z[t] = np.frombuffer(buf, "f", count=11)
        if t < warm:
            sock.sendall(struct.pack("<ffi", 0, 0, -1))
            continue
        tick = t - warm
        pos = z[t, :2]
        if not tick:
            recent = z[t - 120 : t + 1, :2]
            ready = bool(
                np.linalg.norm(recent - xy[start - 1], axis=1).max()
                <= radius[start - 1]
                and np.linalg.norm(np.diff(recent, axis=0), axis=1).max() * 120 < 0.5
            )
        if ready and np.linalg.norm(pos - xy[target]) <= radius[target]:
            target += 1
            ids.append(target)
            hits.append(tick)
        if not ready or target == len(xy) or t == len(z) - 1 or z[t, 10]:
            sock.sendall(struct.pack("<ffi", 0, 0, -2))
            break
        if tick % 12 == 0:
            obs = np.concatenate(
                [
                    pos,
                    z[t, 2:4] - pos,
                    z[t, 4:6] - pos,
                    (z[t, :6] - z[max(warm, t - 3), :6]) * 40,
                    *(z[max(warm, t - n), 6:8] for n in (1, 6, 12)),
                    xy[target] - pos,
                ]
            ).astype("f")
            u, v, cap = sample_action(net, encode(obs[None], field)[0], rng)
            if cap < 0.18:
                cap = 0.0
            actions.append(np.r_[obs, u, v, cap])
        delta = np.array([u, v], dtype=float) + pos - z[t, 4:6]
        z[t, 6:8] = delta * min(3, cap / max(0.001, np.linalg.norm(delta)))
        sock.sendall(struct.pack("<ffi", *z[t, 6:8], -1))
    z = z[warm : t + 1]
    valid = bool(
        ready
        and len(z) > 1
        and np.isfinite(z).all()
        and np.max(abs(np.diff(z[:, 8]) - 1 / 120)) < 0.001
        and np.linalg.norm(np.diff(z[:, :2], axis=0), axis=1).max() < 1.2
    )
    return (
        z,
        np.asarray(actions, "f").reshape(-1, 23),
        {"i": start, "j": seed, "ok": valid, "hits": hits, "hit_ids": ids},
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--save", type=Path, default=Path("seeds/origin.xml"))
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--attempts", type=int, default=1)
    parser.add_argument("--seconds", type=int, default=12)
    args = parser.parse_args()
    points = json.loads(Path("points191.json").read_text())[:183]
    if (
        not 1 <= args.start < len(points)
        or not 1 <= args.seconds <= 3600
        or args.attempts < 1
    ):
        parser.error(
            "Use a climbing start ID, 1..3600 seconds and at least one attempt"
        )
    xy = np.array([[p["x"], p["y"]] for p in points])
    radius = np.array([p["radius"] for p in points])
    net = dict(np.load(WEIGHTS / "travel1.npz"))
    field = np.load("field.npz")["field"]
    xml = args.save.read_bytes()
    for seed in range(args.seed, args.seed + args.attempts):
        d = args.output.resolve() / f"{args.start}-{seed}"
        with game_session(d, xml) as sock:
            z, a, m = collect(
                sock, xy, radius, args.start, args.seconds, seed, field, net
            )
        print(m, flush=True)
        np.savez_compressed(
            d / (d.name + ".npz"), z=z, p=z[:, :2], a=a, record=json.dumps(m)
        )


if __name__ == "__main__":
    main()
