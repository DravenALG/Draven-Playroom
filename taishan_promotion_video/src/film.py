"""Frame-exact motion design. Each edit uses a shared horizon or a circular match."""

from functools import lru_cache
from math import cos, pi, sin
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from timeline import CLOSE, CUT, END, INVITATION, LENGTH, OPEN, STAMP, TRACK, WORDS

cv.setNumThreads(1)
root = Path(__file__).resolve().parents[1]
art = root / "assets"
build = root / "build"
build.mkdir(exist_ok=True, parents=True)
W, H = 1920, 1080
# RGB throughout the compositor
Y, X = np.mgrid[0:540, 0:960].astype("f")
X = X / 960 - 0.5
Y = Y / 540
radial = X * X * 2.25 + (Y - 0.5) ** 2


def clamp(a):
    return np.clip(a, 0, 1)


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3 - 2 * t)


def full(mat):
    return cv.resize(mat, (W, H), interpolation=cv.INTER_LINEAR)


def byte(a):
    return np.clip(a, 0, 255).astype("uint8")


def load(path):
    if not Path(path).exists():
        raise FileNotFoundError(path)
    return cv.cvtColor(cv.imread(str(path)), cv.COLOR_BGR2RGB)


@lru_cache(16)
def fnt(size):
    return ImageFont.truetype(str(art / "font/LXGWWenKai-Regular.ttf"), int(size))


@lru_cache(16)
def textmat(text, size, tracking):
    font = fnt(size)
    w = [font.getlength(c) for c in text]
    img = Image.new("L", (int(sum(w) + tracking * (len(text) - 1) + size), size * 2), 0)
    d = ImageDraw.Draw(img)
    pos = size / 2
    for c, ww in zip(text, w):
        d.text((pos, size), c, fill=255, font=font, anchor="lm", stroke_width=2 if size > 80 else 0)
        pos += ww + tracking
    return np.array(img.crop(img.getbbox()))


def write(a, text, x, y, size, tracking, col, op=1, shadow=0):
    # Supersampled glyphs. No vector approximations of the Chinese strokes.
    if op <= 0:
        return
    mask = textmat(text, 300, round(300 * tracking))
    w = round(mask.shape[1] * size / 300)
    h = round(mask.shape[0] * size / 300)
    alpha = cv.resize(mask, (w, h), interpolation=cv.INTER_AREA).astype("f") / 255 * op
    x = round(x - w * 0.5)
    y = round(y - h * 0.5)
    if shadow:
        p = 40
        under = a[y - p : y + h + p, x - p : x + w + p]
        blur = cv.GaussianBlur(np.pad(alpha, p), (0, 0), 8)
        under[:] = byte(under * (1 - shadow * blur[:, :, None]))
    area = a[y : y + h, x : x + w]
    area[:] = byte(area + (np.float32(col) - area) * alpha[:, :, None])


def paper():
    # Fictional postmark on textured paper.
    r = np.random.default_rng(222)
    w, h = 3100, 2100
    background = Image.new("RGB", (w, h), (231, 215, 174))
    d = ImageDraw.Draw(background)
    red = (153, 46, 23)
    mid = (1550, 1160)
    for radius, thick in [(803, 17), (773, 5), (609, 11), (595, 4)]:
        d.ellipse(
            (1550 - radius, 1160 - radius, 1550 + radius, 1160 + radius), outline=red, width=thick
        )
    for i in range(120):
        u = i * pi / 60
        inner_radius = 739 if i % 5 else 730
        d.line(
            (
                1550 + inner_radius * sin(u),
                1160 + inner_radius * cos(u),
                1550 + 758 * sin(u),
                1160 + 758 * cos(u),
            ),
            fill=red,
            width=6,
        )
    for i, c in enumerate("廣東台山"):
        u = (i - 1.5) * 0.174
        glyph = Image.new("RGBA", (166, 166))
        ImageDraw.Draw(glyph).text((83, 83), c, font=fnt(80), fill=red, anchor="mm", stroke_width=2)
        g = glyph.rotate(-u * 180 / pi, resample=Image.Resampling.BICUBIC)
        background.paste(g, (int(1550 + 678 * sin(u) - 83), int(1160 - 678 * cos(u) - 83)), g)
    d.line((982, 965, 2118, 965), fill=red, width=9)
    d.line((982, 1355, 2118, 1355), fill=red, width=9)
    d.text(mid, "台  山", fill=red, font=fnt(244), anchor="mm", stroke_width=5)
    d.text((1550, 1522), "T A I S H A N", fill=red, font=fnt(80), anchor="mm")
    p = np.asarray(background).astype("f")
    noise = r.standard_normal((h, w), dtype=np.float32)
    noise += cv.resize(r.standard_normal((170, 220), dtype=np.float32), (w, h)) * 0.61
    noise += cv.resize(r.standard_normal((12, 16), dtype=np.float32), (w, h)) * 1.12
    dry = clamp((noise - 0.81) * 1.3) * 0.5 * (p[:, :, 0] < 170)
    p += (np.float32([221, 207, 170]) - p) * dry[:, :, None] + noise[:, :, None] * 6
    return byte(p)


def camera(a, z=1, x=0.5, y=0.5, roll=0, cy=0.5, cx=0.5, color=None):
    h, w = a.shape[:2]
    k = max(W / w, H / h) * z
    m = cv.getRotationMatrix2D((x * w, y * h), roll, k)
    m[:, 2] += [W * cx - x * w, H * cy - y * h]
    return cv.warpAffine(
        a,
        m,
        (W, H),
        flags=cv.INTER_LINEAR,
        borderMode=cv.BORDER_REFLECT_101 if color is None else cv.BORDER_CONSTANT,
        borderValue=color or 0,
    )


def texture(t, n=0):
    # Turbulent luminous mist. Procedural velocity field gently carries detail upward.
    seed = np.random.default_rng(22 + n)
    x = X * 1.5
    y = Y + 0.44 * t
    z = X * 0.0
    for i, s in enumerate([5, 9, 18, 32, 67, 125]):
        buf = seed.standard_normal((s + 3, s + 3), dtype=np.float32)
        v = x + 0.033 * np.sin(y * 5 - t * 1.75) + 0.021 * z
        z += cv.remap(
            buf,
            (v + t * 0.042) * s,
            (y + 0.012 * z) * s,
            cv.INTER_LINEAR,
            borderMode=cv.BORDER_WRAP,
        ) * (0.65**i)
    return z


# All the screen coordinates below are in pixels at 1920x1080.
xx = np.arange(W, dtype="f")[None, :] - W * 0.5
yy = np.arange(H, dtype="f")[:, None]
AXIS = 562.0


def arc(drop=174.0, top=AXIS):
    radius = (960**2 + drop * drop) / (2 * drop)
    return top + radius - np.sqrt(radius * radius - xx * xx)


def exposure(a, mul=1, offset=0):
    return cv.LUT(
        a,
        byte(
            np.arange(256, dtype="f")[:, None, None] * np.broadcast_to(np.float32(mul), (3,))
            + np.float32(offset)
        ),
    )


def mix(a, b, t):
    if isinstance(t, np.ndarray) and t.ndim == 2 and (np.ndim(a) != 2 or np.ndim(b) != 2):
        t = t[:, :, None]
    return a * (1 - t) + b * t


@lru_cache(None)
def src(key):
    if key == "paper":
        return paper()
    if key in ("island", "mei", "street", "rail"):
        return load(art / "photographs" / f"{key}.jpg")
    return load(art / "design" / f"{key}.png")


@lru_cache(1)
def sand():
    rng = np.random.default_rng(101)
    t = rng.standard_normal((H, W), dtype="f") * 0.82
    for h, w, amt in [(10, 15, 0.45), (185, 402, 0.19), (604, 890, 0.45)]:
        t += (
            cv.resize(rng.standard_normal((h, w), dtype="f"), (W, H), interpolation=cv.INTER_CUBIC)
            * amt
        )
    return t[:, :, None]


# Original photographed / drawn architectural plates are printed as the recessed
# interior of a circular seal. The engraving and light move relative to the rim.
INK = {
    "park": ((30, 26, 25), (250, 198, 127), (90, 34, 26), 0.563),
    "island": ((13, 38, 51), (242, 222, 180), (9, 33, 46), 0.49),
    "stove": ((49, 22, 15), (255, 208, 137), (73, 26, 15), 0.349),
    "goosehouse": ((42, 22, 19), (249, 213, 160), (104, 35, 22), 0.343),
    "fishery": ((12, 39, 50), (230, 231, 205), (23, 51, 55), 0.486),
    "sports": ((37, 17, 11), (255, 215, 148), (107, 29, 14), 0.192),
    "rail": ((49, 28, 22), (243, 211, 157), (70, 23, 16), 0.592),
    "school": ((14, 40, 52), (226, 218, 189), (7, 27, 38), 0.649),
    "isles": ((22, 64, 68), (234, 217, 173), (19, 58, 69), 0.60),
    "street": ((55, 20, 19), (240, 187, 106), (83, 20, 16), 0.55),
    "mei": ((30, 35, 31), (233, 216, 167), (28, 49, 48), 0.57),
}


def photogravure(key, u):
    low, high, bg, center = INK[key]
    a = src(key)
    # Low-angle light on concentric die-cut rings, finer inlaid beading and line illustration.
    crest = arc(176 - 13 * u)
    depth = yy - crest
    dx = -1 if key in ("street", "isles", "island", "fishery", "sports") else 1
    z = 1.023 + 0.071 * (u if dx > 0 else 1 - u)
    img = camera(a, z, 0.5 + dx * (u - 0.5) * 0.018, center + 0.014 * (u - 0.5), cy=0.786)
    lum = cv.cvtColor(img, cv.COLOR_RGB2GRAY).astype("f") / 255
    hatch = 0.082 * np.sin((0.93 * yy + 0.36 * xx) * 1.75) + 0.04 * np.sin(
        (0.62 * yy - 0.5 * xx) * 1.92
    )
    value = clamp((lum - 0.12) * 1.29 + hatch + sand()[:, :, 0] * 0.035)
    if key in ("mei", "street"):
        value = clamp((lum + 0.018) ** 0.81 + hatch * 1.19)
    if key == "island":
        value = clamp((lum - 0.14) * 1.21 + hatch * 0.93 + sand()[:, :, 0] * 0.027)
    if key == "rail":
        value = clamp((lum - 0.17) * 1.52 + hatch * 0.6 + sand()[:, :, 0] * 0.031)
    if key == "sports":
        value = clamp((lum - 0.06) * 1.17 + hatch * 0.35)
    r = 960 * 960 / (2 * (176 - 13 * u)) + (176 - 13 * u) / 2
    band = r - np.hypot(xx, yy - AXIS - r)
    theta = np.arctan2(xx, AXIS + r - yy)
    light = 0.67 + 0.33 * np.cos((xx + 655 - u * 1140) / 520)
    beads = smooth(6.0, 4.6, np.hypot(np.remainder(theta * r + u * 41, 25) - 12, band - 23))
    detail = 0.7 * smooth(-1, 1, band)
    detail -= 0.55 * smooth(2, 3, band)
    detail += 0.71 * smooth(6, 7, band)
    detail -= 0.72 * smooth(11, 12, band)
    detail += beads * 0.77
    detail += 0.78 * smooth(32, 33, band) - 0.65 * smooth(34, 35, band)
    detail += 0.85 * smooth(39, 40, band) - 0.8 * smooth(44, 45, band)
    inks = mix(np.float32(low), np.float32(high), mix(detail * light, value, smooth(49, 51, band)))
    inks += np.float32([11, 9, 7]) * np.exp(-np.abs(band - 64) / 59)[:, :, None]
    wide = np.exp(-(((xx + 500 - u * 840) / 857) ** 2) - ((yy - 544) / 540) ** 2)
    surface = np.float32(bg) + wide[:, :, None] * np.float32([14, 13, 10]) + sand() * 2.4
    return byte(mix(surface, inks, smooth(-1, 1, depth)))


def postal_imprint(u):
    # A single weathered postal impression. Follow its real outer circumference.
    a = src("paper")
    zoom = 3.7 + 0.23 * u
    r = 803 * (W / a.shape[1]) * zoom
    rot = -0.034 + 0.068 * u
    mat = cv.getRotationMatrix2D((1550, 1160), rot * 180 / pi, W * zoom / a.shape[1])
    mat[:, 2] += [960 - 1550, AXIS + r - 1160]
    return cv.warpAffine(a, mat, (W, H), borderMode=cv.BORDER_REFLECT_101)


# Pixel position at the crown and the radius measured on each source plate.
# Each camera tracks around the centre of the actual object, not a fixed mask.
RIMS = {
    "granite": (461, 2480),
    "oculus": (400, 1820),
    "stucco": (425, 2220),
    "shop": (437, 1720),
    "shell": (466, 1910),
    "wen": (421, 2070),
    "rice": (241, 1880),
    "rope": (449, 3030),
    "coconut": (436, 1830),
}


def macro(key, u, zoom=1.0, travel=0.06, sign=1):
    a = src(key)
    y, r = RIMS[key]
    k = W / a.shape[1] * (zoom + 0.095 * u)
    theta = (u - 0.5) * travel * sign
    mat = cv.getRotationMatrix2D((a.shape[1] * 0.5, y + r), theta * 180 / pi, k)
    mat[:, 2] += [W * 0.5 - a.shape[1] * 0.5, AXIS + r * k - y - r]
    img = cv.warpAffine(a, mat, (W, H), flags=cv.INTER_LINEAR, borderMode=cv.BORDER_CONSTANT)
    # When the camera opens to the top of the pot, taper the source illumination to black.
    if key == "rice":
        img[:490] = byte(img[:490] * smooth(332, 465, yy[:490])[:, :, None])
    return img


def lit_macro(a, u, key, light):
    # Sweep a softbox across the facets without distorting the object.
    xpos = (u - 0.51) * 1.12 * (1 if key not in ["wen", "rope", "shop"] else -1)
    lobe = np.exp(-(((X - xpos + 0.11 * (Y - 0.54)) / 0.183) ** 2))
    strength = 0.86 + light * lobe - 0.083 * radial
    if key == "shop":
        # Turn on the arcade in a row of warm incandescent lights.
        strength *= 0.47 + 0.6 * smooth(-0.05, 0.12, u * 0.97 - X * 0.54)
    illumination = cv.merge([full(strength)] * 3)
    a = cv.multiply(a, illumination, dtype=cv.CV_8U)
    halo = np.exp(-(X * X * 4 + (Y - 0.55) ** 2 * 7))
    hue = {
        "granite": [17, 29, 30],
        "oculus": [12, 22, 31],
        "stucco": [17, 24, 18],
        "shop": [54, 13, 7],
        "shell": [19, 29, 41],
        "coconut": [9, 29, 21],
        "rope": [10, 25, 38],
        "wen": [40, 12, 3],
        "rice": [13, 14, 15],
    }.get(key, [8, 10, 14])
    extra = full(halo[:, :, None] * np.float32(hue)) + np.float32([2, 3, 4])
    return cv.add(a, byte(extra))


def glass_light(a, u):
    # A moving reflection through the antique glass
    line = (X - 0.32 + u * 0.62) - 0.34 * (Y - 0.65)
    g = np.exp(-line * line * 194) * smooth(0.64, 0.87, Y)
    return cv.add(a, byte(full(g[:, :, None] * np.float32([41, 49, 56]))))


def vapour(a, t):
    v = texture(t, 2)
    swirl = X - 0.074 * np.sin(Y * 6 + t * 2.3)
    cloud = (
        np.exp(-0.62 * (1.91 - v) ** 2)
        * np.exp(-(swirl**2) * 17.0)
        * clamp((0.82 - Y) * 4.0)
        * clamp(Y * 2.1)
    )
    return cv.add(a, byte(full(cloud[:, :, None] * np.float32([36, 32, 29]))))


# The changing radius follows a circle down to the very last postage mark.
@lru_cache(1)
def xuan():
    rng = np.random.default_rng(1112)
    z = sand()[:, :, 0] * 0.8
    for scale, weight in [(9, 1.22), (24, 0.67), (67, 0.47), (180, 0.34), (410, 0.27)]:
        z += (
            cv.resize(
                rng.standard_normal((scale, scale * 2), dtype="f"),
                (W, H),
                interpolation=cv.INTER_CUBIC,
            )
            * weight
        )
    fibres = np.zeros((H, W), "f")
    for x, y, t, d, g in rng.random((16700, 5)):
        t = t * pi * 2
        rad = 2 + d**4 * 41
        line = [
            (
                int(x * W + u * rad * cos(t) + 1.45 * u * u * sin(t)),
                int(y * H + u * rad * sin(t) - 1.45 * u * u * cos(t)),
            )
            for u in [0, 0.31, 0.7, 1]
        ]
        cv.polylines(fibres, [np.array(line, np.int32)], False, (g - 0.52) * 14, 1)
    z += cv.GaussianBlur(fibres, (3, 3), 0.55)
    base = np.float32([249, 235, 208]) + z[:, :, None] * [1.54, 1.75, 2.15]
    return byte(base)


@lru_cache(1)
def die():
    # Designed at 3x. Broad dry seal, not a reconstruction of an official postmark.
    size = 2100
    h = 1050
    stamp = Image.new("L", (size, size))
    d = ImageDraw.Draw(stamp)
    for r, sw in [(986, 20), (949, 4), (907, 6), (878, 3)]:
        d.ellipse((h - r, h - r, h + r, h + r), outline=255, width=sw)
    for i in range(150):
        t = 2 * pi * i / 150
        r = 913 if i % 5 == 0 else 920
        d.line(
            (h + r * cos(t), h + r * sin(t), h + 938 * cos(t), h + 938 * sin(t)),
            255,
            width=6 if i % 5 == 0 else 3,
        )
    # Curved cancellation lines with one mountain range and a distant reflection.
    for yy0 in [-630]:
        for j in range(3):
            yp = h + yy0 + 45 * j
            pts = [
                (px + h, int(yp + 11 * sin(px * 0.027)))
                for px in range(-256 + 40 * j, 257 - 40 * j)
            ]
            d.line(pts, 255, width=7)
    brush = ImageFont.truetype(str(art / "font/MaShanZheng-Regular.ttf"), 738)
    for c, dx, dy in [("台", -356, 1), ("山", 355, 22)]:
        bbox = brush.getbbox(c)
        d.text(
            (h + dx - (bbox[0] + bbox[2]) / 2, h + dy - (bbox[1] + bbox[3]) / 2 - 35),
            c,
            fill=255,
            font=brush,
        )
    # Impression of a mountainous coastline.
    rng = np.random.default_rng(74)
    for line in range(2):
        anchors = (
            [
                (-536, 584),
                (-313, 519),
                (-230, 527),
                (-96, 451),
                (0, 502),
                (74, 481),
                (220, 548),
                (300, 513),
                (534, 584),
            ]
            if not line
            else [
                (-532, 585),
                (-250, 571),
                (-50, 530),
                (34, 550),
                (182, 485),
                (355, 560),
                (531, 585),
            ]
        )
        curve = np.interp(np.arange(-530, 531), *zip(*anchors))
        for size0, amp in [(14, 8), (83, 4), (168, 3)]:
            curve += np.interp(
                np.arange(len(curve)),
                np.linspace(0, len(curve), size0),
                rng.standard_normal(size0) * amp,
            )
        d.line([(h + k - 530, h + int(v)) for k, v in enumerate(curve)], fill=255, width=8)
    for i, width in enumerate([537, 397, 248, 127]):
        y = h + 604 + i * 27
        d.line((h - width, y, h + width, y), 255, width=8 - i)
    for dx in [-1, 1]:
        for a0 in range(4):
            t = a0 * pi * 0.5 + pi * 0.25
            x = h + dx * 476 + 29 * sin(t)
            y = h - 556 + 29 * cos(t)
            d.ellipse((x - 18, y - 18, x + 18, y + 18), fill=255)
    m = np.array(stamp, dtype="f") / 255
    grain = rng.standard_normal(m.shape, dtype="f")
    for s in (880, 310, 82, 17):
        grain += (
            cv.resize(rng.standard_normal((s, s), dtype="f"), m.shape, interpolation=cv.INTER_CUBIC)
            * 0.68
        )
    mat = cv.getRotationMatrix2D((h, h), 3.45, 1.0)
    m = cv.warpAffine(m * clamp(1.18 - 0.24 * grain - 0.94 * smooth(2.3, 4, grain)), mat, m.shape)
    return cv.GaussianBlur(m, (5, 5), 0.78)


@lru_cache(1)
def sumi():
    # Store capillary travel and the individual hairs of a dry brush in arc coordinates.
    rng = np.random.default_rng(512)
    crest = arc(173)
    a = yy - crest
    tooth = sand()[:, :, 0]
    n = cv.resize(rng.standard_normal((85, 400), dtype="f"), (W, H), interpolation=cv.INTER_CUBIC)
    t = xx / 1920 + 0.5
    width = 24 + 23 * np.sin(t * 6.3 + 0.71) + 26 * t + 9 * np.sin(11 * t)
    p = a + 1.8 * np.sin(t * 14.5) + n * 0.87 + tooth * 0.74
    dry = cv.remap(
        rng.standard_normal((400, 32), dtype="f"),
        t * 27 + yy * 0,
        p * 0.85 + 194,
        cv.INTER_CUBIC,
        borderMode=cv.BORDER_REFLECT_101,
    )
    pressure = 1 - smooth(-2, 5, abs(p - width * 0.35) - width * 0.55)
    hair = clamp(0.91 + 0.30 * dry + 0.11 * n + tooth * 0.045)
    drag = (
        clamp(0.83 + dry * 0.6 + tooth * 0.08)
        * smooth(-0.5, 0.75, p / width)
        * smooth(1.38, 1.0, p / width)
    )
    ink = clamp(pressure * hair + drag * 0.9)
    wash = clamp(0.26 + tooth * 0.05 + n * 0.063) * np.exp(-np.abs(p) / (width * 0.98))
    ink = clamp(ink + wash)
    lead = xx + 42 * dry + 45 * clamp(np.abs(a) / width) + 17 * n
    return ink, lead


def origin(f):
    u = f / 102
    crest = arc(173)
    ink, lead = sumi()
    spot = -1060 + 2210 * smooth(7, 74, f)
    sweep = 1 - smooth(spot - 24, spot + 86, lead)
    a = ink * sweep
    # The tip deposits a pool of ink. A gradual spread reveals mineral texture under the line.
    bloom = np.exp(-(((xx - spot) / 36) ** 2) - ((yy - crest - 9) / 24) ** 2)
    a = clamp(a + bloom * 0.85)
    patina = np.float32([27, 39, 36]) + sand() * 4
    page = mix(xuan(), patina, a)
    grain = macro("granite", 0, 1.045, 0.049, 1)
    stone = lit_macro(grain, 0, "granite", 0.37)
    if f > 53:
        wet = yy - crest + 6 * sand()[:, :, 0] + 36 * full(texture(u * 0.093, 8))
        developed = smooth(54 + clamp(wet / 400) * 14, 89 + clamp(wet / 400) * 10, f)
        cut = smooth(-15, 31, wet)
        sky = smooth(74, 102, f)
        page = mix(page, stone, clamp(cut * developed + (1 - cut) * sky))
    return byte(page)


def closing(f):
    i = f - CLOSE
    ink, _ = sumi()
    p = xuan()
    red = np.float32([157, 39, 23])
    if i < 52:
        sheet = byte(mix(p, red, ink * 0.93))
        if i < 13:
            last = photogravure("rail", 1.0)
            return byte(mix(last, sheet, smooth(0, 12, i)))
        return sheet
    # Pull back from the original tangent. The exposed paper is left untouched until contact.
    u = smooth(60, 85, i)
    r = 2737 * (324 / 2737) ** u
    top = 562 + (170 - 562) * u
    center = top + r
    norm = np.hypot(xx, yy - center)
    angle = np.arctan2(xx, center - yy)
    width = 5.7 + 17 * (1 - u)
    v = 1 - smooth(width * 0.76, width * 1.2, abs(norm - r) + sand()[:, :, 0] * 1.12)
    v *= 1 - smooth(0.36 + u * 3.1, 0.51 + u * 3.1, np.abs(angle))
    v *= clamp(0.91 + 0.11 * sand()[:, :, 0])
    if i < 61:
        v = mix(ink * 0.93, v, smooth(52, 60, i))
    if i >= 79:
        t = smooth(81, 85, i)
        k = (r / 986) * (
            1 + 0.021 * np.exp(-0.30 * max(0, i - 84)) * sin((i - 84) * 0.68) if i >= 84 else 1
        )
        mat = np.float32([[k, 0, 960 - k * 1050], [0, k, center - k * 1050]])
        mask = cv.warpAffine(die(), mat, (W, H), flags=cv.INTER_LINEAR)
        v = mix(v, mask, t)
    return byte(mix(p, red, v))


LENS = {
    "granite": (1.045, 0.049, 1),
    "shop": (1.08, 0.119, -1),
    "oculus": (1.082, 0.112, 1),
    "stucco": (1.071, 0.098, -1),
    "rope": (1.075, 0.083, 1),
    "coconut": (1.097, 0.135, -1),
    "rice": (1.06, 0.065, 1),
    "wen": (1.073, 0.097, -1),
    "shell": (1.049, 0.067, 1),
}


def closeup(key, u):
    if key == "mark":
        return postal_imprint(u)
    if key == "ball":
        return exposure(
            load(build / "studio" / f"{min(41, round(u * 42)):03}.png"),
            (0.97, 0.94, 0.86),
            (1, 1, 3),
        )
    img = lit_macro(macro(key, u, *LENS[key]), u, key, 0.39)
    if key == "oculus":
        return glass_light(img, u)
    if key == "rice":
        return vapour(img, u)
    return img


def preload():
    for _, item in TRACK:
        for k in (item.object, item.image):
            if k not in ("ball", "mark"):
                src(k)
    src("paper")
    xuan()
    sumi()
    die()
    sand()


def frame(f):
    if not 0 <= f < END:
        raise ValueError(f)
    if f < OPEN:
        a = origin(f)
    elif f >= CLOSE:
        a = closing(f)
    else:
        n, item = TRACK[(f - OPEN) // LENGTH]
        j = f - n
        if j < CUT:
            a = closeup(item.object, j / CUT)
        else:
            a = photogravure(item.image, (j - CUT) / (LENGTH - CUT))
            if j < CUT + 6:
                # Six-frame development through the grain of the printing paper.
                ink = smooth(0, 6, j - CUT + 1 + 0.34 * sand()[:, :, 0])
                a = byte(mix(closeup(item.object, 1.0), a, ink))
    a = cv.multiply(a, cv.merge([full(1.018 - 0.27 * radial)] * 3), dtype=cv.CV_8U)
    small = cv.resize(a, (480, 270), interpolation=cv.INTER_AREA)
    soft = cv.GaussianBlur(cv.subtract(small, (185, 195, 199, 0)), (25, 25), 6)
    a = cv.addWeighted(a, 0.978, full(soft), 0.20, 1.4)
    if f < OPEN:
        # Match the closing line on the paper. Resolve before the granite takes over.
        opacity = smooth(13, 30, f) * (1 - smooth(69, 86, f))
        write(a, INVITATION, 960, 438, 97, 0.15, (50, 47, 39), opacity)
    elif f < CLOSE:
        # Fixed font size, baseline and x keep characters still during print development.
        light = item.object == "mark" and j < CUT + 3
        name = (63, 32, 23) if light else (255, 247, 226)
        fade = smooth(-1, 5, j) * (1 - smooth(97, 102, j))
        write(a, item.title, 960, 475, 89, 0.104, name, fade, 0.0 if light else 0.6)
    elif f >= CLOSE:
        fade = smooth(CLOSE + 4, CLOSE + 16, f) * (1 - smooth(CLOSE + 51, CLOSE + 61, f))
        write(a, WORDS, 960, 438, 78, 0.055, (61, 45, 32), fade)
        write(
            a,
            "TAISHAN, GUANGDONG",
            960,
            896,
            35,
            0.214,
            (100, 55, 34),
            smooth(STAMP + 2, STAMP + 14, f),
        )
    noise = np.empty((H, W), np.int16)
    cv.setRNGSeed(f * 103 + 855)
    cv.randn(noise, 0, 1.74 if f < OPEN or f >= CLOSE else 2.46)
    a = cv.add(a, cv.merge([noise] * 3), dtype=cv.CV_8U)
    opacity = smooth(-1, 17, f) * (1 - smooth(END - 21, END - 1, f))
    if opacity < 1:
        a = cv.convertScaleAbs(a, alpha=opacity)
    return a
