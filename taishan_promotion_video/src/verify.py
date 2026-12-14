"""Check decoded duration, frame cadence, color tags, silence, peaks and attributions."""

import hashlib
import json
import os
import re
import subprocess as sp
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from timeline import CLOSE, CUT, CUTS, END, FPS, INVITATION, LENGTH, OPEN, STAMP, TRACK

root = Path(__file__).resolve().parents[1]
out = Path(os.getenv("TS_OUTPUT", str(root / "deliverables")))


def check(path):
    raw = sp.check_output(
        ["ffprobe", "-v", "error", "-show_streams", "-print_format", "json", str(path)]
    )
    streams = json.loads(raw)["streams"]
    v, a = streams
    assert [v["width"], v["height"]] == [1920, 1080] and v["avg_frame_rate"] == "30/1"
    assert (v["codec_name"], a["codec_name"]) == (
        ("h264", "aac") if path.suffix == ".mp4" else ("prores", "pcm_s24le")
    )
    assert int(v["nb_frames"]) == END and int(a["sample_rate"]) == 48000 and int(a["channels"]) == 2
    assert all(abs(float(s["duration"]) - END / FPS) < 0.002 for s in streams)
    assert all(v[k] == "bt709" for k in ("color_space", "color_transfer", "color_primaries"))
    if path.suffix == ".mov":
        assert v["profile"] == "HQ" and v["pix_fmt"] == "yuv422p10le"
    p = sp.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-threads",
            "5",
            "-i",
            str(path),
            "-an",
            "-vf",
            "scale=160:90:flags=area",
            "-pix_fmt",
            "gray",
            "-threads",
            "2",
            "-f",
            "rawvideo",
            "-",
        ],
        check=True,
        stdout=sp.PIPE,
    )
    decoded = np.frombuffer(p.stdout, "u1").reshape(END, 90, 160).astype(np.float32)
    low = np.flatnonzero(decoded[10:-15].mean(axis=(1, 2)) < 2)
    assert not len(low), low
    lum = np.abs(np.diff(decoded, axis=0)).mean(axis=(1, 2))
    print(
        path.name,
        "opening into granite luma change",
        round(float(lum[OPEN - 1]), 3),
        "max during pull-back",
        round(float(max(lum[CLOSE + 52 : STAMP])), 3),
        flush=True,
    )
    assert INVITATION == "走进看看"
    for f in (31, 52, 68):
        # Each of the four character cells must contain ink over the light paper.
        for left in (61, 71, 80, 89):
            cell = decoded[f, 33:40, left : left + 9]
            assert cell.max() - cell.min() > 62, (f, left)
    # The granite reveal extends into row 40. Test only the seven rows containing strokes.
    assert np.ptp(decoded[12, 33:40, 61:99]) < 35
    assert np.ptp(decoded[89, 33:40, 61:99]) < 35
    print("Opening verified", INVITATION, "at 1.03s, 1.73s and 2.27s")
    assert lum[OPEN - 1] < 4
    assert max(lum[20:OPEN]) < 23
    assert np.min(lum[8:-15]) > 0, "Identical adjacent images"
    # Rapid changes are expected at chapter boundaries & the short chemical reveal.
    allowed = {n - 1 for n, k in CUTS[1:]}
    for n, c in TRACK:
        allowed.update(range(n + CUT - 1, n + CUT + 6))
        # The two stages must have an uninterrupted high-contrast caption above the arc.
        for f in (n + 20, n + 71):
            line = decoded[f, 35:44, 61:99]
            assert line.max() - line.min() > 65, (c.title, f)
    anomalies = [i + 1 for i, x in enumerate(lum) if x > 36 and i not in allowed]
    assert not anomalies, anomalies
    assert np.max(lum[CLOSE + 14 : END - 23]) < 31
    p = sp.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-i",
            str(path),
            "-vn",
            "-af",
            "ebur128=peak=true",
            "-f",
            "null",
            "-",
        ],
        check=True,
        stderr=sp.PIPE,
    )
    info = p.stderr.decode().split("Summary:")[-1]
    peak = float(re.search(r"Peak:\s*([-\d.]+) dBFS", info)[1])
    loud = float(re.search(r"I:\s*([-\d.]+) LUFS", info)[1])
    assert peak <= -1 and -17 < loud < -15
    print(
        path.name,
        "|",
        v["codec_name"],
        v["profile"],
        v["pix_fmt"],
        a["codec_name"],
        "| 1380 frames / 46s | 48 kHz stereo |",
        loud,
        "LUFS |",
        peak,
        "dBTP |",
        path.stat().st_size,
        "bytes",
        flush=True,
    )


if __name__ == "__main__":
    assert len(TRACK) == 11 and CUT == 42 and LENGTH - CUT == 60
    assert [c.title for _, c in TRACK] == [
        "石花山",
        "台城步行街",
        "台山一中",
        "梅家大院",
        "上川岛",
        "下川岛",
        "台山黄鳝饭",
        "汶村五味鹅",
        "台山生蚝",
        "排球之乡",
        "华侨之乡",
    ]
    assert [i for i, k in CUTS] == [0] + [i for n, c in TRACK for i in (n, n + CUT)] + [
        CLOSE,
        STAMP,
        END,
    ]
    for stem in ("music", "soundtrack"):
        x, hz = sf.read(root / "build" / f"{stem}.wav")
        assert x.shape == (END * 48000 // FPS, 2) and hz == 48000
        assert np.max(abs(x)) < 0.9 and np.max(abs(x[-10:])) < 0.001
    print("11 paired chapters. 42 + 60 frames per chapter. Both 24-bit stems OK.")
    folder = root / "assets" / "photographs"
    for row in json.loads((folder / "sources.json").read_text()):
        assert hashlib.sha256((folder / row["file"]).read_bytes()).hexdigest() == row["sha256"]
    print("Source checksums OK. Shot boundaries:", len(CUTS) - 1, flush=True)
    for name in sys.argv[1:] or ["Taishan_final.mp4", "Taishan_final_master.mov"]:
        check(out / name)
