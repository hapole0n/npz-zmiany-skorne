"""Builds every picture of the README from the tables, the example images and results.json.

    pip install -e ".[notebook]"
    python tools/make_assets.py              # everything
    python tools/make_assets.py banner       # one picture
    python tools/make_assets.py --films out  # the moving pictures also as mp4 (needs ffmpeg)

The drawing kit in tools/style draws windows of a 1995 desktop without antialiasing.
"""

from __future__ import annotations

import ast
import json
import subprocess
import sys
import warnings
from pathlib import Path
from subprocess import PIPE

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "style"))

import cv2  # noqa: E402
import film  # noqa: E402
import numpy as np  # noqa: E402
from okna import BLACK, BLUE, GOLD, GREEN, GRID, NAVY, RED, SCOPE, SHADOW, WHITE, Box, Screen, font  # noqa: E402
from ostre import Ostry, kadr  # noqa: E402
from PIL import Image  # noqa: E402
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis  # noqa: E402
from sklearn.neural_network import MLPClassifier  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402
from wykres import okno, plt  # noqa: E402

from skintex import tables  # noqa: E402
from skintex.classes import SYMBOLS  # noqa: E402
from skintex.features import cooccurrence, cooccurrence_matrix, extract  # noqa: E402
from skintex.models import N_CHOSEN, SEED, PlainNetwork  # noqa: E402
from skintex.segment import METHODS, Segmentation, cut_gray, iou, segment  # noqa: E402
from skintex.texture_map import contrast_map  # noqa: E402

OUT = ROOT / "docs" / "assets"
CLASS_RGB = ((31, 63, 191), (10, 143, 122), (200, 40, 30), (227, 154, 0), (122, 59, 150))
CLASS_HEX = tuple(f"#{r:02x}{g:02x}{b:02x}" for r, g, b in CLASS_RGB)
SHORT = ("nevus", "keratosis", "melanoma", "SCC", "BCC")
DARK_GREEN = (0, 96, 48)


def results() -> dict:
    """Numbers measured by ``skintex experiments``."""
    return json.loads((ROOT / "results.json").read_text(encoding="utf-8"))


# pictures ------------------------------------------------------------------------------------------------------------
RAMP = np.array([(6, 24, 32), (0, 98, 84), (46, 230, 110), (236, 255, 196)], float)


def heat(level: np.ndarray) -> np.ndarray:
    """Values from 0 to 1 as colours: dark for smooth skin, green and then pale yellow for strong texture."""
    at = np.clip(level, 0, 1) * (len(RAMP) - 1)
    return np.stack([np.interp(at, range(len(RAMP)), RAMP[:, c]) for c in range(3)], -1).astype(np.uint8)


def loudness(gray: np.ndarray, window: int) -> np.ndarray:
    """Local contrast on a logarithmic scale from 0 to 1."""
    level = np.log(contrast_map(gray, window) + 0.02)
    low, high = np.percentile(level, (3, 99))
    return np.clip((level - low) / (high - low), 0, 1).astype(np.float32)


class Lesion:
    """One example picture cut to a window of w x h units (2w x 2h pixels), with its texture map, outline and square."""

    def __init__(self, isic_id: str, w: int, h: int):
        row = tables.example_images(ROOT).set_index("isic_id").loc[isic_id]
        self.isic_id, self.y, self.licence = isic_id, int(row["y"]), row["licence"]
        self.source = SOURCES.get(row["source"], row["source"])
        self.crop_px = int(row["crop_px"])
        self.image = image = Image.open(ROOT / row["file"]).convert("RGB")
        self.found: Segmentation = segment(image)
        self.w, self.h = 2 * w, 2 * h
        self.k = max(self.w / image.width, self.h / image.height)
        c = self.found.crop
        # the window shows the part of the picture around the crop
        self.ox = self._start((c.x0 + c.x1) / 2, image.width, self.w)
        self.oy = self._start((c.y0 + c.y1) / 2, image.height, self.h)
        self.gray = np.asarray(image.convert("L"))
        self.photo = self.cut(np.asarray(image), Image.LANCZOS)
        self.map = heat(self.cut(loudness(self.gray, 7)))
        self.square = [round(v) for v in (*self.place(c.x0, c.y0), *self.place(c.x1, c.y1))]

    def _start(self, centre: float, size: int, shown: int) -> float:
        return min(max(centre * self.k - shown / 2, 0), size * self.k - shown)

    def place(self, x: float, y: float) -> tuple[float, float]:
        """A point of the picture in pixels of the window."""
        return x * self.k - self.ox, y * self.k - self.oy

    def cut(self, a: np.ndarray, how: int = Image.BICUBIC) -> np.ndarray:
        """The visible part of a map of the picture, enlarged."""
        ky, kx = a.shape[0] / self.image.height, a.shape[1] / self.image.width
        x0, y0 = self.ox / self.k, self.oy / self.k
        box = (x0 * kx, y0 * ky, (x0 + self.w / self.k) * kx, (y0 + self.h / self.k) * ky)
        box = (max(box[0], 0), max(box[1], 0), min(box[2], a.shape[1]), min(box[3], a.shape[0]))
        return np.asarray(Image.fromarray(a).resize((self.w, self.h), how, box=box))

    def curves(self, mask: np.ndarray) -> list[np.ndarray]:
        """Smooth outlines of a mask."""
        big = cv2.GaussianBlur(self.cut(mask.astype(np.float32)), (0, 0), 3)
        return list(cv2.findContours((big > 0.5).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0])


# full source names stand in docs/przyklady/ATRYBUCJE.md, the narrow status bars need shorter ones
SOURCES = {
    "Department of Dermatology, Hospital Clínic de Barcelona": "Hospital Clínic de Barcelona",
    "Department of Dermatology, Medical University of Vienna": "Medical University of Vienna",
}


def draw(a: np.ndarray, curves: list[np.ndarray], colour: tuple[int, int, int], width: int = 4) -> np.ndarray:
    """Outline with a dark edge, readable on light skin and on dark lesions."""
    a = a.copy()
    cv2.polylines(a, curves, True, (20, 12, 8), width + 3, cv2.LINE_AA)
    cv2.polylines(a, curves, True, colour, width, cv2.LINE_AA)
    return a


def corners(a: np.ndarray, square: list[int], share: float) -> np.ndarray:
    """Corners of the crop that grow to the full square."""
    a = a.copy()
    h, w = a.shape[:2]
    x0, y0, x1, y1 = max(square[0], 3), max(square[1], 3), min(square[2], w - 4), min(square[3], h - 4)
    nx, ny = (round(24 + share * ((n + 1) // 2 - 24)) for n in (x1 - x0, y1 - y0))
    for colour, width in (((20, 12, 8), 7), (WHITE, 4)):
        for px, py, dx, dy in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
            cv2.line(a, (px, py), (px + dx * nx, py), colour, width)
            cv2.line(a, (px, py), (px, py + dy * ny), colour, width)
    return a


def scan(p: Lesion, t: float) -> Image.Image:
    """Picture with a scan line at the share t of its width. Behind the line: texture map and outline."""
    a = p.photo.copy()
    x = round(p.w * t)
    if x > 0:
        a[:, :x] = draw(p.map, p.curves(p.found.mask), GOLD)[:, :x]
    if 0 < x < p.w:
        glow = np.linspace(0, 0.75, min(x, 36))[None, :, None]
        part = a[:, x - glow.shape[1] : x]
        a[:, x - glow.shape[1] : x] = (part * (1 - glow) + np.array(GREEN) * glow).astype(np.uint8)
        a[:, x : x + 4] = WHITE
    return Image.fromarray(a)


def result(p: Lesion, share: float) -> Image.Image:
    """Picture with the outline of the lesion and the square crop."""
    return Image.fromarray(corners(draw(p.photo, p.curves(p.found.mask), GOLD), p.square, share))


def smooth(t: float) -> float:
    """Slow start and slow end."""
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


# films ---------------------------------------------------------------------------------------------------------------
FILMS: list[Path] = []  # folder for full films in mp4, set by --films


def mp4(shots: list[Image.Image], ms: list[int], path: Path, fps: int = 25) -> None:
    """The same film as H.264, for the release."""
    w, h = (v // 2 * 2 for v in shots[0].size)
    size = ["-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-"]
    how = ["-an", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
    run = subprocess.Popen(["ffmpeg", "-v", "error", "-y", *size, *how, "-map_metadata", "-1", path], stdin=PIPE)
    end = sent = 0
    for im, d in zip(shots, ms, strict=True):
        end += d
        raw = im.crop((0, 0, w, h)).tobytes()
        while sent * 1000 / fps < end:
            run.stdin.write(raw)
            sent += 1
    run.stdin.close()
    if run.wait():
        raise RuntimeError(f"ffmpeg could not write {path}")


def save_webp(shots: list[Image.Image], name: str, ms: list[int], quality: int = 80) -> None:
    """Animated WebP: photos stay in full colour. ``shots`` may start in the middle, the film in mp4 does too."""
    path = OUT / f"{name}.webp"
    more = {"quality": quality, "method": 4, "kmax": 40, "sharp_yuv": True}
    shots[0].save(path, save_all=True, append_images=shots[1:], duration=ms, loop=0, **more)
    for folder in FILMS:
        mp4(shots, ms, folder / f"{name}.mp4")
    print(name, len(shots), "frames,", round(sum(ms) / 1000, 1), "s,", round(path.stat().st_size / 1e6, 2), "MB")


# windows -------------------------------------------------------------------------------------------------------------
def name_window(
    s: Screen, title: str, icon: str, heading: str, lines: list[str], facts, status, big: str = "h1", w: int = 292
) -> None:
    """The window with the name, the same layout in all my repositories."""
    c = s.window(10, 10, w, 236, title, icon, menu=["File", "View", "Help"], status=status)
    s.text(c.x + 10, c.y + 4, heading, big, NAVY)
    s.lines(c.x + 11, c.y + 4 + int(font(big).size) + 12, lines, "lead", step=19)
    y = c.b - 20 * len(facts) - 2
    for i, (ic, text) in enumerate(facts):
        s.icon(ic, c.x + 11, y + i * 20, 16)
        s.text(c.x + 34, y + 2 + i * 20, text, "ui")


def bars(s: Screen, b: Box, p: np.ndarray, step: int = 29, high: int = 20) -> None:
    """Five rows: name, bar, percent."""
    best = int(np.argmax(p))
    for i, name in enumerate(SHORT):
        y = b.y + i * step
        s.text(b.x, y + high // 2 - 7, name, "uib" if i == best else "ui")
        t = Box(b.x + 66, y, b.w - 66 - 34, high)
        s.sunken(t)
        inner = t.pad(3)
        n = round(inner.w * float(p[i]))
        if n > 0:
            s.d.rectangle([inner.x, inner.y, inner.x + n - 1, inner.b - 1], fill=CLASS_RGB[i])
        s.text(b.r - 1, y + high // 2 - 7, f"{100 * p[i]:.0f}%", "uib" if i == best else "ui", anchor="ra")


# banner --------------------------------------------------------------------------------------------------------------
# two of five are right, close to the 43% of the test set
BANNER = ("ISIC_0012058", "ISIC_5311130", "ISIC_0022214", "ISIC_3161093", "ISIC_9337475")


def running_contrast(p: Lesion, x: int) -> float | None:
    """S(1,0)Contrast of the part of the crop that the scan line has already passed."""
    c = p.found.crop
    right = min(c.x1, round((x + p.ox) / p.k))
    if right - c.x0 < 8:
        return None
    part = p.gray[c.y0 : c.y1, c.x0 : right]
    return cooccurrence(cooccurrence_matrix(part >> 2, 1, 0, 64))["Contrast"]


def banner(wait: int = 3, sweep: int = 14, hold: int = 12) -> None:
    """Name, a scanned picture, and the answer of a network that did not see the picture."""
    examples = results()["examples"]["pictures"]
    where, answer = (274, 14, 336, 236), (602, 22, 230, 218)
    box = Screen(840, 280).window(*where, "", None, status=["", ""])
    pic = Box(box.x + 1, box.y + 1, box.w - 2, box.h - 2)
    lesions = [Lesion(i, pic.w, pic.h) for i in BANNER]
    base = Ostry(840, 280)
    facts = [
        ("skin", "2417 dermoscopic images, ISIC"),
        ("chart", "43% right on the test set, chance 20%"),
        ("info", "course project, not a medical device"),
    ]
    lines = ["Five types of skin lesions", "told apart by texture alone."]
    status = ["Scientific Team Project", "2026"]
    name_window(base, "npz-zmiany-skorne", "skin", "Skin texture", lines, facts, status, "h1s", 270)
    shots = []
    answers = [np.array(examples[p.isic_id]["probabilities"]) for p in lesions]
    for k, p in enumerate(lesions):
        before, after = answers[k - 1], answers[k]
        for i in range(wait + sweep + hold):
            s = base.copy()
            t = min(max((i - wait + 1) / sweep, 0.0), 1.0)
            done = i >= wait + sweep
            value = running_contrast(p, round(p.w * t))
            cells = [f"{p.licence}, {p.source}", "contrast ..." if value is None else f"contrast {value:.2f}"]
            s.window(*where, p.isic_id.lower() + ".jpg", "photos", active=not done, status=cells)
            s.foto(pic, result(p, smooth((i - wait - sweep) / 4)) if done else scan(p, t))
            c = s.window(*answer, "answer", "chart", active=done, status=["picture not used for training"])
            bars(s, Box(c.x + 6, c.y + 6, c.w - 12, 145), before + (after - before) * smooth(t), 28)
            if done:
                ok = int(after.argmax()) == p.y
                s.text(c.x + 6, c.y + 150, f"truth: {SHORT[p.y]}", "ui")
                s.text(c.r - 7, c.y + 150, "right" if ok else "wrong", "uib", DARK_GREEN if ok else RED, anchor="ra")
            else:
                s.text(c.x + 6, c.y + 150, "truth: ...", "ui", SHADOW)
            tasks = [("skin", "npz-zmiany-skorne"), ("photos", "lesion.jpg"), ("chart", "answer")]
            s.taskbar(tasks, "05.12.2026", active=2 if done else 1)
            shots.append(Image.fromarray(s.gotowa()))
    first = wait + sweep + 5  # the still picture shown by feeds: a finished scan
    save_webp(shots[first:] + shots[:first], "banner", [100] * len(shots))


# all example pictures ------------------------------------------------------------------------------------------------
def examples(sweep: int = 7) -> None:
    """All 25 example pictures one after another, with the score of networks that did not see them."""
    data = results()["examples"]
    base = Ostry(840, 424)
    a = base.window(8, 8, 448, 380, "", None, status=["", ""])
    pic = Box(a.x + 1, a.y + 1, a.w - 2, a.h - 2)
    every = tables.example_images(ROOT)
    rows = [list(every["isic_id"][every["y"] == c]) for c in range(5)]
    order = [rows[c][j] for j in range(5) for c in range(5)]
    tw, th = 58, 45
    thumbs = {}
    for name, file in zip(every["isic_id"], every["file"], strict=True):
        with Image.open(ROOT / file) as im:
            thumbs[name] = kadr(im, tw, th)
    shots, ms, answered, right = [], [], {}, 0
    before = np.full(5, 0.2)
    for name in order:
        p = Lesion(name, pic.w, pic.h)
        after = np.array(data["pictures"][name]["probabilities"])
        for i in range(sweep + 2):
            t, done = min(i / sweep, 1.0), i > sweep
            if done:
                answered[name] = int(after.argmax()) == p.y
                right += answered[name]
            s = base.copy()
            texts = [f"{p.licence}, {p.source}", "outline and square crop" if done else "local contrast"]
            s.window(8, 8, 448, 380, name.lower() + ".jpg", "photos", active=not done, status=texts)
            s.foto(pic, result(p, 1.0) if done else scan(p, t))
            c = s.window(464, 8, 368, 268, "25 pictures of this repository", "folder", active=False)
            for r, ids in enumerate(rows):
                s.text(c.x + 4, c.y + 18 + r * 49, SHORT[r], "ui")
                for j, other in enumerate(ids):
                    q = Box(c.x + 62 + j * 60, c.y + 2 + r * 49, tw, th)
                    s.foto(q, thumbs[other])
                    frame = GOLD if other == name and not done else None
                    if other in answered:
                        frame = GREEN if answered[other] else RED
                    if frame:
                        for e in range(3):
                            s.d.rectangle([q.x + e, q.y + e, q.r - 1 - e, q.b - 1 - e], outline=frame)
            c = s.window(464, 282, 368, 106, "answer", "chart", active=done)
            bars(s, Box(c.x + 6, c.y + 2, 232, 80), before + (after - before) * smooth(t), 16, 14)
            s.text(c.x + 300, c.y + 4, "right", "ui", anchor="ma")
            s.text(c.x + 300, c.y + 18, str(right), "h1", DARK_GREEN, anchor="ma")
            s.text(c.x + 300, c.y + 60, f"of {len(answered)}", "leadb", anchor="ma")
            s.taskbar(
                [("photos", "lesion.jpg"), ("folder", "25 pictures"), ("chart", "answer")],
                "skintex 1.0",
                active=2 * done,
            )
            shots.append(Image.fromarray(s.gotowa()))
            ms.append(1000 if done else 80)
        before = after
    assert right == data["hits"]
    ms[-1] = 3000
    save_webp(shots, "examples", ms, 48)


# segmentation --------------------------------------------------------------------------------------------------------
MASK_RGB = {1: (255, 96, 160), 2: (64, 224, 255), 3: (150, 255, 90), 4: (255, 190, 40)}


def _number(v: float) -> str:
    return f"{v:.0f}" if abs(v) >= 1000 else f"{v:.4g}"


class Steps:
    """Everything that the segmentation of one picture produces, ready to be drawn."""

    def __init__(self, isic_id: str, pic: Box, network: PlainNetwork):
        p = self.lesion = Lesion(isic_id, pic.w, pic.h)
        f = self.found = p.found
        self.name = isic_id.lower() + ".jpg"
        self.credit = f"{p.licence}, {p.source}"
        self.clean = p.cut(f.clean, Image.LANCZOS)
        self.hair = p.cut(f.hair.astype(np.float32)) > 0.4
        self.curves = {i: p.curves(m) for i, m in f.masks.items()}
        others = max(1, len(f.crops) - 1)
        self.votes = {i: sum(iou(f.masks[i], f.masks[j]) for j in f.crops if j != i) / others for i in f.crops}
        gray = cut_gray(p.image, f.crop, p.crop_px)
        self.values = extract(gray, distances=(1,))
        self.z = network.standardise(self.values)[0]
        self.crop = np.asarray(Image.fromarray(gray).resize((194, 194), Image.LANCZOS).convert("RGB"))
        self.map = heat(np.asarray(Image.fromarray(loudness(gray, 9)).resize((194, 194), Image.BOX)))


STEPS = ("photo", "hair", "clean", "masks", "vote", "crop")


def _picture(p: Steps, step: str, i: int, shown: int) -> Image.Image:
    """The large picture at one moment of a step."""
    at = STEPS.index(step)
    a = p.lesion.photo if at < 2 else p.clean
    if step == "hair":
        a = a.copy()
        x = round(p.lesion.w * (i + 1) / 7)
        a[:, :x][p.hair[:, :x]] = MASK_RGB[2]
    for k in range(1, shown + 1):
        if at < 4 or k == p.found.chosen:
            a = draw(a, p.curves[k], MASK_RGB[k])
    if at >= 4:
        a = corners(a, p.lesion.square, 1.0 if at == 5 else smooth(i / 4))
    return Image.fromarray(a)


def _segmentation_frame(
    base: Ostry, pic: Box, p: Steps, old: Steps, names: tuple[str, ...], step: str, i: int
) -> Image.Image:
    s = base.copy()
    at, f = STEPS.index(step), p.found
    texts = (
        "working copy, 512 px",
        f"hair {100 * f.hair.mean():.1f}%",
        "hair filled in",
        "four masks",
        f"{METHODS[f.chosen]} wins",
        f"square of {f.crop.side} px",
    )
    s.window(8, 8, 326, 260, p.name, "photos", active=at < 5, status=[p.credit, texts[at]])
    shown = min(4, i // 3 + 1) if step == "masks" else 4 if at > 3 else 0
    s.foto(pic, _picture(p, step, i, shown))
    # list of masks
    c = s.window(342, 8, 232, 126, "masks", "chart", active=False)
    s.sunken(Box(c.x, c.y, c.w, c.h), WHITE)
    for k in range(1, shown + 1):
        y, win = c.y + 6 + (k - 1) * 23, at >= 4 and k == f.chosen
        if win:
            s.rect(Box(c.x + 3, y - 2, c.w - 6, 21), NAVY)
        ink, face = WHITE if win else BLACK, "uib" if win else "ui"
        s.d.rectangle([c.x + 8, y + 2, c.x + 19, y + 13], fill=MASK_RGB[k], outline=BLACK)
        s.text(c.x + 26, y + 1, METHODS[k], face, ink)
        if shown == 4:
            s.text(c.r - 8, y + 1, f"agrees {p.votes[k]:.2f}" if k in p.votes else "refused", face, ink, anchor="ra")
    # crop and its texture map
    c = s.window(342, 140, 232, 128, "crop.bmp", "texture", active=at == 5)
    s.sunken(Box(c.x, c.y, c.w, c.h), SCOPE)
    n = 97
    now = p if at == 5 else old
    s.foto(Box(c.x + 8, c.y + 3, n, n), Image.fromarray(now.crop))
    w = min(n, round(n * (i + 1) / 10)) if at == 5 else n
    s.foto(Box(c.x + 16 + n, c.y + 3, w, n), Image.fromarray(now.map[:, : 2 * w]))
    # features
    c = s.window(582, 8, 250, 260, "features.csv", "notepad", active=at == 5)
    s.sunken(Box(c.x, c.y, c.w, c.h), WHITE)
    for x, head, anchor in ((c.x + 6, "feature", "la"), (c.x + 164, "value", "ra"), (c.r - 8, "z-score", "ra")):
        s.text(x, c.y + 4, head, "small", SHADOW, anchor=anchor)
    fresh = round(17 * min(1.0, (i + 1) / 10)) if at == 5 else 0
    for k, name in enumerate(names):
        now = p if k < fresh else old
        ink = BLACK if k < fresh else SHADOW
        y = c.y + 18 + k * 12
        s.text(c.x + 6, y, name, "small", ink)
        s.text(c.x + 164, y, _number(now.values[name]), "small", ink, anchor="ra")
        mid = c.r - 36
        s.d.line([(mid, y), (mid, y + 11)], fill=SHADOW)
        e = round(26 * float(np.clip(now.z[k] / 3, -1, 1)))
        if e:
            colour = (BLUE if e > 0 else RED) if k < fresh else (192, 192, 192)
            s.d.rectangle([min(mid, mid + e), y + 2, max(mid, mid + e), y + 9], fill=colour)
    tasks = [("photos", "lesion.jpg"), ("chart", "masks"), ("texture", "crop.bmp"), ("notepad", "features.csv")]
    s.taskbar(tasks, "skintex 1.0", active=(0, 0, 0, 1, 1, 3)[at])
    return Image.fromarray(s.gotowa())


def segmentation(pictures: tuple[str, ...] = ("ISIC_0015375", "ISIC_9652293")) -> None:
    """Hair, four masks, the vote, the square crop and the first features, step by step."""
    network = PlainNetwork.load()
    base = Ostry(840, 300)
    a = base.window(8, 8, 326, 260, "", None, status=["", ""])
    pic = Box(a.x + 1, a.y + 1, a.w - 2, a.h - 2)
    parts = [Steps(i, pic, network) for i in pictures]
    shots = []
    for k, p in enumerate(parts):
        for step, n in (("photo", 5), ("hair", 7), ("clean", 4), ("masks", 13), ("vote", 8), ("crop", 24)):
            names = network.features
            shots += [_segmentation_frame(base, pic, p, parts[k - 1], names, step, i) for i in range(n)]
    shots = shots[50:] + shots[:50]
    save_webp(shots, "segmentation", [120] * len(shots))


# decision border -----------------------------------------------------------------------------------------------------
def border(steps: int = 4) -> None:
    """Networks with 2 to 22 features: their answers on one plane, the accuracy and the confusion matrix."""
    warnings.filterwarnings("ignore")
    ds = tables.load(root=ROOT)
    train, test = tables.published_split(len(ds))
    names = tables.published_ranking("SBS", ROOT)
    z = StandardScaler().fit(ds.x[names].iloc[train]).transform(ds.x[names])
    y = ds.y
    lda = LinearDiscriminantAnalysis(n_components=2).fit(z[train], y[train])
    plane = lda.transform(z)
    design = np.column_stack([np.ones(len(train)), plane[train]])
    typical = np.linalg.lstsq(design, z[train], rcond=None)[0]  # mean picture at every place of the plane
    settings = tables.pd.read_csv(ROOT / tables.SERIES / "05 Sbs/MLP/UCZENIE_SBS_MLP.csv", sep=";").set_index("N")
    low, high = np.percentile(plane[test], 1.5, axis=0), np.percentile(plane[test], 98.5, axis=0)
    base = Screen(840, 372)
    a = base.window(8, 8, 420, 330, "border", "tiles", status=["", ""])
    area = Box(a.x + 1, a.y + 1, a.w - 2, a.h - 2)
    gx, gy = np.meshgrid(np.linspace(low[0], high[0], area.w), np.linspace(high[1], low[1], area.h))
    grid = np.column_stack([np.ones(gx.size), gx.ravel(), gy.ravel()]) @ typical
    maps, matrices, scores = {}, {}, {}
    published = PlainNetwork.load()
    for n in range(2, 23):
        chosen = {k.removeprefix("clf__"): v for k, v in ast.literal_eval(settings.loc[n, "Par"]).items()}
        if n == N_CHOSEN:  # the published network itself
            maps[n] = published.predict_proba(grid[:, :n] * published.std + published.mean).reshape(area.h, area.w, 5)
            answer = published.predict(ds.x[names[:n]].to_numpy()[test])
        else:
            net = MLPClassifier(random_state=SEED, **chosen).fit(z[train][:, :n], y[train])
            maps[n] = net.predict_proba(grid[:, :n]).reshape(area.h, area.w, 5)
            answer = net.predict(z[test][:, :n])
        matrices[n] = np.array([[((y[test] == r) & (answer == c)).sum() for c in range(5)] for r in range(5)])
        scores[n] = float((answer == y[test]).mean())
    dots = [
        (
            round((u - low[0]) / (high[0] - low[0]) * (area.w - 1)),
            round((high[1] - v) / (high[1] - low[1]) * (area.h - 1)),
            c,
        )
        for (u, v), c in zip(plane[test], y[test], strict=True)
    ]
    dots = [d for d in dots if 1 <= d[0] < area.w - 2 and 1 <= d[1] < area.h - 2]
    light = np.array([[round(255 - (255 - v) * 0.38) for v in c] for c in CLASS_RGB], np.uint8)
    series = tables.published_series(ROOT)
    curves = {k: g.sort_values("N")["ACC"].to_numpy() for k, g in series.groupby(["method", "classifier"])}

    def frame(n: int, share: float) -> Screen:
        nxt = min(n + 1, 22)
        p = (1 - share) * maps[n] + share * maps[nxt]
        at = p.argmax(axis=2)
        s = base.copy()
        s.window(
            8,
            8,
            420,
            330,
            f"border, {n} features",
            "tiles",
            status=["726 test images, colour: truth", "background: answer"],
        )
        s.im.paste(Image.fromarray(light[at]), (area.x, area.y))
        edge = np.zeros(at.shape, bool)
        edge[:, 1:] |= at[:, 1:] != at[:, :-1]
        edge[1:] |= at[1:] != at[:-1]
        ys, xs = np.nonzero(edge)
        s.d.point([(area.x + int(i), area.y + int(j)) for i, j in zip(xs, ys, strict=True)], fill=BLACK)
        for u, v, c in dots:
            s.d.rectangle([area.x + u - 1, area.y + v - 1, area.x + u + 1, area.y + v + 1], fill=CLASS_RGB[c])
        for c, name in enumerate(SHORT):
            m = (at == c).astype(np.uint8)
            if m.mean() > 0.03:
                d = cv2.distanceTransform(cv2.copyMakeBorder(m, 1, 1, 1, 1, cv2.BORDER_CONSTANT), cv2.DIST_L2, 5)[
                    1:-1, 1:-1
                ]
                v, u = np.unravel_index(int(d.argmax()), d.shape)
                w = s.width(name, "uib") + 8
                u, v = min(max(int(u), w // 2 + 2), area.w - w // 2 - 3), min(max(int(v), 10), area.h - 11)
                s.d.rectangle(
                    [area.x + u - w // 2, area.y + v - 8, area.x + u + w // 2, area.y + v + 8],
                    fill=WHITE,
                    outline=BLACK,
                )
                s.text(area.x + u - w // 2 + 4, area.y + v - 7, name, "uib")
        # accuracy
        c = s.window(
            436,
            8,
            396,
            158,
            "accuracy",
            "chart",
            active=False,
            status=[f"cross-validation {settings.loc[n, 'ACC']:.2f}", f"test set {100 * scores[n]:.1f}%"],
        )
        g = Box(c.x + 30, c.y + 6, c.w - 38, c.h - 24)
        s.sunken(Box(g.x - 2, g.y - 2, g.w + 4, g.h + 4), SCOPE)
        ylo, yhi = 0.24, 0.47

        def px(k: float, g=g) -> int:
            return g.x + 6 + round((k - 2) / 20 * (g.w - 13))

        def py(v: float, g=g) -> int:
            return g.b - 1 - round((v - ylo) / (yhi - ylo) * (g.h - 1))

        for v in (0.25, 0.30, 0.35, 0.40, 0.45):
            for q in range(g.x, g.r, 4):
                s.d.point((q, py(v)), fill=GRID)
            s.text(g.x - 5, py(v) - 6, f"{100 * v:.0f}%", "small", anchor="ra")
        for k in (2, 6, 10, 14, 18, 22):
            s.text(px(k), g.b + 3, str(k), "small", anchor="ma")
        for v in curves.values():
            s.d.line([(px(k + 2), py(a)) for k, a in enumerate(v)], fill=(28, 84, 92))
        mine = curves[("SBS", "MLP")]
        s.d.line([(px(k + 2), py(a)) for k, a in enumerate(mine)], fill=(120, 150, 90))
        s.d.line([(px(k + 2), py(a)) for k, a in enumerate(mine[: n - 1])], fill=GOLD, width=2) if n > 2 else None
        tested = [(px(k), py(scores[k])) for k in range(2, n + 1)]
        if len(tested) > 1:
            s.d.line(tested, fill=GREEN, width=2)
        for v, colour in ((mine[n - 2], GOLD), (scores[n], GREEN)):
            s.d.rectangle([px(n) - 2, py(v) - 2, px(n) + 2, py(v) + 2], fill=colour, outline=WHITE)
        s.text(g.x + 8, g.b - 28, "cross-validation, published", "small", GOLD)
        s.text(g.x + 8, g.b - 15, "test set, for this picture only", "small", GREEN)
        s.text(g.r - 6, g.b - 15, "36 published series", "small", (80, 150, 150), anchor="ra")
        # confusion matrix
        c = s.window(436, 172, 226, 166, "confusion, rows: truth", "chart", active=False)
        m = matrices[n]
        for j, t in enumerate(SYMBOLS):
            s.text(c.x + 50 + j * 35, c.y + 3, t, "small", anchor="ma")
        for i in range(5):
            s.text(c.x + 28, c.y + 22 + i * 23, SYMBOLS[i], "small", anchor="ra")
            for j in range(5):
                share_ = m[i, j] / m[i].sum()
                shade = tuple(round(255 - (255 - v) * min(1.0, share_ * 1.5)) for v in (NAVY if i == j else RED))
                shade = tuple(int(round(v / 12) * 12) for v in shade)
                q = Box(c.x + 33 + j * 35, c.y + 17 + i * 23, 34, 22)
                s.rect(q, shade)
                s.text(
                    q.x + 17,
                    q.y + 5,
                    str(m[i, j]),
                    "uib" if i == j else "ui",
                    WHITE if sum(shade) < 330 else BLACK,
                    anchor="ma",
                )
        # features
        c = s.window(670, 172, 162, 166, "ranking", "notepad", active=False)
        s.sunken(Box(c.x, c.y, c.w, c.h), WHITE)
        first = min(max(0, n - 8), 22 - 10)
        for r, k in enumerate(range(first, min(first + 10, 22))):
            yy = c.y + 4 + r * 13
            if k == n - 1:
                s.rect(Box(c.x + 3, yy - 1, c.w - 6, 13), NAVY)
            ink = WHITE if k == n - 1 else BLACK if k < n else SHADOW
            s.text(c.x + 20, yy, str(k + 1), "small", ink, anchor="ra")
            s.text(c.x + 27, yy, names[k], "small", ink)
        tasks = [("tiles", "border"), ("chart", "accuracy"), ("chart", "confusion"), ("notepad", "ranking")]
        s.taskbar(tasks, f"{n} of 22", active=0)
        return s

    shots, ms = [], []
    for n in range(2, 23):
        shots.append(frame(n, 0.0))
        ms.append(1500 if n in (17, 22) else 380)
        if n < 22:
            for i in range(1, steps):
                shots.append(frame(n, i / steps))
                ms.append(70)
    print("border", film.save_gif(shots, OUT / "border.gif", ms, lossy=20), len(shots), "frames")
    for folder in FILMS:
        mp4([s.big() for s in shots], ms, folder / "border.mp4")


# charts --------------------------------------------------------------------------------------------------------------
INK, MUTED = "#101010", "#5a5a5a"
GROUPS = {
    "histogram": "#1f3fbf",
    "co-occurrence": "#0a8f7a",
    "run length": "#c8281e",
    "gradient": "#e39a00",
    "autoregressive": "#7a3b96",
    "wavelet": "#6a6a6a",
}


def _heat(ax, m: np.ndarray, title: str) -> None:
    """Confusion matrix with counts, shade by the share of the row, recall at the right."""
    m = np.asarray(m)
    share = m / m.sum(axis=1, keepdims=True)
    for i in range(5):
        for j in range(5):
            base = np.array([0, 0, 128] if i == j else [200, 40, 30])
            shade = (255 - (255 - base) * min(1.0, share[i, j] * 1.35)) / 255
            ax.add_patch(plt.Rectangle((j + 0.02, i + 0.02), 0.96, 0.96, facecolor=shade))
            ink = "white" if share[i, j] > 0.42 else INK
            ax.text(
                j + 0.5, i + 0.5, m[i, j], ha="center", va="center", color=ink, weight="bold" if i == j else "normal"
            )
        ax.text(5.12, i + 0.5, f"{100 * share[i, i]:.0f}%", va="center", weight="bold", color=INK)
    ax.text(5.12, -0.18, "recall", color=MUTED, fontsize=9)
    ax.set(xlim=(0, 5.75), ylim=(5, -0.35), title=title, xlabel="answer")
    ax.set_xticks(np.arange(5) + 0.5, SHORT, fontsize=8.5)
    ax.set_yticks(np.arange(5) + 0.5, SHORT)
    ax.grid(False)
    ax.tick_params(length=0)
    for side in ax.spines.values():
        side.set_visible(False)


def confusion() -> None:
    """Test set and new images next to each other."""
    r = results()
    test, new = r["reproduction"]["published_test"], r["new_images"]
    fig, axes = plt.subplots(1, 2, figsize=(8.2, 3.7))
    _heat(axes[0], test["confusion"], f"Test set: {test['hits']} of {test['n']} right")
    _heat(axes[1], new["confusion"], f"New images: {new['hits']} of {new['n']} right")
    axes[0].set_ylabel("truth")
    axes[1].set_yticklabels([])
    okno(
        fig,
        OUT / "confusion.png",
        "confusion matrix",
        "chart",
        ["17 features, 10 hidden neurons", "rows: truth, columns: answer"],
    )


def ladder() -> None:
    """One recipe under stricter and stricter rules."""
    r = results()
    leak, test, new, spread = r["leakage"], r["reproduction"]["published_test"], r["new_images"], r["spread"]

    def fold(d: dict) -> tuple[float, float, float]:
        half = 1.96 * d["std"] / d["n"] ** 0.5
        return d["mean"], d["mean"] - half, d["mean"] + half

    unseen = leak["unseen_source"]
    rows = [
        ("Cross-validation as published: features ranked before the folds", fold(leak["published_way"])),
        ("The same folds, every step inside the fold", fold(leak["steps_inside_folds"])),
        ("All 2417 images, known patients and lesions on one side", fold(leak["all_images_patient_folds"])),
        ("The same, classifier and number of features chosen inside", fold(leak["nested_choice"])),
        ("Published test set, 726 images", (test["accuracy"], *test["ci95"])),
        (
            f"{spread['splits']['n']} other random splits, mean and range",
            (spread["splits"]["mean"], spread["splits"]["min"], spread["splits"]["max"]),
        ),
        ("487 new images, no known patient or lesion in common", (new["accuracy"], *new["ci95"])),
        ("Source not seen in training", (unseen["accuracy"], *unseen["ci95"])),
    ]
    fig, ax = plt.subplots(figsize=(8.2, 4.1))
    blind = r["shortcut"]["published_vs_no_pixels_on_test"]["no_pixels"]
    for x, text in ((0.2, "chance"), (test["largest_class"], "largest\nclass"), (blind, "source and size,\nno pixels")):
        ax.axvline(100 * x, color=MUTED, lw=1, ls=(0, (4, 3)))
        ax.text(100 * x + 0.3, -0.62, text, color=MUTED, fontsize=8.5, va="bottom", linespacing=0.95)
    for i, (name, (mid, low, high)) in enumerate(rows):
        main = i == 4
        colour = "#c8281e" if main else "#1f3fbf"
        ax.plot([100 * low, 100 * high], [i, i], color=colour, lw=2.4, solid_capstyle="butt")
        ax.plot(100 * mid, i, "o", ms=8, color=colour, mec="white", mew=1.2)
        ax.text(50.4, i, f"{100 * mid:.1f}%", va="center", ha="right", weight="bold", color=INK)
        ax.text(17.6, i, name, va="center", ha="right", color=INK, weight="bold" if main else "normal", fontsize=9.5)
    ax.set(
        xlim=(18, 50.5),
        ylim=(len(rows) - 0.5, -0.65),
        xlabel="accuracy, percent. Lines: 95% interval, for random splits the range",
        xticks=range(20, 50, 5),
    )
    ax.set_yticks([])
    ax.grid(axis="y", visible=False)
    ax.spines["left"].set_visible(False)
    okno(
        fig,
        OUT / "honest_tests.png",
        "the same recipe, stricter tests",
        "chart",
        ["five classes", "dashed: answers without texture"],
    )


def shortcut() -> None:
    """The source of the picture gives away a part of the answer."""
    r = results()["shortcut"]
    fig, (a, b, c) = plt.subplots(1, 3, figsize=(8.2, 3.5), width_ratios=(0.95, 1.35, 1.15))
    share = r["share_of_milk_in_training"]
    for i, s in enumerate(SYMBOLS):
        a.bar(i, 100 * share[s], color=CLASS_HEX[i], width=0.72)
        a.text(i, 100 * share[s] + 1.5, f"{100 * share[s]:.0f}%", ha="center", fontsize=9, color=INK)
    a.set_xticks(range(5), SYMBOLS)
    a.set(title="Largest source in\nthe training images", ylim=(0, 72), ylabel="percent")
    a.grid(axis="x", visible=False)
    known = r["what_is_known"]
    labels = {
        "source": "source",
        "sizes": "sizes in pixels",
        "source and sizes": "source and sizes",
        "texture": "texture",
        "texture, source and sizes": "all of them",
    }
    for i, (key, label) in enumerate(labels.items()):
        v = 100 * known[key]["cv"]["mean"]
        b.barh(
            i, v, color="#1f3fbf" if key == "texture" else "#9a9a9a" if "texture" not in key else "#7f96dd", height=0.66
        )
        b.text(v + 0.8, i, f"{v:.1f}%", va="center", fontsize=9, color=INK)
        b.text(0.8, i, label, va="center", color="white" if key == "texture" else INK, fontsize=9)
    b.axvline(20, color=MUTED, lw=1, ls=(0, (4, 3)), zorder=0)
    b.set(
        title="Accuracy of a forest that knows\nonly this (folds by known patient)",
        xlim=(0, 57),
        ylim=(4.6, -0.6),
        xlabel="percent, dashed: chance",
    )
    b.set_yticks([])
    b.grid(axis="y", visible=False)
    runs = r["reweighting"]
    for i, s in enumerate(SYMBOLS):
        old, new = (100 * runs[k][f"new_{s}"]["mean"] for k in ("as published", "class independent of source"))
        c.annotate("", xy=(1, new), xytext=(0, old), arrowprops={"arrowstyle": "-|>", "color": CLASS_HEX[i], "lw": 2})
        c.plot(0, old, "o", ms=7, color=CLASS_HEX[i])
        nudge = {"SCC": -1.6, "BCC": 1.6}.get(s, 0)
        c.text(-0.07, old, f"{s} {old:.0f}", ha="right", va="center", fontsize=9, color=INK)
        c.text(1.07, new + nudge, f"{int(new + 0.5)}", ha="left", va="center", fontsize=9, color=INK)
    c.set_xticks([0, 1], ["as published", "class made\nindependent\nof source"])
    c.set(title="Recall on 487 new images,\nmean of 20 networks", xlim=(-0.45, 1.3), ylim=(0, 72), ylabel="percent")
    c.grid(axis="x", visible=False)
    okno(
        fig,
        OUT / "shortcut.png",
        "the source is a shortcut",
        "chart",
        ["MILK study team: 929 of 2417 images", "N nevus, SK keratosis, MM melanoma"],
    )


def learning() -> None:
    """Accuracy against the number of training images, seeds and splits."""
    r = results()
    curve, spread = r["learning_curve"], r["spread"]
    fig, (a, b) = plt.subplots(1, 2, figsize=(8.2, 3.5), width_ratios=(1.25, 1))
    for name, colour in (("network, 17 features", "#1f3fbf"), ("forest, 22 features", "#0a8f7a")):
        n, test, std = (
            np.array(curve["images"]),
            100 * np.array(curve[name]["test"]),
            100 * np.array(curve[name]["test_std"]),
        )
        a.fill_between(n, test - std, test + std, color=colour, alpha=0.15, lw=0)
        a.plot(n, test, color=colour, marker="o", ms=4)
        a.text(n[-1] + 25, test[-1], name.split(",")[0], color=INK, fontsize=9, va="center")
    train = 100 * np.array(curve["network, 17 features"]["train"])
    a.plot(curve["images"], train, color="#1f3fbf", lw=1.2, ls=(0, (4, 3)))
    a.text(curve["images"][2], train[2] + 1.5, "network on its own training images", fontsize=9, color=MUTED)
    a.axhline(20, color=MUTED, lw=1, ls=(0, (1, 2)))
    a.text(1691, 20.8, "chance", color=MUTED, fontsize=9, ha="right")
    a.set(
        title="More images: small gains at the end",
        xlabel="training images",
        ylabel="accuracy, percent",
        xlim=(0, 2010),
        ylim=(18, 82),
    )
    blind, texture = (100 * np.array(spread[k]) for k in ("splits_no_pixels_values", "splits_values"))
    first = r["shortcut"]["published_vs_no_pixels_on_test"]
    b.plot([33, 47], [33, 47], color=MUTED, lw=1, ls=(0, (4, 3)))
    b.plot(blind, texture, "o", ms=5.5, color="#1f3fbf", mec="white", mew=0.8)
    px, py = 100 * first["no_pixels"], 100 * first["published"]
    b.plot(px, py, "o", ms=9, color="#c8281e", mec="white", mew=1.2)
    b.plot([px, px], [py + 0.45, 45.6], color=INK, lw=1)
    b.text(33.4, 45.8, "published split", color=INK, fontsize=9, va="bottom")
    b.text(45.2, 44.2, "equal", color=MUTED, fontsize=9, ha="left", va="top")
    wins = round(spread["splits_where_texture_wins"] * spread["splits"]["n"])
    b.set(
        title=f"{len(texture)} random splits: {wins} above the line",
        xlabel="source and size only, percent",
        ylabel="texture network, percent",
        xlim=(33, 47),
        ylim=(33, 47),
        xticks=range(34, 48, 4),
        yticks=range(34, 48, 4),
    )
    okno(
        fig,
        OUT / "learning.png",
        "learning curve and spread",
        "chart",
        ["left: the published test set, 10 draws a point", "right: one dot is one split"],
    )


def ranking() -> None:
    """Loss of accuracy after shuffling a feature, and its place in six rankings."""
    r = results()["features"]
    items = sorted(r["drop"].items(), key=lambda kv: -kv[1]["loss"])
    names = [n for n, _ in items]
    methods = ("FISHER", "ANOVA", "RELIEF", "SFS", "SBS", "RFE")
    fig, (a, b) = plt.subplots(1, 2, figsize=(8.2, 5.0), width_ratios=(1.35, 1), sharey=True)
    for i, (_, d) in enumerate(items):
        a.barh(i, 100 * d["loss"], color=GROUPS[d["group"]], height=0.68)
        a.plot([100 * (d["loss"] - d["std"]), 100 * (d["loss"] + d["std"])], [i, i], color=INK, lw=1)
    a.set_yticks(range(len(names)), names)
    a.set(
        title="Accuracy lost when a feature is shuffled",
        xlabel="percentage points on the test set, line: one standard deviation",
        ylim=(len(names) - 0.4, -0.6),
    )
    a.grid(axis="y", visible=False)
    used = [g for g in GROUPS if any(d["group"] == g for _, d in items)]
    a.legend([plt.Rectangle((0, 0), 1, 1, color=GROUPS[g]) for g in used], used, loc="lower right", fontsize=9)
    for i, n in enumerate(names):
        for j, m in enumerate(methods):
            place = r["ranks"][n][m]
            shade = (255 - (255 - np.array([0, 0, 128])) * max(0.0, (23 - place) / 22) ** 1.4) / 255
            b.add_patch(plt.Rectangle((j + 0.03, i - 0.47), 0.94, 0.94, facecolor=shade))
            b.text(j + 0.5, i, place, ha="center", va="center", fontsize=9, color="white" if place < 9 else INK)
    b.set_xticks(np.arange(6) + 0.5, ["Fisher", "ANOVA", "ReliefF", "SFS", "SBS", "RFE"], fontsize=9)
    b.xaxis.tick_top()
    b.tick_params(length=0)
    b.set(xlim=(0, 6), title="Place among 22 in six rankings")
    b.grid(False)
    for side in b.spines.values():
        side.set_visible(False)
    okno(
        fig,
        OUT / "features.png",
        "which features matter",
        "chart",
        ["published network, 100 shuffles each", "ranking: training images only"],
    )


def mazda() -> None:
    """My features against MaZda on the pictures of the repository."""
    r = results()["mazda"]
    near = np.array(r["scale"]) >= 0.6
    show = (
        "Mean",
        "Variance",
        "Skewness",
        "S(1,0)Correlat",
        "S(1,0)SumEntrp",
        "S(1,0)AngScMom",
        "S(0,1)Contrast",
        "S(1,0)InvDfMom",
        "Horzl_RLNonUni",
        "Horzl_LngREmph",
        "WavEnLH_s-2",
        "Teta4",
    )
    fig, axes = plt.subplots(3, 4, figsize=(8.2, 6.0))
    for ax, name in zip(axes.ravel(), show, strict=True):
        d = r["features"][name]
        x, y = np.array(d["mazda"]), np.array(d["own"])
        colour = GROUPS[d["group"]]
        low, high = min(x.min(), y.min()), max(x.max(), y.max())
        pad = 0.06 * (high - low)
        ax.plot([low - pad, high + pad], [low - pad, high + pad], color=MUTED, lw=0.9)
        ax.plot(x[~near], y[~near], "o", ms=5, mfc="white", mec=colour, mew=1.1)
        ax.plot(x[near], y[near], "o", ms=5.5, color=colour, mec="white", mew=0.6)
        ax.set_title(name, fontsize=9.5)
        ax.text(
            0.05,
            0.93,
            f"rank corr. {d['spearman_near']:.2f}",
            transform=ax.transAxes,
            va="top",
            fontsize=8.5,
            color=INK,
            bbox={"facecolor": "white", "edgecolor": "none", "pad": 1},
        )
        ax.locator_params(nbins=4)
        ax.tick_params(labelsize=7.5)
        if high > 5000:
            for axis in (ax.xaxis, ax.yaxis):
                axis.set_major_formatter(lambda v, _: f"{v / 1000:g}k" if v else "0")
    fig.supxlabel("MaZda 4.6, original picture", fontsize=10)
    fig.supylabel("skintex, reduced picture of this repository", fontsize=10)
    okno(
        fig,
        OUT / "mazda.png",
        "my features against MaZda",
        "chart",
        [
            f"full: {int(near.sum())} pictures reduced by less than 40%",
            f"empty: {int((~near).sum())} reduced more, not in the coefficient",
        ],
    )


PICTURES = {
    f.__name__: f
    for f in (banner, examples, segmentation, border, confusion, ladder, shortcut, learning, ranking, mazda)
}


def main(names: list[str]) -> None:
    """Draw the named pictures, or all of them. ``--films FOLDER`` writes the moving ones as mp4 too."""
    if "--films" in names:
        at = names.index("--films")
        FILMS.append(Path(names[at + 1]))
        FILMS[0].mkdir(parents=True, exist_ok=True)
        names = names[:at] + names[at + 2 :]
    for name in names or list(PICTURES):
        PICTURES[name]()


if __name__ == "__main__":
    main(sys.argv[1:])
