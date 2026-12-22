import os
import subprocess as sp
import time
from pathlib import Path

os.chdir(Path(__file__).parent)
while "enc " not in Path("status").read_text():
    time.sleep(2)
if "enc 0" not in Path("status").read_text():
    raise RuntimeError("Encoder error")


def length(f):
    return float(
        sp.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "csv=p=0",
                f,
            ]
        )
    )


v = length("video.mkv")
a = Path("sound.raw").stat().st_size / 384000
print("video", v, "audio", a, flush=True)
if abs(a - v) > 0.25:
    raise RuntimeError("Review sync before muxing")
out = "Astra-6.3-full-run.mp4"
sp.run(
    [
        "ffmpeg",
        "-v",
        "warning",
        "-y",
        "-i",
        "video.mkv",
        "-f",
        "f32le",
        "-ar",
        "48000",
        "-ac",
        "2",
        "-i",
        "sound.raw",
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-c:v",
        "copy",
        "-tag:v",
        "hvc1",
        "-video_track_timescale",
        "60000",
        "-af",
        "apad",
        "-c:a",
        "aac",
        "-b:a",
        "160k",
        "-t",
        str(v),
        "-metadata",
        "title=Getting Over It with Astra 6.3",
        "-movflags",
        "+faststart",
        out,
    ],
    check=True,
)
print(length(out), flush=True)
