import os
import subprocess as sp
import sys
from pathlib import Path
from tempfile import mkdtemp

import numpy as np

os.chdir(Path(__file__).resolve().parent)
archive = Path(mkdtemp(prefix="previous-14083-", dir="."))
for name in [
    "video.mkv",
    "sound.raw",
    "status",
    "report",
    "unity.log",
    "output",
    "mux.log",
    "run-14083.npz",
    "Astra-6.3-full-run.mp4",
]:
    if Path(name).exists():
        Path(name).rename(archive / name)
with open("status", "w") as log:
    sp.run(
        [sys.executable, "-u", "live.py", "--live", "--seed", "14083"],
        stdout=log,
        stderr=sp.STDOUT,
        check=True,
    )
z = np.load("run-14083.npz")["z"]
assert (
    z[-1, 10]
    and z[-1, 1] > 472.598
    and np.linalg.norm(z[0, :2] - [-44.281, -2.422]) < 0.02
)
with open("mux.log", "w") as log:
    sp.run(
        [sys.executable, "-u", "finish.py"], stdout=log, stderr=sp.STDOUT, check=True
    )
print("finished", len(z), z[-1, :2])
