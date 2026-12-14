"""Postmarked Taishan. Original music, sampled piano, physical modelling and foley."""

import os
import re
import subprocess
from functools import lru_cache
from pathlib import Path

# Keep the convolution normalisation deterministic across BLAS thread counts.
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"

import numpy as np
import scipy.signal as sg
import soundfile as sf
from timeline import END, FPS, LENGTH, STAMP

R = 48000
root = Path(__file__).resolve().parents[1]
build = root / "build"
build.mkdir(exist_ok=True)
rng = np.random.default_rng(511)
out = np.zeros((END * R // FPS, 2))
wet = np.zeros_like(out)


def grid(d):
    return np.arange(round(R * d)) / R


def filt(x, b):
    return sg.sosfilt(sg.butter(2, b, fs=R, btype="bandpass", output="sos"), x)


def hiss(t, lo=300, hi=4200):
    x = filt(rng.normal(size=len(t)), [lo, hi])
    return x / (x.std() + 1e-9)


def add(start, x, g=0.1, pan=0, room=0.2):
    i = round(start * R)
    end = min(i + len(x), len(out))
    if i < 0:
        x = x[-i:]
        i = 0
    if i >= end:
        return
    y = (x[: end - i, None] if x.ndim == 1 else x[: end - i]) * np.sqrt([1 - pan, 1 + pan]) * g
    out[i:end] += y
    wet[i:end] += room * y


def pitch(n):
    return 440 * 2 ** ((n - 69) / 12)


def fade(t, a, b):
    return np.clip((t - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((t - a) / (b - a), 0, 1))


def wave(a, d, g):
    t = grid(d)
    for pan in [-0.82, 0.82]:
        u = t / d
        water = hiss(t, 75, 690) * 0.64 + hiss(t, 670, 8700) * (0.19 + 0.31 * np.sin(u * 3.4) ** 4)
        mod = hiss(t, 1, 4)
        water *= np.sin(u * np.pi) ** 1.6 * (0.77 + 0.09 * mod + 0.03 * hiss(t, 8, 22))
        add(a, water, g, pan, 0.09)


# Four slow beats per double image. D major pentatonic, with an open bass.
beat = LENGTH / FPS / 4
bar = beat * 4


@lru_cache(None)
def key(n):
    midi = int(round(n / 3)) * 3
    lib = root / "assets" / "piano"
    path = lib / (("C", "Ds", "Fs", "A")[(midi % 12) // 3] + str(midi // 12 - 1) + ".mp3")
    x, sr = sf.read(path, always_2d=True)
    x = x[max(0, np.argmax(np.abs(x).max(axis=1) > 0.002) - 165) :]
    # Leave a little of the Yamaha hammer attack under the felt colour.
    x = sg.sosfilt(
        sg.butter(2, [38, 2200 + max(n - 57, 0) * 68], btype="bandpass", fs=sr, output="sos"),
        x,
        axis=0,
    )
    x /= np.mean(x[:17000] ** 2) ** 0.5 + 1e-6
    t = np.arange(0, min(len(x) - 2, 6 * sr), sr / R * 2 ** ((n - midi) / 12))
    return np.stack([np.interp(t, np.arange(len(x)), v) for v in x.T], axis=1)


def piano(at, n, v, d=4.25):
    x = key(n)
    t = grid(d)
    e = fade(t, 0, 0.004) * (1 - fade(t, d * 0.48, d)) * np.exp(-t * 0.08)
    add(at, x[: len(t)] * e[:, None], v * 0.038, (n - 57) * 0.009, 0.52)


def harmonic(at, n, v, pan=0.2):
    # Touched-string harmonics. The attack couples to a lower wood resonance.
    t = grid(4.4)
    f = pitch(n)
    a = 2 * np.pi * f * (t + 0.000047 * (1 - np.exp(-t * 49)))
    signal = np.zeros_like(t)
    for k, w in enumerate([1, 0.26, 0.139, 0.11, 0.038, 0.023, 0.013], 1):
        phase = a * k * (1 + 0.000065 * (k * k - 1))
        signal += (
            w
            * (0.72 * np.sin(phase) + 0.28 * np.sin(phase * 1.00063))
            * np.exp(-t * (0.86 + 0.39 * k))
        )
    signal += 0.24 * np.sin(a / 2) * np.exp(-t * 6) + 0.08 * np.sin(2 * np.pi * 159 * t) * np.exp(
        -t * 21
    )
    signal += hiss(t, 650, 4700) * np.exp(-t * 98) * 0.075
    add(at, signal * fade(t, 0, 0.002) * (1 - fade(t, 2.8, 4.4)), v * 0.075, pan, 0.68)


def xiao(at, n, d, level, up=0):
    t = grid(d)
    # Lip angle, a small late vibrato, air and a continuous slide into the next pitch.
    move = up * fade(t, d * 0.59, d * 0.84)
    glide = -0.27 * np.exp(-t * 18) - 0.11 * fade(t, d * 0.79, d)
    vib = 0.085 * np.sin(2 * np.pi * (4.65 * t + 0.066 * t * t)) * fade(t, 0.3, 0.88)
    noise = hiss(t, 3.5, 12)
    fq = pitch(n) * 2 ** ((move + glide + vib + 0.012 * noise) / 12)
    phase = np.cumsum(fq * 2 * np.pi / R)
    breath = hiss(t, 1140, 5300)
    amp = fade(t, 0, 0.33) * (1 - fade(t, d * 0.6, d))
    signal = (
        np.sin(phase)
        + 0.22 * np.sin(phase * 2 + 0.6)
        + 0.088 * np.sin(phase * 3 + 1)
        + 0.022 * np.sin(phase * 5)
    )
    signal += 0.045 * breath + 0.02 * hiss(t, pitch(n) - 65, pitch(n) + 140)
    signal *= 0.96 + 0.027 * noise + 0.028 * np.sin(phase * 0.005)
    add(at, signal * amp, 0.024 * level, -0.21, 0.79)
    add(at - 0.12, hiss(t, 920, 3500) * np.sin(np.pi * t / d) ** 2, 0.00105 * level, -0.12, 0.76)


def resonance(at, n, d, v):
    t = grid(d)
    p = pitch(n)
    for sign in [-1, 1]:
        phase = 2 * np.pi * t * p * (1 + 0.0011 * sign) + 0.12 * np.sin(t * 2.8 + sign)
        x = np.sin(phase) + 0.28 * np.sin(phase * 2) + 0.068 * np.sin(phase * 3.0)
        add(at, x * fade(t, 0, 1.33) * (1 - fade(t, d * 0.54, d)), 0.008 * v, 0.68 * sign, 0.65)


def room(dry, send, dur):
    y = dry.copy()
    for k in (0, 1):
        t = grid(dur)
        ir = (
            filt(rng.normal(size=len(t)), [170, 4600])
            * np.exp(-t * 6.3 / dur)
            * fade(t, 0.013, 0.081)
        )
        ir /= np.linalg.norm(ir)
        for a, v in [(0.045, 0.20), (0.077, 0.21), (0.131, 0.15)]:
            ir[round((a + 0.005 * k) * R)] += v
        y[:, k] += sg.fftconvolve(send[:, k] * 0.81 + send[:, 1 - k] * 0.19, ir)[: len(out)] * 0.72
    return y


# Each bar has its own rests. The high three-note motif migrates from strings to piano.
harmonic(0.37, 81, 0.82)
harmonic(1.87, 76, 0.42, -0.26)
resonance(0, 50, 6.6, 0.71)
piano(2.51, 69, 0.51, 3.2)
bars = [
    # low note, interval and right-hand events [beats, MIDI, dynamic]
    (38, 57, [(0.06, 74, 0.91), (1.50, 76, 0.55), (2.09, 69, 0.73), (3.48, 66, 0.4)]),
    (47, 54, [(0.13, 71, 0.83), (1.85, 69, 0.58), (2.94, 64, 0.51)]),
    (43, 50, [(0, 66, 0.79), (1.47, 64, 0.61), (2.54, 62, 0.78)]),
    (45, 52, [(0.75, 59, 0.57), (1.75, 64, 0.78), (3, 69, 0.62), (3.48, 71, 0.38)]),
    (38, 57, [(0.11, 74, 0.86), (2.27, 66, 0.47)]),
    (47, 54, [(0.21, 69, 0.62), (1.9, 66, 0.47), (3.40, 64, 0.38)]),
    (43, 50, [(0.04, 62, 0.83), (0.96, 66, 0.51), (2.02, 71, 0.79), (3.52, 69, 0.53)]),
    (42, 49, [(0.10, 69, 0.73), (1.02, 74, 0.88), (2.48, 76, 0.55), (3.01, 78, 0.58)]),
    (40, 47, [(0.05, 76, 0.84), (1.74, 71, 0.58), (2.9, 69, 0.67)]),
    (
        43,
        50,
        [(0.12, 71, 0.78), (0.98, 74, 0.81), (1.54, 76, 0.44), (2.11, 78, 0.88), (3.49, 81, 0.56)],
    ),
    (45, 52, [(0.06, 76, 0.75), (1.42, 74, 0.63), (2.44, 69, 0.77)]),
    (38, 57, [(0.10, 66, 0.61), (0.32, 69, 0.50), (1.86, 74, 0.62)]),
]
for i, (bass, fifth, notes) in enumerate(bars, 1):
    a = i * bar
    piano(a, bass, 0.61 if i != 12 else 0.53, 4.65)
    piano(a + beat * (0.55 if i % 2 else 0.76), fifth, 0.385, 3.91)
    if i in [2, 4, 6, 7, 9, 10]:
        piano(a + 2.38 * beat, bass + 12, 0.34, 2.05)
    for dt, n, v in notes:
        piano(a + dt * beat + rng.uniform(-0.017, 0.017), n, v, 3.7)
    resonance(a - 0.68, bass + 12, 5.04, 0.69)
    resonance(a - 0.26, fifth, 4.48, 0.49)
for t, n, g in [
    (5.64, 81, 0.35),
    (8.19, 78, 0.46),
    (9.93, 76, 0.29),
    (11.99, 74, 0.51),
    (14.98, 76, 0.46),
    (16.38, 81, 0.42),
    (18.38, 86, 0.37),
    (22.25, 78, 0.38),
    (24.47, 74, 0.36),
    (26.77, 83, 0.29),
    (30.38, 81, 0.37),
    (32.07, 76, 0.32),
    (35.39, 86, 0.48),
    (38.86, 81, 0.4),
    (39.28, 76, 0.28),
    (43.67, 81, 0.65),
]:
    harmonic(t, n, g, 0.29 if n > 77 else -0.27)
for args in [
    (10.51, 66, 2.22, 0.42, -2),
    (13.02, 62, 2.78, 0.48, 2),
    (16.86, 69, 2.49, 0.84, 2),
    (19.13, 74, 2.66, 0.74, -3),
    (21.75, 69, 2.03, 0.62, 0),
    (30.45, 64, 2.91, 0.56, 2),
    (33.73, 69, 2.64, 0.73, 2),
    (36.28, 74, 2.49, 0.76, 2),
    (38.46, 71, 2.26, 0.49, -2),
]:
    xiao(*args)
music = room(out, wet, 4.9)
out[:] = 0
wet[:] = 0


# Diegetic detail is kept on a separate bus, independent of the piano sustain.
def paper_sound(at, d, g):
    t = grid(d)
    w = hiss(t, 700, 5200) * (0.84 + 0.18 * hiss(t, 22, 65))
    w *= np.sin(np.pi * t / d) ** 1.7
    add(at, w, g, -0.16, 0.13)


paper_sound(0.02, 1.15, 0.0036)
paper_sound(0.43, 1.61, 0.0029)
paper_sound(1.77, 1.08, 0.0021)
paper_sound(37.25, 0.61, 0.0032)
paper_sound(37.63, 0.78, 0.0027)
paper_sound(40.69, 1.33, 0.0038)
paper_sound(42.43, 1.10, 0.0021)
for at, d, g in [
    (15.96, 4.49, 0.0077),
    (18.67, 4.58, 0.0068),
    (21.04, 3.64, 0.0051),
    (29.73, 4.51, 0.0045),
    (37.13, 5, 0.0035),
]:
    wave(at, d, g)
for j in range(124):
    at = rng.uniform(23.84, 28.57)
    t = grid(0.088)
    add(
        at,
        hiss(t, 1800, 9800) * np.exp(-rng.uniform(81, 241) * t),
        rng.uniform(0.0008, 0.0038),
        rng.uniform(-0.46, 0.46),
        0.05,
    )
t = grid(0.73)
for at, g in [(34.01, 0.041), (35.46, 0.025)]:
    v = np.sin(2 * np.pi * (98 * t + 1.92 * (1 - np.exp(-54 * t)))) * np.exp(-18 * t)
    v += 0.47 * np.sin(2 * np.pi * 194 * t) * np.exp(-24 * t)
    v += 0.51 * hiss(t, 620, 4330) * np.exp(-98 * t)
    add(at, v * fade(t, 0, 0.0018), g, 0.075, 0.73)
t = grid(0.46)
a = STAMP / FPS
pressure = np.sin(2 * np.pi * (106 * t + 0.9 * (1 - np.exp(-51 * t)))) * np.exp(-31 * t)
pressure += 0.7 * hiss(t, 340, 2350) * np.exp(-101 * t)
add(a, pressure * fade(t, 0, 0.0012), 0.058, -0.05, 0.28)
add(a + 0.065, hiss(t, 320, 1500) * np.exp(-111 * t), 0.015, 0.09, 0.21)
atmos = room(out, wet, 2.2)
t = grid(END / FPS)
gate = fade(t, 0, 0.32) * (1 - fade(t, 44.17, 45.996))
music *= gate[:, None]
atmos *= gate[:, None]


def master(y, name):
    # Set the integrated delivery level by measuring each stereo mix separately.
    y = sg.sosfilt(sg.butter(2, 36, btype="highpass", output="sos", fs=R), y, axis=0)
    y = 0.84 * np.tanh(5.4 * y / 0.84)
    temp = build / name
    sf.write(temp, y, R, subtype="PCM_24")
    result = subprocess.run(
        [
            "ffmpeg",
            "-nostats",
            "-hide_banner",
            "-i",
            str(temp),
            "-af",
            "ebur128=peak=true",
            "-f",
            "null",
            "-",
        ],
        check=True,
        stderr=subprocess.PIPE,
    )
    log = result.stderr.decode().split("Summary:")[-1]
    peak = float(re.search(r"Peak:\s*([-\d.]+) dBFS", log)[1])
    loud = float(re.search(r"I:\s*([-\d.]+) LUFS", log)[1])
    delta = min(-16.0 - loud, -1.35 - peak)
    print(name, peak, loud, delta, flush=True)
    sf.write(temp, y * (10 ** (delta / 20)), R, subtype="PCM_24")


master(music, "music.wav")
master(music + atmos, "soundtrack.wav")
