"""Render the saved tile grid into a multi-resolution map tile pyramid using the
game's own minimap textures.

Orientation: identical to the in-game map with the camera at heading 0
(screen right = +Z, screen down = +X).  World coordinates (x, z) map to Leaflet
CRS.Simple as lat = -x, lng = z with the transform defined in web/src/crs.ts:
    pixel = 2^zoom / 8 * (coord + EXTENT/2)

Tile grid index of a world point:  tx = round(x/4 + W/2), tz = round(z/4 + H/2)
and tiles[tz, tx] holds its ground type.
"""
import math
import os
import struct
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

from .config import DATA_DIR

TILE = 256
UNITS_PER_PX_Z0 = 8.0      # world units per pixel at zoom 0
EXTENT = 2048.0            # world units covered by zoom 0 (one 256px tile)
TEX_REPEAT_UNITS = 32.0    # one minimap texture repeat = 8 game tiles

IMPASSABLE_RGB = np.array([10, 12, 18], np.float32)


def extent_for(width_tiles: int) -> float:
    span = width_tiles * 4
    e = 256.0 * UNITS_PER_PX_Z0
    while e < span + 64:
        e *= 2
    return e


class Renderer:
    def __init__(self, world, gamedb, tex_dir: Path):
        self.W = world["width"]
        self.H = world["height"]
        self.tiles = world["tiles"].astype(np.int32)
        self.extent = extent_for(max(self.W, self.H))
        id_to_name = {v: k for k, v in world["tile_map"].items()}
        tdefs = gamedb["tiles"]
        n_ids = int(self.tiles.max()) + 1
        # per tile id: (kind, texture array or None, tint, order)
        self.kind = {}
        self.order = np.zeros(max(n_ids, 1), np.int32)
        self.tex_src = {}
        self.ocean_col = {}
        for tid in np.unique(self.tiles):
            tid = int(tid)
            name = id_to_name.get(tid, "IMPASSABLE")
            d = tdefs.get(name)
            if not d or d["range"] == "IMPASSABLE" or name in ("IMPASSABLE", "FAKE_GROUND"):
                self.kind[tid] = "void"
                self.order[tid] = -1
                continue
            self.order[tid] = d["order"]
            if d["range"] == "OCEAN":
                self.kind[tid] = "ocean"
                c = d.get("minimap_color") or [20, 30, 50, 200]
                self.ocean_col[tid] = c
                tex = "ocean_noise"
            else:
                self.kind[tid] = "land"
                tex = d.get("mini") or d.get("noise")
            p = tex_dir / f"{tex}.png"
            if not p.exists():
                p = tex_dir / f"{d.get('noise')}.png"
            img = Image.open(p).convert("RGBA") if p.exists() else Image.new("RGBA", (64, 64), (128, 128, 128, 255))
            self.tex_src[tid] = img
        self._tex_cache = {}
        # coherent noise for organic tile edges
        rng = np.random.default_rng(1234)
        self.jitter = rng.standard_normal((2, self.H + 8, self.W + 8)).astype(np.float32)
        from scipy.ndimage import gaussian_filter  # noqa
        self.jitter = np.stack([gaussian_filter(j, 1.2) for j in self.jitter]) * 1.8

    # --- textures -------------------------------------------------------
    def tex_for(self, tid, px_per_unit):
        key = (tid, round(px_per_unit, 5))
        t = self._tex_cache.get(key)
        if t is not None:
            return t
        src = self.tex_src[tid]
        size = max(1, int(round(TEX_REPEAT_UNITS * px_per_unit)))
        img = src.resize((size, size), Image.LANCZOS if size < src.size[0] else Image.BICUBIC)
        arr = np.asarray(img, np.float32)[..., :3]
        if self.kind[tid] == "ocean":
            r, g, b, a = self.ocean_col[tid]
            a = a / 255.0
            lum = arr.mean(axis=2, keepdims=True) / 255.0
            base = np.array([24, 52, 72], np.float32)
            tint = np.array([r, g, b], np.float32)
            col = base * (1 - a) + tint * a
            arr = col * (0.75 + 0.5 * lum)
        self._tex_cache[key] = arr
        return arr

    # --- core -----------------------------------------------------------
    def render_px(self, x0, z0, px_per_unit, w, h):
        """Render a w*h image whose top-left pixel centre is world (x0, z0).
        Rows advance +x, columns advance +z."""
        step = 1.0 / px_per_unit
        xs = x0 + (np.arange(h, dtype=np.float32) + 0.5) * step
        zs = z0 + (np.arange(w, dtype=np.float32) + 0.5) * step
        X = xs[:, None].repeat(w, 1)
        Z = zs[None, :].repeat(h, 0)
        fx = X / 4.0 + self.W / 2.0
        fz = Z / 4.0 + self.H / 2.0
        # jitter (bilinear sample of the smoothed noise field) for organic borders
        jx = self._sample(self.jitter[0], fx, fz) * 0.18
        jz = self._sample(self.jitter[1], fx, fz) * 0.18
        gx = fx + jx
        gz = fz + jz
        ix0 = np.floor(gx).astype(np.int32)
        iz0 = np.floor(gz).astype(np.int32)
        tx = gx - ix0
        tz = gz - iz0
        def tile_at(ix, iz):
            inside = (ix >= 0) & (ix < self.W) & (iz >= 0) & (iz < self.H)
            out = np.zeros(ix.shape, np.int32)
            out[inside] = self.tiles[iz[inside], ix[inside]]
            return out, inside
        corners = []
        for dx, dz, wgt in ((0, 0, (1 - tx) * (1 - tz)), (1, 0, tx * (1 - tz)),
                            (0, 1, (1 - tx) * tz), (1, 1, tx * tz)):
            t, ins = tile_at(ix0 + dx, iz0 + dz)
            corners.append((t, wgt * ins))
        ids = np.unique(np.concatenate([c[0].ravel() for c in corners]))
        acc = np.zeros((h, w, 3), np.float32)
        wsum = np.zeros((h, w), np.float32)
        land_cov = np.zeros((h, w), np.float32)
        for tid in ids:
            tid = int(tid)
            cov = np.zeros((h, w), np.float32)
            for t, wgt in corners:
                cov += np.where(t == tid, wgt, 0)
            if not cov.any():
                continue
            kind = self.kind.get(tid, "void")
            # sharpen so tiles stay crisp with a soft blended edge; higher render order wins ties
            pr = 1.0 + 0.002 * max(self.order[tid], 0) if tid < len(self.order) else 1.0
            wgt = np.power(cov, 6.0) * pr
            if kind == "void":
                col = np.broadcast_to(IMPASSABLE_RGB, (h, w, 3))
            else:
                tex = self.tex_for(tid, px_per_unit)
                s = tex.shape[0]
                # texture coordinates in world space so seams never appear between map tiles
                ry = (np.floor(X * px_per_unit).astype(np.int64)) % s
                rx = (np.floor(Z * px_per_unit).astype(np.int64)) % s
                col = tex[ry, rx]
            acc += col * wgt[..., None]
            wsum += wgt
            if kind == "land":
                land_cov += cov
        img = acc / np.maximum(wsum, 1e-6)[..., None]
        # dark coastline outline like the in-game map
        edge = np.clip(1.0 - np.abs(land_cov - 0.5) * 4.0, 0, 1)
        img *= (1.0 - 0.55 * edge)[..., None]
        return np.clip(img, 0, 255).astype(np.uint8)

    def _sample(self, field, fx, fz):
        # field indexed [z, x] with 4-tile padding
        x = np.clip(fx + 4, 0, field.shape[1] - 2)
        z = np.clip(fz + 4, 0, field.shape[0] - 2)
        x0 = np.floor(x).astype(np.int32)
        z0 = np.floor(z).astype(np.int32)
        tx = x - x0
        tz = z - z0
        return (field[z0, x0] * (1 - tx) * (1 - tz) + field[z0, x0 + 1] * tx * (1 - tz)
                + field[z0 + 1, x0] * (1 - tx) * tz + field[z0 + 1, x0 + 1] * tx * tz)

    def tile_image(self, zoom, col, row):
        ppu = (2 ** zoom) / UNITS_PER_PX_Z0
        half = self.extent / 2
        z0 = col * TILE / ppu - half
        x0 = row * TILE / ppu - half
        return self.render_px(x0, z0, ppu, TILE, TILE)

    def tile_range(self, zoom):
        """Columns/rows at this zoom that intersect the world bounds."""
        ppu = (2 ** zoom) / UNITS_PER_PX_Z0
        half = self.extent / 2
        span = self.W * 2 + 8
        lo = int(math.floor((-span + half) * ppu / TILE))
        hi = int(math.floor((span + half) * ppu / TILE))
        n = 2 ** zoom * int(self.extent / (256 * UNITS_PER_PX_Z0))
        return max(lo, 0), min(hi, n - 1)


# --- pyramid generation (multiprocess) ------------------------------------
_R = None


def _init(world, gamedb, tex_dir):
    global _R
    _R = Renderer(world, gamedb, tex_dir)


def _render_job(args):
    zoom, col, row, out = args
    arr = _R.tile_image(zoom, col, row)
    Image.fromarray(arr, "RGB").save(out, "WEBP", quality=88, method=4)
    return out


def build_pyramid(world, gamedb, out_dir: Path, max_zoom=6, workers=None, verbose=True):
    tex_dir = DATA_DIR / "textures"
    r = Renderer(world, gamedb, tex_dir)
    jobs = []
    for z in range(0, max_zoom + 1):
        lo, hi = r.tile_range(z)
        for c in range(lo, hi + 1):
            for rr in range(lo, hi + 1):
                p = out_dir / str(z) / str(c)
                p.mkdir(parents=True, exist_ok=True)
                jobs.append((z, c, rr, str(p / f"{rr}.webp")))
    if verbose:
        print(f"  rendering {len(jobs)} map tiles (zoom 0-{max_zoom})")
    workers = workers or max(1, (os.cpu_count() or 2) - 1)
    with ProcessPoolExecutor(workers, initializer=_init, initargs=(world, gamedb, tex_dir)) as ex:
        for i, _ in enumerate(ex.map(_render_job, jobs, chunksize=16)):
            if verbose and i % 1000 == 0:
                print(f"    {i}/{len(jobs)}")
    return {"extent": r.extent, "max_native_zoom": max_zoom}


# --- streaming PNG export ---------------------------------------------------
def _png_chunk(tag, data):
    c = struct.pack(">I", len(data)) + tag + data
    return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def _strip_job(args):
    x0, z0, ppu, size_px, sy, h = args
    rows = []
    for sx in range(0, size_px, 2048):
        w = min(2048, size_px - sx)
        rows.append(_R.render_px(x0 + sy / ppu, z0 + sx / ppu, ppu, w, h))
    block = np.concatenate(rows, axis=1)
    raw = np.concatenate([np.zeros((h, 1), np.uint8), block.reshape(h, -1)], axis=1).tobytes()
    return raw


def export_png(world, gamedb, out_path: Path, size_px: int, verbose=True, workers=None):
    """Render the whole world to a size_px x size_px PNG, streamed strip by strip
    (never holds the full image in memory). Uses the same renderer as the map tiles."""
    r = Renderer(world, gamedb, DATA_DIR / "textures")
    span = r.W * 4.0
    ppu = size_px / span
    x0 = z0 = -span / 2
    strip = 128
    jobs = [(x0, z0, ppu, size_px, sy, min(strip, size_px - sy)) for sy in range(0, size_px, strip)]
    comp = zlib.compressobj(6)
    workers = workers or max(1, (os.cpu_count() or 2) - 1)
    tmp = out_path.with_suffix(".part")
    with open(tmp, "wb") as f, ProcessPoolExecutor(workers, initializer=_init,
                                                    initargs=(world, gamedb, DATA_DIR / "textures")) as ex:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(_png_chunk(b"IHDR", struct.pack(">IIBBBBB", size_px, size_px, 8, 2, 0, 0, 0)))
        for i, raw in enumerate(ex.map(_strip_job, jobs)):
            data = comp.compress(raw)
            if data:
                f.write(_png_chunk(b"IDAT", data))
            if verbose and i % 16 == 0:
                print(f"    {out_path.name}: {i * strip}/{size_px} rows", flush=True)
        f.write(_png_chunk(b"IDAT", comp.flush()))
        f.write(_png_chunk(b"IEND", b""))
    os.replace(tmp, out_path)
