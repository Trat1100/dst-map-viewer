"""Export full-world high-resolution PNG maps (8K and/or 16K) into exports/.

    python -m atlas.export            -> 8K and 16K of the surface
    python -m atlas.export --size 8192
"""
import argparse
import json
import time

from .build import load_gamedb, detect_shards
from .config import ROOT, cluster_dir
from .render import export_png
from .save import parse_shard

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--size", type=int, action="append", help="pixel size (default 8192 and 16384)")
    a = ap.parse_args()
    sizes = a.size or [8192, 16384]
    out = ROOT / "exports"
    out.mkdir(exist_ok=True)
    gamedb = load_gamedb()
    for shard in detect_shards(cluster_dir()):
        world = parse_shard(cluster_dir() / shard, shard)
        for s in sizes:
            label = {8192: "8k", 16384: "16k"}.get(s, str(s))
            p = out / f"{shard}_{label}.png"
            t = time.time()
            print(f"[{shard}] exporting {s}x{s} -> {p}")
            export_png(world, gamedb, p, s)
            print(f"  done in {time.time() - t:.0f}s ({p.stat().st_size / 1e6:.0f} MB)")
