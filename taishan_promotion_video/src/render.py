"""Use raw RGB, render in shot order. See README for commands."""

import os
import sys

os.environ["OPENBLAS_NUM_THREADS"] = "1"
import multiprocessing as mp
import subprocess as sp
from pathlib import Path

import cv2 as cv
import numpy as np
from timeline import CUTS, END, FPS

from film import build, frame, preload, root

cache = Path(os.getenv("TS_FRAMES", str(build / "frames")))
out = Path(os.getenv("TS_OUTPUT", str(root / "deliverables")))
out.mkdir(exist_ok=True, parents=True)


def image(f):
    a = frame(f)
    return cv.resize(a, (384, 216), interpolation=cv.INTER_AREA)[:, :, ::-1]


def board():
    frames = []
    for (n, k), (last, _) in zip(CUTS, CUTS[1:]):
        f = (n + last) // 2
        frames.append(f)
    frames = sorted(frames + [24, 72, 95])
    with mp.Pool(4) as pool:
        imgs = pool.map(image, frames, chunksize=1)
    j = 4
    while len(imgs) % j:
        imgs.append(np.zeros_like(imgs[0]))
    cv.imwrite(
        str(build / "board.jpg"),
        np.vstack([np.hstack(imgs[i : i + j]) for i in range(0, len(imgs), j)]),
        [cv.IMWRITE_JPEG_QUALITY, 93],
    )


def make_cover():
    a = frame(1344)
    cv.imwrite(str(out / "Taishan_final_cover.jpg"), a[:, :, ::-1], [cv.IMWRITE_JPEG_QUALITY, 97])


def one(f):
    path = cache / f"{f:03}.png"
    if not path.exists() or os.getenv("REPLACE") == "1":
        a = frame(f)
        tmp = path.with_suffix(".tmp.png")
        if not cv.imwrite(str(tmp), a[:, :, ::-1], [cv.IMWRITE_PNG_COMPRESSION, 1]):
            raise IOError(tmp)
        tmp.replace(path)
    return f


def render():
    (cache).mkdir(exist_ok=True)
    frames = range(END)
    if len(sys.argv) > 2:
        frames = range(int(sys.argv[2]), int(sys.argv[3]))
    with mp.Pool(int(os.getenv("JOBS", "8"))) as pool:
        for f in pool.imap_unordered(one, frames, chunksize=3):
            if f % 30 == 0:
                print("rendered", f, flush=True)


def encode():
    if any(not (cache / f"{i:03}.png").exists() for i in range(END)):
        raise ValueError("Render all frames first.")
    common = [
        "ffmpeg",
        "-y",
        "-loglevel",
        "warning",
        "-threads",
        "6",
        "-thread_queue_size",
        "96",
        "-framerate",
        str(FPS),
        "-i",
        str(cache / "%03d.png"),
        "-i",
        str(build / "soundtrack.wav"),
        "-map",
        "0:v",
        "-map",
        "1:a",
        "-t",
        str(END / FPS),
        "-r",
        str(FPS),
        "-vf",
        "scale=out_color_matrix=bt709:out_range=tv:flags=lanczos+accurate_rnd,setsar=1",
        "-colorspace",
        "bt709",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-metadata",
        "title=台山，见一面",
        "-threads",
        "10",
    ]
    sp.run(
        common
        + [
            "-c:v",
            "libx264",
            "-profile:v",
            "high",
            "-crf",
            "18",
            "-maxrate",
            "15M",
            "-bufsize",
            "21M",
            "-preset",
            "medium",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            str(out / "Taishan_final.mp4"),
        ],
        check=True,
    )
    sp.run(
        common
        + [
            "-c:v",
            "prores_ks",
            "-profile:v",
            "3",
            "-pix_fmt",
            "yuv422p10le",
            "-bsf:v",
            "prores_metadata=color_primaries=bt709:color_trc=bt709:colorspace=bt709",
            "-movflags",
            "write_colr",
            "-c:a",
            "pcm_s24le",
            str(out / "Taishan_final_master.mov"),
        ],
        check=True,
    )


if __name__ == "__main__":
    if sys.argv[1] in ("frames", "board"):
        preload()
    if sys.argv[1] == "board":
        board()
        make_cover()
    elif sys.argv[1] == "frames":
        render()
    elif sys.argv[1] == "encode":
        encode()
    else:
        raise ValueError(sys.argv[1])
