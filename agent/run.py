"""One uninterrupted rollout. Run from the directory containing private assets."""

import argparse
import json
import math
import os
import socket
import struct
import subprocess
from contextlib import contextmanager
from pathlib import Path

import numpy as np
from controller import WEIGHTS, Optimist
from flight import coast, inside
from general_policy import encode, sample_action
from navigation import adaptive_goal


def decide(controller, net, field, rng, obs, tick, flying, goal, stopped):
    x, y, cap = sample_action(net, encode(obs[None], field)[0], rng)
    if not flying:
        override = controller.get(obs, tick, rng, controller.seed % 2)
        if override is not None:
            x, y, cap = map(float, override)
    elif coast(obs[:2], obs[6:8], goal):
        cap = 0.0
    if flying and stopped:
        theta = tick / 12 * 1.22
        x, y, cap = 3.6 * math.cos(theta), 3.6 * math.sin(theta), 3.5
    return x, y, 0.0 if cap < 0.18 else cap


def rollout(sock, controller, net, field, xy, seconds):
    rng = np.random.default_rng(792823 + 10000 + 901)
    start = 480
    z = np.zeros((start + seconds * 120 + 1, 11), "f")
    actions = []
    for t in range(len(z)):
        packet = sock.recv(128, socket.MSG_WAITALL)
        if len(packet) != 128:
            raise EOFError("Unity stopped sending physics frames")
        z[t] = np.frombuffer(packet, "f", count=11)
        tick = t - start
        pos = z[t, :2]
        if tick == 0:
            recent = z[t - 120 : t + 1, :2]
            if (
                np.linalg.norm(recent - xy[0], axis=1).max() > 0.55
                or np.linalg.norm(np.diff(recent, axis=0), axis=1).max() * 120 >= 0.5
                or z[t, 10]
            ):
                raise RuntimeError("Unexpected initial state")
        if t == len(z) - 1 or (tick > 0 and z[t, 10]):
            sock.sendall(struct.pack("<ffi", 0, 0, -2))
            break
        if tick < 0:
            sock.sendall(struct.pack("<ffi", 0, 0, -1))
            continue
        if tick % 12 == 0:
            flying = inside(pos)
            target = (
                xy[-1]
                if flying
                else adaptive_goal(
                    pos, xy, tick, 901 if tick <= 21600 else controller.seed
                )
            )
            prev = np.concatenate([z[max(start, t - lag), 6:8] for lag in (1, 6, 12)])
            obs = np.concatenate(
                [
                    pos,
                    z[t, 2:4] - pos,
                    z[t, 4:6] - pos,
                    (z[t, :6] - z[max(start, t - 3), :6]) * 40,
                    prev,
                    target - pos,
                ]
            ).astype("f")
            u, v, cap = decide(
                controller,
                net,
                field,
                rng,
                obs,
                tick,
                flying,
                xy[-1],
                tick >= 120 and np.linalg.norm(pos - z[t - 120, :2]) < 0.03,
            )
            actions.append(np.r_[obs, u, v, cap])
        dx = u + float(pos[0]) - float(z[t, 4])
        dy = v + float(pos[1]) - float(z[t, 5])
        gain = min(3, cap / max(0.001, math.hypot(dx, dy)))
        z[t, 6:8] = [dx * gain, dy * gain]
        sock.sendall(struct.pack("<ffi", dx * gain, dy * gain, -1))
    return z[start : t + 1], np.array(actions, "f")


@contextmanager
def game_session(d, xml):
    """Start one isolated Linux Unity process with a single initial save."""
    d.mkdir(parents=True, exist_ok=False)
    (d / "sections.bin").write_bytes(struct.pack("<i", len(xml)) + xml)
    with (d / "console").open("wb") as log:
        server, client = socket.socketpair()
        with server, client:
            server.settimeout(60)
            env = dict(
                os.environ,
                HOME=str(d),
                XDG_CONFIG_HOME=str(d / "config"),
                POLICY_FD=str(client.fileno()),
            )
            proc = subprocess.Popen(
                [
                    str(Path("game/Official.x86_64").resolve()),
                    "-batchmode",
                    "-nographics",
                    "-noaudio",
                    "-job-worker-count",
                    "0",
                    "-logFile",
                    str(d / "game.log"),
                ],
                pass_fds=[client.fileno()],
                env=env,
                cwd=d,
                stdout=log,
                stderr=log,
            )
            client.close()
            try:
                yield server
            finally:
                server.close()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.terminate()
                    proc.wait()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--seed", type=int, default=1715)
    parser.add_argument("--seconds", type=int, default=3600)
    args = parser.parse_args()
    if not 1 <= args.seconds <= 3600:
        parser.error("expected 1..3600 seconds")
    route = (
        json.loads(Path("points191.json").read_text())[:182]
        + json.loads(Path("seeds/plans.json").read_text())[0][99:]
    )
    xy = np.array([[v["x"], v["y"]] for v in route])
    controller = Optimist(args.seed)
    net = dict(np.load(WEIGHTS / "travel1.npz"))
    field = np.load("field.npz")["field"]
    d = args.output.resolve()
    with game_session(d, Path("seeds/origin.xml").read_bytes()) as server:
        z, a = rollout(server, controller, net, field, xy, args.seconds)
    p = z[:, :2]
    valid = bool(
        np.isfinite(z).all()
        and abs(np.diff(z[:, 8]) - 1 / 120).max() < 0.001
        and np.linalg.norm(np.diff(p, axis=0), axis=1).max() < 1.2
    )
    rec = json.dumps(
        {
            "i": 1,
            "j": args.seed,
            "credits": bool(z[-1, 10]),
            "ok": valid,
            "peak": float(p[:, 1].max()),
        }
    )
    np.savez_compressed(d / f"1-{args.seed}.npz", p=p, a=a, z=z, record=rec)
    (d / "results").write_text(rec + "\n")
    print(rec)


if __name__ == "__main__":
    main()
