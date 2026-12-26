"""Finding the lesion and the square crop. The method of lab 2, without the manual review of the crops.

The working picture has a longer side of 512 px. Four masks are computed:

1. darkness: Otsu threshold on the smaller of L* and blue,
2. colour: distance in CIELAB from the skin at the border of the picture,
3. GrabCut started from the masks 1 and 2,
4. from the centre: colour distance after evening out the light, the spot nearest to the centre, GrabCut around it.

The mask that agrees best with the others wins. A lesion that fits in the picture gives a square around it with a 10%
margin (mode Z). A lesion cut by the border gives the largest square inside it (mode T).
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np
from PIL import Image

WORK_SIDE = 512
MARGIN = 0.10
MIN_SIDE = 64
MAX_SIDE = 1024
TOUCH_LIMIT = 0.04
SQUARE_COVER = 0.97
MIN_AREA, MAX_AREA = 0.002, 0.92
PREFERENCE = (3, 4, 1, 2)
METHODS = {1: "darkness", 2: "colour", 3: "GrabCut", 4: "from the centre"}
FRONT = (cv2.GC_FGD, cv2.GC_PR_FGD)


@dataclass(frozen=True)
class Crop:
    """A square in pixels of the original picture and the way it was found."""

    x0: int
    y0: int
    x1: int
    y1: int
    mode: str

    @property
    def side(self) -> int:
        """Side of the square."""
        return self.x1 - self.x0


@dataclass(frozen=True)
class Segmentation:
    """Masks of the working picture and the chosen crop. ``clean`` is the working picture without hair."""

    small: np.ndarray
    clean: np.ndarray
    field: np.ndarray
    hair: np.ndarray
    masks: dict[int, np.ndarray]
    crops: dict[int, Crop]
    chosen: int
    agreement: float

    @property
    def mask(self) -> np.ndarray:
        """The chosen mask."""
        return self.masks[self.chosen]

    @property
    def crop(self) -> Crop:
        """The chosen crop."""
        return self.crops[self.chosen]


def _u8(m: np.ndarray) -> np.ndarray:
    return m.astype(np.uint8)


def _erode(m: np.ndarray, k: int) -> np.ndarray:
    kernel = np.ones((k, k), np.uint8)
    return cv2.erode(_u8(m), kernel, borderType=cv2.BORDER_CONSTANT, borderValue=0).astype(bool)


def field_of_view(gray: np.ndarray) -> np.ndarray:
    """True where the picture shows skin. Very dark areas joined with the border (frame, vignette) are left out."""
    h, w = gray.shape
    dark = _u8(cv2.GaussianBlur(gray, (0, 0), 3) < 28)
    n, label, stats, _ = cv2.connectedComponentsWithStats(dark, connectivity=8)
    field = np.ones((h, w), bool)
    for i in range(1, n):
        x, y, ww, hh, area = stats[i]
        if (x == 0 or y == 0 or x + ww >= w or y + hh >= h) and area > 0.003 * h * w:
            field &= label != i
    field = cv2.morphologyEx(_u8(field), cv2.MORPH_OPEN, np.ones((9, 9), np.uint8)).astype(bool)
    if field.mean() < 0.2:
        field[:] = True
    return field


def hair_mask(gray: np.ndarray, field: np.ndarray) -> np.ndarray:
    """Thin, long, dark lines (black hat transform)."""
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
    lines = _u8((cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT, kernel) > 14) & field)
    _, label, stats, _ = cv2.connectedComponentsWithStats(lines, connectivity=8)
    area = stats[:, cv2.CC_STAT_AREA]
    length = np.maximum(stats[:, cv2.CC_STAT_WIDTH], stats[:, cv2.CC_STAT_HEIGHT]).clip(1)
    good = (area >= 25) & (length >= 22) & (area / length <= 5.0)
    good[0] = False
    return cv2.dilate(_u8(good[label]), np.ones((3, 3), np.uint8)).astype(bool)


def _fill(m: np.ndarray) -> np.ndarray:
    outlines, _ = cv2.findContours(_u8(m), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    return cv2.drawContours(np.zeros(m.shape, np.uint8), outlines, -1, 1, -1).astype(bool)


def _central_component(m: np.ndarray, field: np.ndarray) -> np.ndarray:
    """The component that covers most of the central ellipse, with its holes filled."""
    h, w = m.shape
    a = cv2.morphologyEx(_u8(m), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    a = cv2.morphologyEx(a, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
    n, label, stats, _ = cv2.connectedComponentsWithStats(a, connectivity=8)
    if n <= 1:
        return np.zeros((h, w), bool)
    yy, xx = np.ogrid[:h, :w]
    centre = ((xx - w / 2) / (0.3 * w)) ** 2 + ((yy - h / 2) / (0.3 * h)) ** 2 <= 1
    cover = np.bincount(label[centre].ravel(), minlength=n)[1:]
    best = int(np.argmax(cover if cover.max() > 0 else stats[1:, cv2.CC_STAT_AREA])) + 1
    return _fill(label == best) & field


def _otsu(channel: np.ndarray, where: np.ndarray) -> float:
    v = channel[where]
    if v.size < 10:
        return 128.0
    return float(cv2.threshold(v.reshape(-1, 1), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[0])


def _lab(rgb: np.ndarray, blur: float) -> np.ndarray:
    lab = cv2.cvtColor(cv2.GaussianBlur(rgb, (0, 0), blur), cv2.COLOR_RGB2LAB).astype(np.float32)
    lab[:, :, 0] *= 100 / 255.0
    lab[:, :, 1:] -= 128
    return lab


def _lab_even_light(rgb: np.ndarray) -> np.ndarray:
    lab = _lab(rgb, 1.5)
    light = lab[:, :, 0]
    h, w = light.shape
    k = 32 / max(h, w)
    tiny = cv2.resize(light, (max(4, int(w * k)), max(4, int(h * k))), interpolation=cv2.INTER_AREA)
    tiny = cv2.medianBlur(np.clip(tiny * 2.55, 0, 255).astype(np.uint8), 9).astype(np.float32) / 2.55
    background = cv2.resize(tiny, (w, h), interpolation=cv2.INTER_CUBIC)
    background = cv2.GaussianBlur(background, (0, 0), max(h, w) * 0.06)
    out = lab.copy()
    out[:, :, 0] = light / np.maximum(background, 5) * float(np.median(light))
    return out


def mask_darkness(rgb: np.ndarray, field: np.ndarray) -> np.ndarray:
    """Mask 1: darker than the skin."""
    light = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)[:, :, 0]
    channel = cv2.GaussianBlur(np.minimum(light, rgb[:, :, 2]), (0, 0), 3)
    return _central_component((channel < _otsu(channel, field)) & field, field)


def mask_colour(rgb: np.ndarray, field: np.ndarray, helper: np.ndarray) -> np.ndarray:
    """Mask 2: colour far from the skin at the border. ``helper`` is mask 1, its surroundings are not taken as skin."""
    lab = _lab(rgb, 2.0)
    h, w = field.shape
    ring = field & ~_erode(field, 2 * max(3, int(min(h, w) * 0.10)) + 1)
    if helper.any():
        outside = ring & ~cv2.dilate(_u8(helper), np.ones((15, 15), np.uint8)).astype(bool)
        if np.count_nonzero(outside) > 0.3 * np.count_nonzero(ring):
            ring = outside
    if not ring.any():
        ring = field
    distance = np.sqrt(((lab - np.median(lab[ring], axis=0)) ** 2).sum(axis=2))
    d8 = cv2.GaussianBlur(np.clip(distance * 4, 0, 255).astype(np.uint8), (0, 0), 2)
    return _central_component((d8 > max(_otsu(d8, field), 24.0)) & field, field)


def _grabcut(rgb: np.ndarray, trimap: np.ndarray, seed: int, rounds: int = 4) -> np.ndarray | None:
    cv2.setRNGSeed(seed)  # GrabCut starts from a random clustering of colours
    try:
        cv2.grabCut(rgb, trimap, None, np.zeros((1, 65)), np.zeros((1, 65)), rounds, cv2.GC_INIT_WITH_MASK)
    except cv2.error:
        return None
    return np.isin(trimap, FRONT)


def mask_grabcut(rgb: np.ndarray, field: np.ndarray, m1: np.ndarray, m2: np.ndarray, seed: int = 0) -> np.ndarray:
    """Mask 3: GrabCut on a picture of 256 px, started from the masks 1 and 2."""
    h, w = field.shape
    k = 256 / max(h, w)
    size = max(8, round(w * k)), max(8, round(h * k))

    def small(m: np.ndarray) -> np.ndarray:
        return cv2.resize(_u8(m), size, interpolation=cv2.INTER_NEAREST).astype(bool)

    f, a, b = small(field), small(m1), small(m2)
    trimap = np.full(f.shape, cv2.GC_PR_BGD, np.uint8)
    if (a | b).any():
        trimap[a | b] = cv2.GC_PR_FGD
        if np.count_nonzero(a & b) > 50:
            trimap[cv2.erode(_u8(a & b), np.ones((3, 3), np.uint8)).astype(bool)] = cv2.GC_FGD
    else:
        yy, xx = np.ogrid[: size[1], : size[0]]
        dx, dy = (xx - size[0] / 2) / (0.2 * size[0]), (yy - size[1] / 2) / (0.2 * size[1])
        trimap[dx**2 + dy**2 <= 1] = cv2.GC_PR_FGD
    trimap[~f] = cv2.GC_BGD
    front = np.isin(trimap, FRONT)
    if front.sum() < 20 or (~front).sum() < 20:
        return m1 | m2
    m = _grabcut(cv2.resize(rgb, size, interpolation=cv2.INTER_AREA), trimap, seed)
    if m is None:
        return m1 | m2
    return _central_component(cv2.resize(_u8(m), (w, h), interpolation=cv2.INTER_NEAREST).astype(bool) & field, field)


def _central_spot(rgb: np.ndarray, field: np.ndarray, window: float) -> np.ndarray | None:
    """The coloured spot nearest to the middle of the picture, or None when nothing lies near it."""
    h, w = field.shape
    lab = _lab_even_light(rgb)
    distance = np.sqrt(((lab - np.median(lab[field], axis=0)) ** 2).sum(axis=2))
    d8 = cv2.GaussianBlur(np.clip(distance * 6, 0, 255).astype(np.uint8), (0, 0), 1.5)
    inner = np.zeros_like(field)
    rows = slice(int(h * (1 - window) / 2), int(h * (1 + window) / 2))
    inner[rows, int(w * (1 - window) / 2) : int(w * (1 + window) / 2)] = True
    m = _u8((d8 > max(_otsu(d8, inner & field), 30.0)) & field)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    n, label, stats, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    yy, xx = np.mgrid[:h, :w]
    to_centre = np.hypot(xx - w / 2, yy - h / 2)
    near = [(float(to_centre[label == i].min()), i) for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] >= 30]
    if not near or min(near)[0] > 0.25 * min(h, w):
        return None
    return label == min(near)[1]


def mask_from_centre(rgb: np.ndarray, field: np.ndarray, seed: int = 0, window: float = 0.62) -> np.ndarray:
    """Mask 4: GrabCut in a window around the spot nearest to the centre."""
    h, w = field.shape
    spot = _central_spot(rgb, field, window)
    if spot is None:
        return np.zeros_like(field)
    ys, xs = np.nonzero(spot)
    grow_x, grow_y = (xs.max() - xs.min() + 1) * 0.6 + 8, (ys.max() - ys.min() + 1) * 0.6 + 8
    x0, x1 = int(max(0, xs.min() - grow_x)), int(min(w, xs.max() + grow_x + 1))
    y0, y1 = int(max(0, ys.min() - grow_y)), int(min(h, ys.max() + grow_y + 1))
    wx0, wx1, wy0, wy1 = max(0, x0 - 6), min(w, x1 + 6), max(0, y0 - 6), min(h, y1 + 6)
    part = np.ascontiguousarray(rgb[wy0:wy1, wx0:wx1])
    trimap = np.full(part.shape[:2], cv2.GC_BGD, np.uint8)
    trimap[y0 - wy0 : y1 - wy0, x0 - wx0 : x1 - wx0] = cv2.GC_PR_BGD
    part_spot = spot[wy0:wy1, wx0:wx1]
    trimap[part_spot] = cv2.GC_PR_FGD
    trimap[cv2.erode(_u8(part_spot), np.ones((5, 5), np.uint8)).astype(bool)] = cv2.GC_FGD
    trimap[~field[wy0:wy1, wx0:wx1]] = cv2.GC_BGD
    ph, pw = trimap.shape
    k = min(1.0, 256 / max(ph, pw))
    if k < 1:
        part = cv2.resize(part, (max(8, int(pw * k)), max(8, int(ph * k))), interpolation=cv2.INTER_AREA)
        trimap = cv2.resize(trimap, (part.shape[1], part.shape[0]), interpolation=cv2.INTER_NEAREST)
    if (trimap == cv2.GC_PR_BGD).sum() < 20 or not np.isin(trimap, FRONT).any():
        return _fill(spot)
    cut = _grabcut(part, trimap, seed)
    whole = _u8(spot)
    if cut is not None:
        whole = np.zeros((h, w), np.uint8)
        whole[wy0:wy1, wx0:wx1] = cv2.resize(_u8(cut), (pw, ph), interpolation=cv2.INTER_NEAREST) if k < 1 else cut
    whole = cv2.morphologyEx(whole, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, label, _, _ = cv2.connectedComponentsWithStats(whole, connectivity=8)
    if n <= 1:
        return _fill(spot)
    overlap = np.bincount(label[spot].ravel(), minlength=n)[1:]
    return _fill(label == 1 + int(np.argmax(overlap))) & field


def iou(a: np.ndarray, b: np.ndarray) -> float:
    """Common area of two masks divided by their joint area."""
    union = np.count_nonzero(a | b)
    return float(np.count_nonzero(a & b) / union) if union else 0.0


def box_iou(a: Crop, b: Crop) -> float:
    """The same for two squares."""
    w = max(0, min(a.x1, b.x1) - max(a.x0, b.x0))
    h = max(0, min(a.y1, b.y1) - max(a.y0, b.y0))
    common = w * h
    return common / (a.side * (a.y1 - a.y0) + b.side * (b.y1 - b.y0) - common)


def touch(m: np.ndarray, field: np.ndarray) -> float:
    """Share of the outline of the mask that lies on the border of the field of view."""
    if not m.any():
        return 0.0
    outline = m & ~_erode(m, 3)
    return float(np.count_nonzero(outline & field & ~_erode(field, 7)) / max(1, np.count_nonzero(outline)))


def largest_square(m: np.ndarray, cover: float = SQUARE_COVER) -> tuple[int, int, int] | None:
    """Largest square covered by the mask in at least ``cover``: left, top, side. Found by bisection on the side."""
    if not m.any():
        return None
    area = cv2.integral(_u8(m)).astype(np.int64)
    ys, xs = np.nonzero(m)
    cy, cx = ys.mean(), xs.mean()
    best, low, high = None, 4, min(m.shape)
    while low <= high:
        s = (low + high) // 2
        inside = area[s:, s:] - area[:-s, s:] - area[s:, :-s] + area[:-s, :-s]
        good = inside >= cover * s * s
        if good.any():
            gy, gx = np.nonzero(good)
            i = int(np.argmin((gy + s / 2 - cy) ** 2 + (gx + s / 2 - cx) ** 2))
            best, low = (int(gx[i]), int(gy[i]), s), s + 1
        else:
            high = s - 1
    return best


def square_crop(m: np.ndarray, field: np.ndarray, width: int, height: int) -> Crop | None:
    """The square crop in pixels of the original picture of the given size."""
    if not m.any():
        return None
    scale = width / m.shape[1]
    ys, xs = np.nonzero(m)
    x0, x1 = xs.min() * scale, (xs.max() + 1) * scale
    y0, y1 = ys.min() * scale, (ys.max() + 1) * scale
    longest = max(x1 - x0, y1 - y0)
    if touch(m, field) <= TOUCH_LIMIT and longest <= min(width, height):
        side = min(max(longest * (1 + 2 * MARGIN), MIN_SIDE), min(width, height))
        left = round(float(np.clip((x0 + x1) / 2 - side / 2, 0, width - side)))
        top = round(float(np.clip((y0 + y1) / 2 - side / 2, 0, height - side)))
        s = min(round(side), width - left, height - top)
        return Crop(left, top, left + s, top + s, "Z")
    square = largest_square(m)
    if square is None:
        return None
    left, top = round(square[0] * scale), round(square[1] * scale)
    s = min(round(square[2] * scale), width - left, height - top)
    return Crop(left, top, left + s, top + s, "T")


def shrink(image: Image.Image, side: int = WORK_SIDE) -> np.ndarray:
    """RGB copy with the longer side of at most ``side`` pixels."""
    rgb = image.convert("RGB")
    k = side / max(rgb.size)
    if k < 1:
        rgb = rgb.resize((max(1, round(rgb.width * k)), max(1, round(rgb.height * k))), Image.LANCZOS)
    return np.ascontiguousarray(np.asarray(rgb))


def segment(image: Image.Image, seed: int = 0) -> Segmentation:
    """Four masks of a dermoscopic picture, the winning one and its square crop."""
    small = shrink(image)
    gray = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY)
    field = field_of_view(gray)
    hair = hair_mask(gray, field)
    clean = cv2.inpaint(small, _u8(hair), 5, cv2.INPAINT_TELEA) if hair.any() else small
    m1 = mask_darkness(clean, field)
    m2 = mask_colour(clean, field, m1)
    masks = {1: m1, 2: m2, 3: mask_grabcut(clean, field, m1, m2, seed), 4: mask_from_centre(clean, field, seed)}
    crops: dict[int, Crop] = {}
    for i, m in masks.items():
        share = np.count_nonzero(m) / max(1, np.count_nonzero(field))
        crop = square_crop(m, field, *image.size)
        glare = share < 0.02 and touch(m, field) > TOUCH_LIMIT  # a small spot stuck to the border is usually the lamp
        if crop is not None and MIN_AREA <= share <= MAX_AREA and not glare:
            crops[i] = crop
    if not crops:
        raise ValueError("no lesion found in the picture")
    votes = {i: round(sum(iou(masks[i], masks[j]) for j in crops if j != i), 2) for i in crops}
    chosen = max(crops, key=lambda i: (votes[i], -PREFERENCE.index(i)))
    agreement = max([iou(masks[chosen], masks[j]) for j in crops if j != chosen] or [0.0])
    return Segmentation(small, clean, field, hair, masks, crops, chosen, agreement)


def cut_gray(image: Image.Image, crop: Crop, side: int | None = None) -> np.ndarray:
    """The crop as a grey 8-bit array (ITU-R BT.601 weights), at most 1024 px wide, or resized to ``side``."""
    c = image.convert("RGB").crop((crop.x0, crop.y0, crop.x1, crop.y1)).convert("L")
    n = min(c.size)
    c = c.crop((0, 0, n, n))
    if side is not None and side != n:
        c = c.resize((side, side), Image.BICUBIC if side > n else Image.LANCZOS)
    elif side is None and n > MAX_SIDE:
        c = c.resize((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
    return np.asarray(c)
