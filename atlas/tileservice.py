"""On-demand map tile rendering.

A world's terrain is rendered lazily: when the browser asks for a tile that is not
on disk yet, it is rendered immediately (highest priority) by a pool of worker
processes and cached. After an import, every tile of the world is also queued at
low priority, so the whole pyramid fills in the background while you browse.
Opening a new world therefore shows its map in about a second instead of waiting
for thousands of tiles.
"""
import heapq
import itertools
import json
import os
import threading
from concurrent.futures import Future, ProcessPoolExecutor
from pathlib import Path

import numpy as np

from .config import DATA_DIR

TEX_DIR = DATA_DIR / "textures"

# ---------------------------------------------------------------------------
# worker side
_RENDERERS = {}
_GAMEDB = None


def _renderer(grid_path):
    global _GAMEDB
    r = _RENDERERS.get(grid_path)
    if r is None:
        from .render import Renderer
        if _GAMEDB is None:
            _GAMEDB = json.loads((DATA_DIR / "gamedb.json").read_text(encoding="utf-8"))
        d = np.load(grid_path, allow_pickle=False)
        meta = json.loads(Path(grid_path).with_name("grid.json").read_text(encoding="utf-8"))
        world = {"width": meta["width"], "height": meta["height"], "tiles": d["tiles"], "tile_map": meta["tile_map"]}
        r = Renderer(world, _GAMEDB, TEX_DIR)
        if len(_RENDERERS) > 4:
            _RENDERERS.clear()
        _RENDERERS[grid_path] = r
    return r


def _render(grid_path, z, x, y, out):
    from PIL import Image
    out = Path(out)
    if out.exists():
        return str(out)
    arr = _renderer(grid_path).tile_image(z, x, y)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(f".{os.getpid()}.tmp")
    Image.fromarray(arr, "RGB").save(tmp, "WEBP", quality=88, method=4)
    os.replace(tmp, out)
    return str(out)


def _warm():
    from . import render  # noqa: F401  (import numpy/scipy/PIL once per worker)
    return os.getpid()


# ---------------------------------------------------------------------------
# server side
def save_grid(world, tdir: Path):
    """Store the decoded tile grid so workers can render this world later."""
    tdir.mkdir(parents=True, exist_ok=True)
    np.savez(tdir / "grid.npz", tiles=world["tiles"])
    (tdir / "grid.json").write_text(json.dumps({"width": world["width"], "height": world["height"],
                                                 "tile_map": world["tile_map"]}), encoding="utf-8")


def tile_bounds(width, z):
    """(lo, hi) tile column/row range at zoom z that overlaps a world of `width` tiles."""
    from .render import TILE, UNITS_PER_PX_Z0, extent_for
    extent = extent_for(width)
    half = extent / 2
    span = width * 2 + 8
    ppu = (2 ** z) / UNITS_PER_PX_Z0
    n = 2 ** z * int(extent / (256 * UNITS_PER_PX_Z0))
    return max(int((-span + half) * ppu // TILE), 0), min(int((span + half) * ppu // TILE), n - 1)


def tile_jobs(width, max_zoom=6):
    """Every (z, x, y) tile that overlaps the world, lowest zoom first."""
    from .render import TILE, UNITS_PER_PX_Z0, extent_for
    extent = extent_for(width)
    half = extent / 2
    span = width * 2 + 8
    out = []
    for z in range(max_zoom + 1):
        ppu = (2 ** z) / UNITS_PER_PX_Z0
        n = 2 ** z * int(extent / (256 * UNITS_PER_PX_Z0))
        lo = max(int((-span + half) * ppu // TILE), 0)
        hi = min(int((span + half) * ppu // TILE), n - 1)
        out += [(z, c, r) for c in range(lo, hi + 1) for r in range(lo, hi + 1)]
    return out


class TileService:
    def __init__(self, workers=None):
        self.workers = workers or max(2, (os.cpu_count() or 4) - 2)
        self.pool = None
        self.heap = []
        self.seq = itertools.count()
        self.cv = threading.Condition()
        self.inflight = {}  # out path -> Future (shared by every waiter)
        self.running = 0
        self.bg_generation = 0
        threading.Thread(target=self._dispatch, daemon=True).start()

    def start(self):
        if self.pool is None:
            self.pool = ProcessPoolExecutor(self.workers)
            for _ in range(self.workers):
                self.pool.submit(_warm)

    def request(self, tdir: Path, z, x, y, priority=0, gen=None) -> Future:
        out = tdir / str(z) / str(x) / f"{y}.webp"
        with self.cv:
            f = self.inflight.get(str(out))
            if f is not None:
                if priority == 0:  # a visible tile: move it to the front
                    heapq.heappush(self.heap, (0, next(self.seq), str(tdir), z, x, y, str(out), None))
                    self.cv.notify()
                return f
            f = Future()
            if out.exists():
                f.set_result(str(out))
                return f
            self.inflight[str(out)] = f
            heapq.heappush(self.heap, (priority, next(self.seq), str(tdir), z, x, y, str(out), gen))
            self.cv.notify()
            return f

    def prefill(self, tdir: Path, width, max_zoom=6):
        """Queue the whole pyramid at low priority (cancels an older world's prefill)."""
        with self.cv:
            self.bg_generation += 1
            gen = self.bg_generation
        for (z, x, y) in tile_jobs(width, max_zoom):
            if not (tdir / str(z) / str(x) / f"{y}.webp").exists():
                self.request(tdir, z, x, y, priority=1 + z, gen=gen)

    def progress(self):
        with self.cv:
            return {"queued": len(self.inflight), "running": self.running}

    def _dispatch(self):
        while True:
            with self.cv:
                while not self.heap or self.running >= self.workers or self.pool is None:
                    self.cv.wait(0.5)
                pri, _, tdir, z, x, y, out, gen = heapq.heappop(self.heap)
                f = self.inflight.get(out)
                if f is None or f.running() or f.done():
                    continue  # duplicate entry of a job already started
                if gen is not None and gen != self.bg_generation:
                    # stale background job from a previously opened world
                    del self.inflight[out]
                    f.cancel()
                    continue
                f.set_running_or_notify_cancel()
                self.running += 1
            pf = self.pool.submit(_render, str(Path(tdir) / "grid.npz"), z, x, y, out)
            pf.add_done_callback(lambda p, out=out, f=f: self._done(p, out, f))

    def _done(self, p, out, f):
        with self.cv:
            self.running -= 1
            self.inflight.pop(out, None)
            self.cv.notify()
        try:
            f.set_result(p.result())
        except Exception as ex:  # noqa: BLE001
            f.set_exception(ex)


SERVICE = TileService()
