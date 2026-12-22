"""Visualize the local policy input for a recording timestamp."""

import subprocess as sp
import sys
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from general_policy import encode, grid, ring


def svg(r, v):
    assert len(v) == 111
    distance = f"{np.linalg.norm(r[18:20]):.1f}"
    s = [
        f"""<svg xmlns="http://www.w3.org/2000/svg" width="320" height="320">
<defs><clipPath id="c"><rect width="320" height="320" rx="19"/></clipPath></defs>
<g clip-path="url(#c)" font-family="Arial" font-weight="bold" font-size="17">
<rect width="320" height="320" fill="#061622" opacity=".91"/>
<rect width="320" height="43" fill="#091723"/>
<path d="M16 22Q29 6 42 22Q29 38 16 22Z" fill="none" stroke="#59f5db" stroke-width="2"/>
<circle cx="29" cy="22" r="4" fill="#59f5db"/>
<text x="54" y="28" fill="#f1f6fc" letter-spacing="1">MODEL VIEW</text>
<g transform="translate({285 - 9.5 * len(distance)},21.5)" fill="none" stroke="#63f9df" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
<circle r="9"/><circle r="4.8"/><circle r="1.4" fill="#63f9df"/>
<path d="M0 0L10 -10M7 -7V-11L11 -14V-10H14L11 -7Z" fill="#63f9df" stroke-width="1.3"/>
</g>
<text x="301" y="28" text-anchor="end" fill="#63f9df">{distance}</text>"""
    ]

    @lru_cache(None)
    def color(val):
        c = np.array([[161, 197, 222], [98, 140, 171], [40, 75, 99], [26, 48, 65]])
        return "#" + bytes(
            round(np.interp(val, [-0.75, 0, 0.35, 0.75], col)) for col in c.T
        ).hex()

    def point(vec):
        return 160 + vec[0] * 38, 181 - vec[1] * 38

    for offset, val in zip(grid, v[22:103]):
        x, y = point(offset)
        s.append(
            f'<rect x="{x - 13.2}" y="{y - 13.2}" width="26.4" height="26.4" rx="3" fill="{color(val)}"/>'
        )

    def group(p, angle):
        x, y = point(p)
        s.append(f'<g transform="translate({x},{y}) rotate({angle})">')

    def direction(p):
        return -np.degrees(np.arctan2(p[1], p[0]))

    group([0, 0], direction(v[16:18]))
    s.append(
        '<path d="M0 0H108" stroke="#4ef8d4" stroke-dasharray="5 4" stroke-width="3"/><path d="M119 0L102 -8L106 0L102 8Z" fill="#4ef8d4"/></g>'
    )
    tip = v[:2] * 3
    x, y = point(tip)
    s.append(
        f'<path d="M160 181L{x} {y}" stroke="#071321" stroke-width="7"/><path d="M160 181L{x} {y}" stroke="#ffb538" stroke-width="4"/>'
    )
    for p, h in zip(ring, v[-8:]):
        u, b = point(np.clip(tip + p, -3, 3))
        s.append(
            f'<circle cx="{u}" cy="{b}" r="2.25" fill="{"#ff8d54" if h <= 0 else "#b7d3e8"}"/>'
        )
    group(tip, direction(tip))
    s.append(
        '<rect x="-4" y="-9" width="8" height="18" rx="2" fill="#fff3d9" stroke="#0a1825"/></g>'
    )
    cursor = v[2:4] * 3
    group(cursor / max(1, abs(cursor[0]) / 3.85, abs(cursor[1]) / 3.3), 0)
    s.append("""<circle r="7" fill="none" stroke="white" stroke-width="1.5"/><path d="M-10 0H10M0 -10V10" stroke="white" stroke-width="1.5"/></g>
<circle cx="160" cy="181" r="9" fill="#ffac2c" stroke="white" stroke-width="2.5"/>
</g><rect x="1" y="1" width="318" height="318" rx="18" stroke="#c3e3ed" stroke-opacity=".45" stroke-width="1.5" fill="none"/></svg>""")
    return "".join(s)


if __name__ == "__main__":
    t = float(sys.argv[1])
    a = np.load("fastrec/run-14083.npz")["a"]
    j = min(round(t * 10), len(a) - 1)
    rows = a[j : j + (round(float(sys.argv[2]) * 10) if len(sys.argv) > 2 else 1)]
    inputs = encode(rows[:, :20], np.load("fastrec/field.npz")["field"])
    if len(rows) == 1:
        Path("fastrec/observation.svg").write_text(svg(rows[0], inputs[0]))
    else:

        def render(pair):
            return sp.check_output(
                ["rsvg-convert", "-z", "3", "-b", "#061622"], input=svg(*pair).encode()
            )

        cmd = [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-f",
            "image2pipe",
            "-framerate",
            "10",
            "-vcodec",
            "png",
            "-i",
            "-",
            "-c:v",
            "libx264",
            "-crf",
            "15",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            "fastrec/model-view.mp4",
        ]
        with ThreadPoolExecutor(4) as pool, sp.Popen(cmd, stdin=sp.PIPE) as enc:
            for frame in pool.map(render, zip(rows, inputs)):
                enc.stdin.write(frame)
            enc.stdin.close()
            if enc.wait() != 0:
                raise RuntimeError("FFmpeg failed")
