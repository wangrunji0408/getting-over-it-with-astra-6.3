import json
import os
import shutil
import socket
import struct
import subprocess as sp
import sys
import time
from pathlib import Path

D = Path(__file__).resolve().parent
os.chdir(D)
sys.path.insert(0, str(D.parent / "agent"))
import numpy as np
from run import WEIGHTS, Optimist, rollout

full = "--live" in sys.argv or "--benchmark" in sys.argv
if full:
    sys.path.insert(0, str(D.parent / "fastrec"))
    from select2 import Fast

    seed = int(sys.argv[sys.argv.index("--seed") + 1]) if "--seed" in sys.argv else 1715
    agent = (Optimist if "--baseline" in sys.argv else Fast)(seed)
    print("Controller:", type(agent).__name__, "seed", seed, flush=True)
    net = dict(np.load(WEIGHTS / "travel1.npz"))
    field = np.load("field.npz")["field"]
    route = (
        json.loads(Path("points191.json").read_text())[:182]
        + json.loads(Path("../linux/seeds/plans.json").read_text())[0][99:]
    )
    xy = np.array([[v["x"], v["y"]] for v in route])
    print("Ready", xy[0], flush=True)
for name in ["checkpoint.ack", "checkpoint.req", "input.bin", "report"]:
    Path(name).unlink(missing_ok=True)
a, b = socket.socketpair()
r, w = os.pipe()
with open("output", "wb") as log:
    enc = sp.Popen(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "warning",
            "-f",
            "rawvideo",
            "-pixel_format",
            "bgra",
            "-video_size",
            "1920x1080",
            "-framerate",
            "60",
            "-i",
            "pipe:0",
            "-an",
            "-pix_fmt",
            "yuv420p",
            "-c:v",
            "hevc_videotoolbox",
            "-b:v",
            "4M",
            "-tag:v",
            "hvc1",
            "-g",
            "120",
            "-f",
            "matroska",
            "video.mkv",
        ],
        stdin=r,
        stdout=log,
        stderr=log,
    )
    os.close(r)
    env = dict(
        os.environ,
        HOME=str(D),
        CFFIXED_USER_HOME=str(D),
        DYLD_INSERT_LIBRARIES=str(D / "capture.dylib"),
        ASTRA_DIR=str(D),
        ASTRA_PIPE=str(b.fileno()),
        ASTRA_VIDEO=str(w),
    )
    if "--benchmark" in sys.argv:
        env["BENCH30"] = "yes"
    game = sp.Popen(
        [
            D / "Practice.app/Contents/MacOS/Getting Over It",
            "-monitor",
            "1",
            "-screen-fullscreen",
            "0",
            "-screen-width",
            "1920",
            "-screen-height",
            "1080",
            "-logFile",
            D / "unity.log",
        ],
        env=env,
        pass_fds=[b.fileno(), w],
        stdout=log,
        stderr=log,
    )
os.close(w)
b.close()
print("PID", game.pid, flush=True)
a.settimeout(90)


def read():
    buf = a.recv(128, socket.MSG_WAITALL)
    if len(buf) != 128:
        raise RuntimeError(("end", game.poll()))
    return np.frombuffer(buf, "f")


def reply(k=0, x=0, y=0):
    a.sendall(struct.pack("<ffi", x, y, k))


class Stream:
    n = -481

    def recv(self, *args):
        self.n += 1
        f = read()
        if self.n >= 0 and self.n % 120 == 0:
            print("state", self.n, *f[:6], flush=True)
        if self.n % 600 == 0:
            print(
                "tick", self.n, round(time.time() - start, 2), f[:2], f[8], flush=True
            )
        if self.n == 0:
            print("starting", f[:6], flush=True)
        return f.tobytes()

    def sendall(self, buf):
        x, y, _k = struct.unpack("<ffi", buf)
        reply(1 if self.n == 0 else 0, x, y)


try:
    for j in range(3500):
        z = read()
        if j % 240 == 0:
            print(j, z[:2], z[8:15], flush=True)
        if j == 260:
            shutil.copyfile("origin.xml", "checkpoint.part2")
            os.replace("checkpoint.part2", "checkpoint.req")
        reply()
        if (
            j > 270
            and Path("checkpoint.ack").exists()
            and z[11]
            and not z[12:15].any()
            and z[0] < -40
        ):
            break
    else:
        raise ValueError("no reset")
    start = time.time()
    if full:
        frames, actions = rollout(
            Stream(), agent, net, field, xy, 30 if "--benchmark" in sys.argv else 7200
        )
        np.savez(
            "local.npz" if "--benchmark" in sys.argv else f"run-{seed}.npz",
            z=frames,
            a=actions,
            seed=seed,
        )
        print("finished", len(frames), frames[-1], flush=True)
        for j in range(2 if "--benchmark" in sys.argv else 1500):
            if j == 0:
                a.settimeout(4)
            try:
                read()
                reply()
            except (TimeoutError, RuntimeError, ConnectionError):
                break
    else:
        for j in range(1800):
            f = read()
            if j % 120 == 0:
                print("test", j, time.time() - start, f[:2], f[8:10], flush=True)
            reply(
                int(j == 360),
                1.8 * np.sin(j * 0.035) if j > 420 else 0,
                1.8 * np.cos(j * 0.035) if j > 420 else 0,
            )
    read()
    reply(2)
    time.sleep(0.25)
finally:
    a.close()
    try:
        game.wait(timeout=2)
    except sp.TimeoutExpired:
        game.kill()
    enc.wait(timeout=12)
    print("enc", enc.returncode, flush=True)
