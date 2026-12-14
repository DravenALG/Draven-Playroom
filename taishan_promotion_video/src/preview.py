"""Create paired macro and print previews from the decoded film."""

import os
import subprocess as sp
from pathlib import Path

from timeline import CLOSE, CUT, STAMP, TRACK

root = Path(__file__).resolve().parents[1]
out = Path(os.getenv("TS_OUTPUT", str(root / "deliverables")))
frames = [58, 91] + [f for i, c in TRACK for f in (i + 19, i + CUT + 28)] + [CLOSE + 37, STAMP + 30]


def tile(which, w, h, x, y, name):
    select = "+".join(f"eq(n,{n})" for n in which)
    sp.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-y",
            "-threads",
            "5",
            "-i",
            str(out / "Taishan_final.mp4"),
            "-vf",
            f"select='{select}',scale={w}:{h}:flags=lanczos,tile={x}x{y}:padding=4:color=0x100f0e",
            "-frames:v",
            "1",
            "-q:v",
            "2",
            str(out / f"Taishan_final_{name}.jpg"),
        ],
        check=True,
    )


tile(frames, 736, 414, 2, 13, "storyboard")
tile(
    [
        58,
        121,
        171,
        267,
        329,
        388,
        439,
        479,
        532,
        574,
        632,
        688,
        742,
        787,
        839,
        885,
        938,
        980,
        1042,
        1090,
        1143,
        1193,
        1260,
        1340,
    ],
    512,
    288,
    4,
    6,
    "preview",
)

# Still from the fully legible part of the opening, before the granite reveal.
tile([58], 1920, 1080, 1, 1, "opening")
