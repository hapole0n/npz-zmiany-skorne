"""Video for the windows: decode with ffmpeg, denoise, crop, dither every frame to one small palette per clip."""
from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

from okna import BAYER


def _size(path) -> tuple[int, int]:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                          "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True).stdout
    w, h = out.strip().split(",")[:2]
    return int(w), int(h)


def frames(path, t0, dur, fps, w, h, cx=0.5, cy=0.5, zoom=1.0, eq="contrast=1.08:saturation=1.15", denoise="hqdn3d=5:4:9:7", speed=1.0) -> np.ndarray:
    """Cropped frames as an array (n, h, w, 3). zoom above 1 crops closer around (cx, cy)."""
    vw, vh = _size(path)
    k = max(w / vw, h / vh) * zoom
    sw, sh = int(np.ceil(vw * k / 2)) * 2, int(np.ceil(vh * k / 2)) * 2
    x = int(min(max(sw * cx - w / 2, 0), sw - w))
    y = int(min(max(sh * cy - h / 2, 0), sh - h))
    vf = f"setpts=PTS/{speed},fps={fps},{denoise},eq={eq},scale={sw}:{sh}:flags=area,crop={w}:{h}:{x}:{y}"
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t0), "-t", str(dur * speed), "-i", str(path), "-an", "-vf", vf,
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)


def palette(a: np.ndarray, colors: int, fixed=()) -> np.ndarray:
    pick = a[np.linspace(0, len(a) - 1, min(8, len(a))).astype(int)]
    im = Image.fromarray(pick.reshape(-1, a.shape[2], 3))
    n = colors - len(fixed)
    pal = np.array(im.quantize(n, method=Image.MEDIANCUT, kmeans=3).getpalette()[: 3 * n], np.uint8).reshape(-1, 3)
    return np.vstack([pal, np.array(fixed, np.uint8).reshape(-1, 3)]) if len(fixed) else pal


def dither_all(a: np.ndarray, colors=24, strength=30, fixed=(), pal=None) -> list[Image.Image]:
    """Ordered dithering with a lookup table, the same palette for the whole clip, so still parts do not flicker."""
    pal = palette(a, colors, fixed) if pal is None else pal
    g = (np.arange(64) * 255 / 63).astype(np.float32)
    grid = np.stack(np.meshgrid(g, g, g, indexing="ij"), -1).reshape(-1, 3)
    w = np.array([0.30, 0.59, 0.11], np.float32)
    lut = np.empty(len(grid), np.uint8)
    for i in range(0, len(grid), 32768):
        lut[i:i + 32768] = (((grid[i:i + 32768, None] - pal[None].astype(np.float32)) ** 2) * w).sum(-1).argmin(1)
    h, ww = a.shape[1:3]
    t = (np.tile(BAYER, (h // 8 + 1, ww // 8 + 1))[:h, :ww, None] * strength).astype(np.int16)
    out = []
    for f in a:
        q = np.clip(f.astype(np.int16) + t, 0, 255).astype(np.uint8) >> 2
        idx = lut[(q[..., 0].astype(np.int32) << 12) | (q[..., 1].astype(np.int32) << 6) | q[..., 2]]
        out.append(Image.fromarray(pal[idx]))
    return out


def clip(path, t0, dur, fps, w, h, colors=24, strength=30, **kw) -> list[Image.Image]:
    return dither_all(frames(path, t0, dur, fps, w, h, **kw), colors, strength)


def save_gif(shots, path, ms, k=2, lossy=0):
    """Exact palette (no second quantisation) when the whole animation fits in 256 colours. gifsicle, if present, squeezes the file."""
    arrs = [np.asarray(s.im if hasattr(s, "im") else s) for s in shots]
    code = lambda a: (a[..., 0].astype(np.uint32) << 16) | (a[..., 1].astype(np.uint32) << 8) | a[..., 2]
    codes = [code(a) for a in arrs]
    uniq = np.unique(np.concatenate([np.unique(c) for c in codes]))
    ms = list(ms) if isinstance(ms, (list, tuple)) else [ms] * len(arrs)
    if len(uniq) <= 256:
        pal = np.stack([uniq >> 16, (uniq >> 8) & 255, uniq & 255], 1).astype(np.uint8)
        ims = []
        for c in codes:
            im = Image.fromarray(np.searchsorted(uniq, c).astype(np.uint8), "P")
            im.putpalette(pal.tobytes())
            ims.append(im.resize((im.width * k, im.height * k), Image.NEAREST))
    else:
        ims = []
        for a in arrs:
            im = Image.fromarray(a).quantize(256, method=Image.MEDIANCUT, dither=Image.Dither.NONE)
            ims.append(im.resize((im.width * k, im.height * k), Image.NEAREST))
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    ims[0].save(path, save_all=True, append_images=ims[1:], duration=ms, loop=0, optimize=False, disposal=1)
    before = path.stat().st_size
    from shutil import which
    exe = which("gifsicle") or next((str(p) for p in Path(__file__).resolve().parents[1].glob("narzedzia/bin/gifsicle_arm64")), None)
    if exe:
        args = [exe, "-O3", "--no-warnings", "-b", str(path)] + ([f"--lossy={lossy}"] if lossy else [])
        subprocess.run(args, check=False)
    return len(uniq), before, path.stat().st_size
