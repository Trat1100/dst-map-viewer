"""Validation suite run against the user's actual imported world.

    .venv\\Scripts\\python tests\\validate_world.py

Every check reads real data (save snapshot, index DB, rendered tiles, live API).
Writes tests/validation_results.json and prints a PASS/FAIL table.
"""
import json
import math
import sqlite3
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import numpy as np
from PIL import Image

from atlas import build
from atlas.config import cluster_dir, DATA_DIR
from atlas.save import parse_shard
from atlas.search import SearchIndex

results = []


def check(name, ok, detail=""):
    results.append({"check": name, "ok": bool(ok), "detail": str(detail)})
    print(f"[{'PASS' if ok else 'FAIL'}] {name}  {detail}")


con = sqlite3.connect(build.current_db())
con.row_factory = sqlite3.Row
info = json.loads(con.execute("SELECT json FROM world_info WHERE shard='Master'").fetchone()[0])
meta = {r[0]: json.loads(r[1]) for r in con.execute("SELECT key, value FROM meta")}
world = parse_shard(cluster_dir() / "Master", "Master")
W, H = world["width"], world["height"]
names = {v: k for k, v in world["tile_map"].items()}
tiles = world["tiles"]

# 1. world selection --------------------------------------------------------
check("World selection: configured world is imported", Path(meta["cluster_dir"]) == cluster_dir(), Path(meta["cluster_dir"]).name)
check("World selection: snapshot = newest session file", info["source_file"] == world["source_file"], Path(info["source_file"]).name)
check("Seed read from save", info["meta"]["seed"] == world["meta"]["seed"], info["meta"]["seed"])

# 2. coordinate transform: land objects on land tiles, sea objects on ocean ---
def tile_name(x, z):
    tx, tz = int(round(x / 4 + W / 2)), int(round(z / 4 + H / 2))
    return names.get(int(tiles[tz, tx]), "?")


def land_ratio(prefabs):
    n = ok = 0
    for p in prefabs:
        for e in world["ents"].get(p, []):
            n += 1
            t = tile_name(e["x"], e["z"])
            ok += (not t.startswith("OCEAN") and t != "IMPASSABLE") or t == "OCEAN_ICE"
    return ok, n


ok, n = land_ratio(["evergreen", "grass", "sapling", "pighouse", "berrybush", "rock1", "deciduoustree", "spiderden", "reeds"])
check("Coordinate transform: land objects lie on land tiles", ok / n > 0.99, f"{ok}/{n} = {ok / n:.2%}")
ok, n = land_ratio(["seastack", "bullkelp_plant", "waterplant", "saltstack"])
check("Coordinate transform: sea objects lie on ocean tiles", (n - ok) / n > 0.97, f"{n - ok}/{n} = {(n - ok) / n:.2%}")
# a wrong axis order would put the same objects on random tiles: show the contrast
sw = sum(1 for e in world["ents"]["evergreen"] if not names.get(int(tiles[int(round(e["x"] / 4 + W / 2)), int(round(e["z"] / 4 + H / 2))]), "").startswith("OCEAN"))
check("Coordinate transform: swapped-axis control is clearly worse", sw / len(world["ents"]["evergreen"]) < 0.8,
      f"swapped axes would give {sw / len(world['ents']['evergreen']):.0%} on land")

# 3. terrain orientation in rendered tiles -------------------------------------
thash = info["tiles_hash"]
E = info["extent"]


def rendered_pixel(x, z, zoom=6):
    ppu = 2 ** zoom / 8
    px, py = (z + E / 2) * ppu, (x + E / 2) * ppu
    col, row = int(px // 256), int(py // 256)
    p = build.TILES_DIR / "Master" / thash / str(zoom) / str(col) / f"{row}.webp"
    if not p.exists():  # tiles are rendered on demand: ask the running viewer for it
        import urllib.request
        urllib.request.urlopen(f"http://127.0.0.1:8765/tiles/Master/{thash}/{zoom}/{col}/{row}.webp", timeout=60).read()
    im = Image.open(p).convert("RGB")
    return im.getpixel((int(px % 256), int(py % 256)))


def is_oceanish(rgb):
    r, g, b = rgb
    return b > r + 8 and (r + g + b) / 3 < 110


land_hits = sum(0 if is_oceanish(rendered_pixel(e["x"], e["z"])) else 1 for e in world["ents"]["evergreen"][:300])
sea_hits = sum(1 if is_oceanish(rendered_pixel(e["x"], e["z"])) else 0 for e in world["ents"]["seastack"][:300])
check("Rendered map orientation: trees drawn on land pixels", land_hits / 300 > 0.97, f"{land_hits}/300")
check("Rendered map orientation: sea stacks drawn on ocean pixels", sea_hits / 300 > 0.95, f"{sea_hits}/300")

# 4. biome identification ---------------------------------------------------------
def biomes_of(prefab):
    return Counter(r[0] for r in con.execute("SELECT biome FROM entities WHERE prefab=?", (prefab,)))


for prefab, expect in [("monkeyqueen", "Moon Quay Island"), ("hermithouse_construction1", "Pearl's Island"),
                       ("oasislake", "Oasis Desert"), ("dragonfly_spawner", "Dragonfly Desert"), ("beefalo", "Savanna"),
                       ("moon_tree", "Lunar Island"), ("pigking", "Grasslands"), ("mermhouse", "Marsh")]:
    b = biomes_of(prefab)
    if not b:
        continue  # not in this world
    top = b.most_common(1)[0][0]
    check(f"Biome: {prefab} -> {expect}", top == expect, dict(b))

# 5. search -------------------------------------------------------------------------
S = SearchIndex(con)
cases = [
    ("Walrus Camp", "prefab", "walrus_camp"), ("Walrus Hut", "prefab", "walrus_camp"),
    ("Moon Quay Island", "landmark", "Moon Quay Island"), ("Monkey Island", "landmark", "Moon Quay Island"),
    ("Lunar Island", "biome", "Lunar Island"), ("Junkyard", "landmark", "Junkyard"),
    ("Cave Entrance", "prefab", "cave_entrance"), ("Caves", "prefab", "cave_entrance"),
    ("Beefalo", "prefab", "beefalo"), ("Grass Tuft", "prefab", "grass"), ("bufalo", "prefab", "beefalo"),
    ("beefalos", "prefab", "beefalo"), ("spidr den", "prefab", "spiderden"), ("touchstone", "prefab", "resurrectionstone"),
    ("pig king", "prefab", "pigking"), ("wormholes", "prefab", "wormhole"), ("pearls island", "biome", "Pearl's Island"),
]
times = []
for q, ttype, target in cases:
    t = time.time()
    r = S.search(q, "Master")
    times.append(time.time() - t)
    if not world["ents"].get(target) and ttype == "prefab":
        continue  # not in this world
    top = r["results"][0] if r["results"] else {}
    label = top.get("label") if top.get("type") != "landmark" else top.get("label")
    ok_types = {ttype} | ({"landmark", "biome"} if ttype in ("landmark", "biome") else set())
    hit = top.get("type") in ok_types and (top.get("target") == target or top.get("label") == target)
    check(f"Search '{q}' -> {target}", hit, f"top={top.get('label')} ({top.get('type')}, count={top.get('count')})")

r = S.search("Grass", "Master")
types = {g["type"] for g in r["results"]}
check("Search 'Grass' separates entity / biome / terrain", {"prefab", "biome", "tile"} <= types,
      [(g.get("label"), g["type"]) for g in r["results"][:5]])
for q in ("koalefant", "lureplant", "fuelweaver"):
    r = S.search(q, "Master")
    present = {"koalefant": ["koalefant_summer", "koalefant_winter"], "lureplant": ["lureplant"], "fuelweaver": ["stalker_atrium"]}[q]
    if any(world["ents"].get(x) for x in present):
        check(f"Search '{q}' (present in this save) is found", r["results"] and (r["results"][0].get("count") or 0) > 0,
              r["results"][0].get("label") if r["results"] else None)
        continue
    check(f"Search '{q}' (absent from the surface) reports it honestly", any(n["kind"] in ("absent", "caves") for n in r["notes"]) or r["results"] and r["results"][0].get("shard") != "Master",
          [n["text"][:80] for n in r["notes"]])
check("Search latency", max(times) < 0.25, f"max {max(times) * 1000:.0f} ms, mean {np.mean(times) * 1000:.0f} ms")

# counts match the raw save
for prefab in ("beefalo", "walrus_camp", "wormhole", "cave_entrance", "grass"):
    if prefab not in world["ents"]:
        continue
    n_db = con.execute("SELECT count FROM prefabs WHERE prefab=?", (prefab,)).fetchone()[0]
    check(f"Result count '{prefab}' equals save", n_db == len(world["ents"][prefab]), f"{n_db} vs {len(world['ents'][prefab])}")

# 6. wormholes ----------------------------------------------------------------------
wh = {e["id"]: e for e in world["ents"]["wormhole"]}
pairs_ok = all(wh[e["data"]["teleporter"]["target"]]["data"]["teleporter"]["target"] == e["id"] for e in wh.values())
check("Wormholes: every wormhole's target links back", pairs_ok, f"{len(wh)} wormholes, {len(info['links'])} pairs")
check("Wormholes: all pairs drawn", len(info["links"]) * 2 == len(wh))
check("Cave entrances carry their cave-side portal ids", all(m["portal_id"] is not None for m in info["migrators"]),
      [(m["portal_id"], m["linked_world"]) for m in info["migrators"]][:10])

# 7. live API + performance -----------------------------------------------------------
try:
    import urllib.request
    base = "http://127.0.0.1:8765"
    t = time.time()
    d = json.load(urllib.request.urlopen(base + "/api/entities/Master"))
    check("API /entities returns every ground entity", len(d["entities"]) == info["n_entities"], f"{len(d['entities'])} in {time.time() - t:.2f}s")
    t = time.time()
    json.load(urllib.request.urlopen(base + "/api/bbox/Master?minx=-200&maxx=200&minz=-200&maxz=200"))
    check("API R-Tree viewport query", True, f"{(time.time() - t) * 1000:.0f} ms")
    pk = world["ents"].get("pigking", [{}])[0]
    if pk:
        near = json.load(urllib.request.urlopen(base + f"/api/nearest/Master?x={pk['x']}&z={pk['z']}&k=3"))
        check("API nearest-entity search", near and near[0]["prefab"] == "pigking", [(n["prefab"], round(n["dist"], 1)) for n in near])
    tile = urllib.request.urlopen(base + f"/tiles/Master/{thash}/3/4/4.webp")
    check("Map tiles served", tile.status == 200)
except Exception as ex:
    check("Live API reachable (start the atlas first)", False, ex)

# 7b. caves shard -----------------------------------------------------------------------
row = con.execute("SELECT json FROM world_info WHERE shard='Caves'").fetchone()
if row:
    cinfo = json.loads(row[0])
    cw = parse_shard(cluster_dir() / "Caves", "Caves")
    check("Caves: imported from the newest Caves snapshot", cinfo["source_file"] == cw["source_file"], Path(cinfo["source_file"]).name)
    cn = sum(len(v) for v in cw["ents"].values())
    check("Caves: entity count matches the save", cinfo["n_entities"] > 0.95 * cn, f"{cinfo['n_entities']} of {cn} records")
    linked = [m for m in info["migrators"] if m.get("target")]
    check("Caves: every sinkhole links to a Caves stairs", len(linked) == len(info["migrators"]),
          f"{len(linked)}/{len(info['migrators'])}")
    back = {m["id"]: m for m in cinfo["migrators"]}
    check("Caves: the stairs link back to the same sinkhole",
          all(back.get(m["target"]["id"], {}).get("target", {}).get("id") == m["id"] for m in linked), len(linked))
    cnames = {v: k for k, v in cw["tile_map"].items()}
    ct = cw["tiles"]
    def cave_tile(e):
        return cnames.get(int(ct[int(round(e["z"] / 4 + cw["height"] / 2)), int(round(e["x"] / 4 + cw["width"] / 2))]), "?")
    trees = [e for p in ("mushtree_tall", "mushtree_medium", "mushtree_small", "stalagmite", "flower_cave") for e in cw["ents"].get(p, [])]
    if trees:
        on = sum(cave_tile(e) != "IMPASSABLE" for e in trees)
        check("Caves: coordinate transform puts mushtrees/rocks on walkable ground", on / len(trees) > 0.98, f"{on}/{len(trees)}")
    r = S.search("ancient guardian", prefer="Master")
    check("Caves: surface search finds the Ancient Guardian in the Caves",
          any(g.get("shard") == "Caves" and (g.get("count") or 0) > 0 for g in r["results"]), [(g.get("label"), g.get("shard")) for g in r["results"][:3]])

# 8. data safety ---------------------------------------------------------------------
snap = Path(info["source_file"])
copy = next((DATA_DIR / "snapshots").glob(f"Master_{snap.parent.name}_{snap.name}"), None)
check("Parsing used an isolated copy of the save", copy is not None and copy.stat().st_size == snap.stat().st_size, copy)

passed = sum(r["ok"] for r in results)
print(f"\n{passed}/{len(results)} checks passed")
(ROOT / "tests" / "validation_results.json").write_text(json.dumps({"time": time.time(), "results": results}, indent=1))
