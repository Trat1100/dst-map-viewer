"""World import pipeline: save snapshot -> analysed world -> SQLite index + map tiles.

Run:  python -m atlas.build            (import / refresh the configured cluster)
      python -m atlas.build --force    (re-render tiles even if terrain is unchanged)
"""
import argparse
import hashlib
import json
import math
import os
import re
import shutil
import sqlite3
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy import ndimage

from . import catalog, wiki
from .config import DATA_DIR, ROOT, cluster_dir, game_version
from .save import parse_shard

DB_POINTER = DATA_DIR / "current_db.txt"


def current_db():
    """Path of the live index database (versioned files avoid Windows file locks
    while the web server has the previous one open)."""
    if DB_POINTER.exists():
        p = DATA_DIR / DB_POINTER.read_text().strip()
        if p.exists():
            return p
    return None
TILES_DIR = DATA_DIR / "tiles"
STATUS_FILE = DATA_DIR / "import_status.json"



def log(*a):
    print(*a, flush=True)


def load_gamedb():
    p = DATA_DIR / "gamedb.json"
    if not p.exists():
        from . import gamedata
        return gamedata.build()
    return json.loads(p.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
def tile_index(x, z, W, H):
    return int(round(x / 4 + W / 2)), int(round(z / 4 + H / 2))


def analyse_biomes(world):
    W, H = world["width"], world["height"]
    tiles = world["tiles"]
    names = {v: k for k, v in world["tile_map"].items()}
    nodeids = world["nodeids"]
    nodes = world["nodes"]
    caves = world.get("map_prefab") == "cave"
    tile_biome = {**catalog.TILE_BIOME, **catalog.CAVE_TILE_BIOME} if caves else catalog.TILE_BIOME
    uniq = np.unique(tiles)
    lut_name = {int(t): names.get(int(t), "IMPASSABLE") for t in uniq}
    is_ocean = np.isin(tiles, [t for t, n in lut_name.items() if n.startswith("OCEAN") and n != "OCEAN_ICE"])
    is_void = np.isin(tiles, [t for t, n in lut_name.items() if n in ("IMPASSABLE", "FAKE_GROUND")])
    is_land = ~is_ocean & ~is_void

    # node biome from room name or the node's dominant land tile
    node_biome = {}
    if nodeids is not None:
        idx = nodeids.astype(np.int64) - 1
        for i, n in enumerate(nodes):
            mask = (idx == i) & is_land
            dom = None
            if mask.any():
                vals, cnt = np.unique(tiles[mask], return_counts=True)
                dom = lut_name[int(vals[np.argmax(cnt)])]
            n["dominant_tile"] = dom
            if not dom:
                n["biome"] = None
            elif caves:
                n["biome"] = catalog.biome_for_cave_node(n["id"], dom)
            else:
                n["biome"] = catalog.biome_for_node(n["id"], dom)
            node_biome[i] = n["biome"]

    biome_names = []
    biome_id = {}

    def bid(name):
        if name not in biome_id:
            biome_id[name] = len(biome_names)
            biome_names.append(name)
        return biome_id[name]

    braster = np.full((H, W), -1, np.int32)
    tile_biome_cache = {t: tile_biome.get(n) for t, n in lut_name.items()}
    for t in uniq:
        t = int(t)
        m = tiles == t
        b = tile_biome_cache.get(t)
        if lut_name[t].startswith("OCEAN") and lut_name[t] != "OCEAN_ICE" or lut_name[t] in ("IMPASSABLE",):
            braster[m] = bid(b or lut_name[t].title())
    if nodeids is not None:
        idx = nodeids.astype(np.int64) - 1
        for i, b in node_biome.items():
            if b:
                braster[(idx == i) & is_land] = bid(b)
    # land tiles with no node biome: use their tile type
    rest = is_land & (braster < 0)
    for t in np.unique(tiles[rest]):
        b = tile_biome_cache.get(int(t)) or lut_name[int(t)].title()
        braster[rest & (tiles == t)] = bid(b)
    return braster, biome_names, is_land, is_ocean, lut_name


def biome_regions(braster, biome_names, W, H):
    regions = []
    rid = np.full(braster.shape, -1, np.int32)
    for b, name in enumerate(biome_names):
        lab, n = ndimage.label(braster == b)
        if n == 0:
            continue
        flat = lab.ravel()
        sizes = np.bincount(flat, minlength=n + 1)[1:]
        rows_i, cols_i = np.indices(lab.shape)
        cz_ = np.bincount(flat, rows_i.ravel(), minlength=n + 1)[1:] / np.maximum(sizes, 1)
        cx_ = np.bincount(flat, cols_i.ravel(), minlength=n + 1)[1:] / np.maximum(sizes, 1)
        coms = list(zip(cz_, cx_))
        objs = ndimage.find_objects(lab)
        for k in range(n):
            size = int(sizes[k])
            sl = objs[k]
            r = {"id": len(regions), "biome": name, "tiles": size,
                 "cx": float((coms[k][1] - W / 2) * 4), "cz": float((coms[k][0] - H / 2) * 4),
                 "minx": float((sl[1].start - W / 2) * 4 - 2), "maxx": float((sl[1].stop - 1 - W / 2) * 4 + 2),
                 "minz": float((sl[0].start - H / 2) * 4 - 2), "maxz": float((sl[0].stop - 1 - H / 2) * 4 + 2)}
            # place the label on a tile that is actually inside the region
            ys, xs = np.nonzero(lab[sl] == k + 1)  # noqa: E501
            if len(ys):
                j = np.argmin((ys + sl[0].start - coms[k][0]) ** 2 + (xs + sl[1].start - coms[k][1]) ** 2)
                r["lx"] = float((xs[j] + sl[1].start - W / 2) * 4)
                r["lz"] = float((ys[j] + sl[0].start - H / 2) * 4)
            sub = rid[sl]
            sub[lab[sl] == k + 1] = r["id"]
            regions.append(r)
    return regions, rid


def boundary_segments(braster, is_ocean, W, H):
    """Edges between tiles of different biome (ignoring ocean/ocean edges), merged into runs.
    Output segments in world coordinates [x1, z1, x2, z2]."""
    segs = []
    # vertical edges: between (z, x) and (z, x+1)  -> line at x = (x+0.5) in tile space
    diff = (braster[:, :-1] != braster[:, 1:]) & ~(is_ocean[:, :-1] & is_ocean[:, 1:])
    for x in range(W - 1):
        col = diff[:, x]
        z = 0
        while z < H:
            if col[z]:
                z0 = z
                while z < H and col[z]:
                    z += 1
                wx = (x + 0.5 - W / 2) * 4
                segs.append([wx, (z0 - 0.5 - H / 2) * 4, wx, (z - 0.5 - H / 2) * 4])
            else:
                z += 1
    diff = (braster[:-1, :] != braster[1:, :]) & ~(is_ocean[:-1, :] & is_ocean[1:, :])
    for zz in range(H - 1):
        row = diff[zz, :]
        x = 0
        while x < W:
            if row[x]:
                x0 = x
                while x < W and row[x]:
                    x += 1
                wz = (zz + 0.5 - H / 2) * 4
                segs.append([(x0 - 0.5 - W / 2) * 4, wz, (x - 0.5 - W / 2) * 4, wz])
            else:
                x += 1
    return segs


# ---------------------------------------------------------------------------
SKIP_PROPS = {"inventory"}


def clean_props(d, depth=0):
    """Keep saved component data readable and small."""
    if d is None:
        return None
    if isinstance(d, dict):
        out = {}
        for k, v in d.items():
            if depth == 0 and k in SKIP_PROPS and not v.get("items"):
                continue
            cv = clean_props(v, depth + 1)
            if cv in (None, {}, []):
                continue
            out[k] = cv
        return out
    if isinstance(d, list):
        return [clean_props(v, depth + 1) for v in d[:50]]
    if isinstance(d, float):
        return round(d, 3)
    return d


def container_items(data):
    """Yield (prefab, stack, data) for items saved inside a container/inventory."""
    if not isinstance(data, dict):
        return
    for comp in ("container", "inventory", "unwrappable"):
        c = data.get(comp)
        if not isinstance(c, dict):
            continue
        items = c.get("items")
        if isinstance(items, dict):
            items = list(items.values())
        if isinstance(items, list):
            for it in items:
                if isinstance(it, dict) and it.get("prefab"):
                    st = (it.get("data") or {}).get("stackable", {}).get("stack", 1) if isinstance(it.get("data"), dict) else 1
                    yield it["prefab"], st, it.get("data")
        eq = c.get("equip")
        if isinstance(eq, dict):
            for it in eq.values():
                if isinstance(it, dict) and it.get("prefab"):
                    yield it["prefab"], 1, it.get("data")


def norm(s):
    s = s.lower().replace("'", "").replace("’", "")
    s = re.sub(r"[^a-z0-9/]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def singular(s):
    out = []
    for w in s.split():
        if len(w) > 4 and w.endswith("ies"):
            w = w[:-3] + "y"
        elif len(w) > 4 and re.search(r"(ches|shes|sses|xes)$", w):
            w = w[:-2]
        elif len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        out.append(w)
    return " ".join(out)


# ---------------------------------------------------------------------------
def build_shard(world, gamedb, cur, shard, wiki_info):
    W, H = world["width"], world["height"]
    P = gamedb["prefabs"]
    t0 = time.time()
    braster, biome_names, is_land, is_ocean, lut_name = analyse_biomes(world)
    regions, rid = biome_regions(braster, biome_names, W, H)
    segs = boundary_segments(braster, is_ocean, W, H)
    log(f"  biomes: {len(biome_names)} kinds, {len(regions)} regions, {len(segs)} boundary segments")

    def where(x, z):
        tx, tz = tile_index(x, z, W, H)
        if 0 <= tx < W and 0 <= tz < H:
            return int(braster[tz, tx]), int(rid[tz, tx]), bool(is_ocean[tz, tx]), lut_name.get(int(world["tiles"][tz, tx]))
        return -1, -1, True, None

    # --- entities -----------------------------------------------------------
    uid_to_row = {}
    rows = []
    contents = []
    prefab_counts = Counter()
    for prefab, lst in world["ents"].items():
        info = P.get(prefab)
        for e in lst:
            b, r, oc, tname = where(e["x"], e["z"])
            cat = catalog.classify(prefab, info, oc)
            data = e.get("data")
            props = clean_props(data) or {}
            items = list(container_items(data))
            row = {"shard": shard, "prefab": prefab, "uid": e.get("id"), "x": e["x"], "z": e["z"],
                   "category": cat, "biome": biome_names[b] if b >= 0 else None, "region": r,
                   "ocean": int(oc), "tile": tname, "skin": e.get("skin"),
                   "props": props, "n_items": len(items)}
            rows.append(row)
            prefab_counts[prefab] += 1
            if items:
                contents.append((len(rows) - 1, items))
    # players (last saved positions)
    for p in world["players"]:
        b, r, oc, tname = where(p["x"], p["z"])
        items = list(container_items({"inventory": p.get("inventory") or {}}))
        rows.append({"shard": shard, "prefab": p.get("prefab") or "player", "uid": None, "x": p["x"], "z": p["z"],
                     "category": "player", "biome": biome_names[b] if b >= 0 else None, "region": r,
                     "ocean": int(oc), "tile": tname, "skin": None,
                     "props": {"player_save_folder": p["userid_folder"],
                               "saved_at": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(p["saved"]))},
                     "n_items": len(items)})
        prefab_counts["__player__" + (p.get("prefab") or "player")] += 1
        if items:
            contents.append((len(rows) - 1, items))

    base_id = cur.execute("SELECT COALESCE(MAX(id),0) FROM entities").fetchone()[0]
    for i, r in enumerate(rows):
        r["id"] = base_id + i + 1
        if r["uid"] is not None:
            uid_to_row[r["uid"]] = r["id"]
    cur.executemany(
        "INSERT INTO entities(id,shard,prefab,uid,x,z,category,biome,region,ocean,tile,skin,props,n_items,container) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
        [(r["id"], shard, r["prefab"], r["uid"], r["x"], r["z"], r["category"], r["biome"], r["region"], r["ocean"],
          r["tile"], r["skin"], json.dumps(r["props"], separators=(",", ":"))[:20000], r["n_items"]) for r in rows])
    cur.executemany("INSERT INTO ents_rtree(id,minx,maxx,minz,maxz) VALUES(?,?,?,?,?)",
                    [(r["id"], r["x"], r["x"], r["z"], r["z"]) for r in rows])
    # stored items (inside containers / player inventories) — not ground entities
    stored = []
    for ridx, items in contents:
        parent = rows[ridx]
        for pf, st, d in items:
            stored.append((shard, pf, parent["id"], st, json.dumps(clean_props(d) or {}, separators=(",", ":"))[:4000]))
    cur.executemany("INSERT INTO stored_items(shard,prefab,container,stack,props) VALUES(?,?,?,?,?)", stored)

    # --- links: wormholes, cave entrances --------------------------------------
    links = []
    for r in rows:
        tp = r["props"].get("teleporter") if isinstance(r["props"], dict) else None
        if tp and tp.get("target") in uid_to_row:
            a, b2 = r["id"], uid_to_row[tp["target"]]
            if a < b2:
                tgt = next(rr for rr in rows if rr["id"] == b2)
                links.append({"kind": "wormhole", "a": a, "b": b2, "ax": r["x"], "az": r["z"], "bx": tgt["x"], "bz": tgt["z"]})
    migrators = []
    for r in rows:
        wm = r["props"].get("worldmigrator") if isinstance(r["props"], dict) else None
        if wm:
            migrators.append({"id": r["id"], "prefab": r["prefab"], "x": r["x"], "z": r["z"], "portal_id": wm.get("id"),
                              "received": wm.get("receivedPortal"), "linked_world": wm.get("linkedWorld")})

    # --- landmarks (derived locations) -----------------------------------------
    landmarks = []
    by_prefab = defaultdict(list)
    for r in rows:
        by_prefab[r["prefab"]].append(r)

    def add_landmark(name, kind, pts, aliases, prefabs=(), radius=None):
        if not pts:
            return
        xs = [p[0] for p in pts]
        zs = [p[1] for p in pts]
        cx, cz = sum(xs) / len(xs), sum(zs) / len(zs)
        rad = radius or max(20.0, max(math.hypot(x - cx, z - cz) for x, z in pts))
        landmarks.append({"name": name, "kind": kind, "x": cx, "z": cz, "radius": rad,
                          "aliases": aliases, "prefabs": list(prefabs), "count": len(pts)})

    junk = [(r["x"], r["z"]) for p in ("junk_pile_big", "junk_pile", "fence_junk") for r in by_prefab.get(p, [])]
    add_landmark("Junkyard", "setpiece", junk, ["junk yard", "junkyard", "wagstaff junkyard", "scrap yard", "junk"],
                 ["junk_pile_big", "junk_pile", "fence_junk"])
    # whole-island landmarks from biome regions
    caves = world.get("map_prefab") == "cave"
    region_landmarks = catalog.CAVE_REGION_LANDMARKS if caves else (
        "Lunar Island", "Moon Quay Island", "Pearl's Island", "Great Whirlpool Island", "Oasis Desert", "Dragonfly Desert")
    for biome in region_landmarks:
        regs = [r for r in regions if r["biome"] == biome]
        if regs:
            tot = sum(r["tiles"] for r in regs)
            cx = sum(r["cx"] * r["tiles"] for r in regs) / tot
            cz = sum(r["cz"] * r["tiles"] for r in regs) / tot
            ext = max(max(abs(r["maxx"] - cx), abs(r["minx"] - cx), abs(r["maxz"] - cz), abs(r["minz"] - cz)) for r in regs)
            landmarks.append({"name": biome, "kind": "island" if "Island" in biome else "biome", "x": cx, "z": cz,
                              "radius": ext, "aliases": catalog.BIOME_ALIASES.get(biome, []), "prefabs": [],
                              "count": len(regs), "region_ids": [r["id"] for r in regs]})
    # notable set-piece rooms from topology
    ROOMS = {"PigKingdom": "Pig King's Village", "WalrusHut_Grassy": "Walrus Camp clearing",
             "DragonflyArena": "Dragonfly Arena", "Graveyard": "Graveyard", "MoonbaseOne": "Moon Stone clearing",
             "LightningBluffOasis": "Oasis", "LightningBluffAntlion": "Antlion arena", "BeeQueenBee": "Bee Queen hive clearing",
             "CritterDen": "Rock Den (critter) clearing", "MandrakeHome": "Mandrake field", "SpiderVillage": "Spider village",
             "Pondopolis": "Pond field (Pondopolis)", "Waspnests": "Killer bee nests", "PigVillage": "Pig village",
             "BeefalowPlain": "Beefalo plains", "MagicalDeciduous": "Magical Deciduous forest (Glommer)",
             "MoonIsland_Baths": "Lunar Island hot springs", "START": "World start (Florid Postern)",
             "MoonIsland_Mine": "Lunar Island mine", "MoonIsland_Forest": "Lunar Island forest",
             "MoonIsland_Beach": "Lunar Island beach", "BuzzardyBadlands": "Buzzard badlands",
             "HoundyBadlands": "Hound mound badlands", "ForestMole": "Moleworm forest", "DeepDeciduous": "Deep Deciduous forest"}
    if caves:
        ROOMS = catalog.CAVE_ROOMS
    for n in world["nodes"]:
        room = n["id"].split(":")[-1]
        if room in ROOMS and n.get("cent"):
            landmarks.append({"name": ROOMS[room], "kind": "setpiece", "x": float(n["cent"][0]), "z": float(n["cent"][1]),
                              "radius": max(30.0, math.sqrt(max(n.get("area") or 900, 1)) * 2), "aliases": [room.lower()],
                              "prefabs": [], "count": 1, "node": n["id"]})
    # merge landmarks that share a name (e.g. several Lunar Island mine rooms)
    merged = {}
    for lm in landmarks:
        m = merged.get(lm["name"])
        if not m:
            merged[lm["name"]] = {**lm, "points": [[lm["x"], lm["z"]]]}
        else:
            m["points"].append([lm["x"], lm["z"]])
            m["count"] += lm["count"]
    landmarks = []
    for m in merged.values():
        pts = m["points"]
        if len(pts) > 1:
            cx = sum(p[0] for p in pts) / len(pts)
            cz = sum(p[1] for p in pts) / len(pts)
            m["radius"] = max(m["radius"], max(math.hypot(p[0] - cx, p[1] - cz) for p in pts) + m["radius"] * 0.5)
            m["x"], m["z"] = cx, cz
        landmarks.append(m)
    for lm in landmarks:
        b, r, oc, _ = where(lm["x"], lm["z"])
        lm["biome"] = biome_names[b] if b >= 0 else None

    # --- prefab table ------------------------------------------------------------
    prefab_rows = {}
    for r in rows:
        pf = r["prefab"]
        if pf in prefab_rows:
            prefab_rows[pf]["count"] += 1
            prefab_rows[pf]["cats"][r["category"]] += 1
            continue
        info = P.get(pf) or {}
        name = (catalog.NAME_OVERRIDES.get(pf) or info.get("name") or catalog.derived_name(pf, P)
                or pf.replace("_", " ").title())
        if pf.endswith("_ruinsrespawner_inst") and pf not in catalog.NAME_OVERRIDES:
            name = f"{name} respawn point (Ruins reset)"
        if pf.startswith("dug_"):
            name += " (dug up, item)"
        if r["category"] == "player":
            name = f"Player: {info.get('name') or pf}"
        wt = catalog.wiki_title_guess(pf, info.get("name") or name)
        wi = wiki_info.get(wt) if wt else None
        prefab_rows[pf] = {"prefab": pf, "name": name,
                           "icon": catalog.ICONS.get(pf) or info.get("icon") or info.get("inv_icon"),
                           "count": 1, "cats": Counter([r["category"]]), "modded": int(pf not in P),
                           "wiki": wiki.url(wi["page"]) if wi and wi.get("page") else None,
                           "wiki_aliases": wi["aliases"] if wi else []}
    for pf, pr in prefab_rows.items():
        pr["category"] = pr["cats"].most_common(1)[0][0]
    cur.executemany("INSERT INTO prefabs(shard,prefab,name,category,icon,count,modded,wiki) VALUES(?,?,?,?,?,?,?,?)",
                    [(shard, p["prefab"], p["name"], p["category"], p["icon"], p["count"], p["modded"], p["wiki"])
                     for p in prefab_rows.values()])
    stored_counts = Counter(s[1] for s in stored)

    # --- search terms --------------------------------------------------------------
    terms = []

    def add_term(term, ttype, target, weight):
        n = norm(term)
        if not n:
            return
        terms.append((shard, term, n, singular(n), ttype, target, weight))

    for pf, pr in prefab_rows.items():
        add_term(pr["name"], "prefab", pf, 1.0)
        add_term(pf, "prefab", pf, 0.95)
        add_term(pf.replace("_", " "), "prefab", pf, 0.9)
        for a in catalog.ALIASES.get(pf, []):
            add_term(a, "prefab", pf, 0.85)
        for a in pr["wiki_aliases"][:20]:
            add_term(a, "prefab", pf, 0.8)
        add_term(catalog.CATEGORIES.get(pr["category"], pr["category"]), "prefab", pf, 0.4)
    for pf in stored_counts:
        info = P.get(pf) or {}
        add_term(info.get("name") or pf, "stored", pf, 0.9)
        add_term(pf, "stored", pf, 0.85)
    for b in set(r["biome"] for r in regions):
        add_term(b, "biome", b, 0.97)
        for a in catalog.BIOME_ALIASES.get(b, []):
            add_term(a, "biome", b, 0.9)
    for i, lm in enumerate(landmarks):
        add_term(lm["name"], "landmark", str(i), 1.0)
        for a in lm["aliases"]:
            add_term(a, "landmark", str(i), 0.95 if lm["kind"] in ("island", "biome", "setpiece") else 0.85)
    for tname in set(lut_name.values()):
        gd = gamedb["tiles"].get(tname, {})
        add_term((gd.get("ground_name") or tname.title()) + " turf", "tile", tname, 0.6)
        add_term(tname.replace("_", " ").lower(), "tile", tname, 0.5)
    for key, label in catalog.CATEGORIES.items():
        add_term(label, "category", key, 0.7)
        add_term(key.replace("_", " "), "category", key, 0.7)
    cur.executemany("INSERT INTO terms(shard,term,norm,sing,ttype,target,weight) VALUES(?,?,?,?,?,?,?)", terms)

    # --- tile statistics -------------------------------------------------------------
    tcounts = Counter()
    vals, cnts = np.unique(world["tiles"], return_counts=True)
    for v, c in zip(vals, cnts):
        tcounts[lut_name.get(int(v), str(v))] = int(c)

    clock = world["world_network"].get("clock", {})
    seasons = world["world_network"].get("seasons", {})
    info = {
        "shard": shard, "width": W, "height": H, "map_prefab": world["map_prefab"], "meta": world["meta"],
        "day": (clock.get("cycles") or 0) + 1, "cycles": clock.get("cycles"), "phase": clock.get("phase"),
        "season": seasons.get("season"), "elapsed_days_in_season": seasons.get("elapseddaysinseason"),
        "remaining_days_in_season": seasons.get("remainingdaysinseason"), "moon_phase_cycle": clock.get("mooomphasecycle"),
        "source_file": world["source_file"], "source_mtime": world["source_mtime"], "sha1": world["sha1"],
        "biomes": biome_names, "regions": regions, "boundaries": segs, "landmarks": landmarks, "links": links,
        "migrators": migrators, "tile_counts": tcounts,
        "tile_names": {k: (gamedb["tiles"].get(k) or {}).get("ground_name", k) for k in tcounts},
        "overrides": world["overrides"], "n_entities": len(rows), "n_stored": len(stored),
        "players": [{"prefab": p.get("prefab"), "x": p["x"], "z": p["z"],
                     "saved": p["saved"]} for p in world["players"]],
        "bosses": boss_status(prefab_counts, by_prefab, P, shard),
    }
    log(f"  entities: {len(rows)} ground/player records, {len(stored)} stored items, {len(prefab_rows)} prefab types, "
        f"{len(links)} wormhole pairs, {len(landmarks)} landmarks ({time.time()-t0:.1f}s)")
    return info


def boss_status(counts, by_prefab, P, shard="Master"):
    out = []
    for b in catalog.BOSSES:
        if b.get("shard") != shard and not any(counts.get(p) for p in b["entities"] + b["spawners"]):
            # belongs to the other shard; resolved after all shards are analysed (link_shards)
            out.append({**b, "present": [], "spawner_found": [], "status": "other_shard"})
            continue
        present = [{"prefab": p, "count": counts[p], "ids": [r["id"] for r in by_prefab.get(p, [])][:50]}
                   for p in b["entities"] if counts.get(p)]
        spawners = [{"prefab": p, "count": counts[p], "ids": [r["id"] for r in by_prefab.get(p, [])][:50]}
                    for p in b["spawners"] if counts.get(p)]
        if present:
            status = "present"
        elif spawners:
            status = "spawner"
        else:
            status = "absent"
        out.append({**b, "present": present, "spawner_found": spawners, "status": status})
    return out


SCHEMA = """
CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE entities(id INTEGER PRIMARY KEY, shard TEXT, prefab TEXT, uid INTEGER, x REAL, z REAL, category TEXT,
  biome TEXT, region INTEGER, ocean INTEGER, tile TEXT, skin TEXT, props TEXT, n_items INTEGER, container INTEGER);
CREATE INDEX ent_prefab ON entities(shard, prefab);
CREATE INDEX ent_cat ON entities(shard, category);
CREATE VIRTUAL TABLE ents_rtree USING rtree(id, minx, maxx, minz, maxz);
CREATE TABLE stored_items(id INTEGER PRIMARY KEY, shard TEXT, prefab TEXT, container INTEGER, stack INTEGER, props TEXT);
CREATE INDEX stored_prefab ON stored_items(shard, prefab);
CREATE TABLE prefabs(shard TEXT, prefab TEXT, name TEXT, category TEXT, icon TEXT, count INTEGER, modded INTEGER, wiki TEXT,
  PRIMARY KEY(shard, prefab));
CREATE TABLE game_prefabs(prefab TEXT PRIMARY KEY, name TEXT, icon TEXT);
CREATE TABLE terms(id INTEGER PRIMARY KEY, shard TEXT, term TEXT, norm TEXT, sing TEXT, ttype TEXT, target TEXT, weight REAL);
CREATE VIRTUAL TABLE terms_fts USING fts5(norm, sing, content='terms', content_rowid='id');
CREATE TABLE world_info(shard TEXT PRIMARY KEY, json TEXT);
"""


def detect_shards(cdir: Path):
    """Shard folders of a cluster that hold a saved world (Master/Caves, or any custom
    names used by dedicated servers). The surface (forest) shard comes first."""
    from .save import latest_snapshot
    found = []
    for d in sorted(Path(cdir).iterdir()) if Path(cdir).exists() else []:
        if d.is_dir() and (d / "save" / "session").exists() and latest_snapshot(d):
            found.append(d.name)
    order = {"Master": 0, "Caves": 1}
    return sorted(found, key=lambda n: (order.get(n, 2), n))


def import_cluster(force_tiles=False, shards=None, render=True, cluster=None, prerender=False, wiki_network=False):
    """Index a cluster. Map tiles are rendered on demand by the server (tileservice);
    pass prerender=True to render the whole pyramid now (command line)."""
    from concurrent.futures import ThreadPoolExecutor
    t0 = time.time()
    status = {"state": "running", "started": time.time()}
    write_status(status)
    try:
        gamedb = load_gamedb()
        cdir = Path(cluster) if cluster else cluster_dir()
        shards = shards or detect_shards(cdir)
        if not shards:
            raise FileNotFoundError(f"No saved world found in {cdir} (expected <shard>/save/session/...)")
        log(f"Importing {cdir}  shards: {', '.join(shards)}")
        with ThreadPoolExecutor(len(shards)) as ex:
            parsed = list(ex.map(lambda s: parse_shard(cdir / s, s), shards))
        worlds = dict(zip(shards, parsed))
        log(f"  parsed in {time.time() - t0:.2f}s")
        # wiki page titles for every prefab present (cache only during import; see wiki.enrich)
        titles = set()
        for w in worlds.values():
            for pf in w["ents"]:
                info = gamedb["prefabs"].get(pf) or {}
                t = catalog.wiki_title_guess(pf, info.get("name"))
                if t:
                    titles.add(t)
            for p in w["players"]:
                info = gamedb["prefabs"].get(p.get("prefab")) or {}
                if info.get("name"):
                    titles.add(info["name"])
        wiki_info = wiki.resolve(sorted(titles), network=wiki_network)
        tmp = DATA_DIR / f"atlas_{int(time.time() * 1000)}.db"
        con = sqlite3.connect(tmp)
        cur = con.cursor()
        cur.executescript(SCHEMA)
        cur.executemany("INSERT INTO game_prefabs VALUES(?,?,?)",
                        [(k, v.get("name"), v.get("icon") or v.get("inv_icon")) for k, v in gamedb["prefabs"].items()])
        infos = {}
        for s, w in worlds.items():
            info = build_shard(w, gamedb, cur, s, wiki_info)
            thash = hashlib.sha1(w["tiles"].tobytes() + json.dumps(w["tile_map"], sort_keys=True).encode()).hexdigest()[:16]
            tdir = TILES_DIR / s / thash
            info["tiles_hash"] = thash
            if force_tiles and tdir.exists():
                shutil.rmtree(tdir)
            if not (tdir / "grid.npz").exists():
                from .tileservice import save_grid
                save_grid(w, tdir)
            if render and prerender and not (tdir / "done.json").exists():
                from .render import build_pyramid
                log(f"[{s}] rendering all map tiles -> {tdir}")
                res = build_pyramid(w, gamedb, tdir, max_zoom=6)
                (tdir / "done.json").write_text(json.dumps(res))
            from .render import extent_for
            info["extent"] = extent_for(max(w["width"], w["height"]))
            info["max_native_zoom"] = 6
            info["wiki_titles"] = sorted(titles)
            infos[s] = info
        link_shards(infos)
        for s, info in infos.items():
            cur.execute("INSERT INTO world_info VALUES(?,?)", (s, json.dumps(info, default=_jsonable)))
        cur.execute("INSERT INTO terms_fts(terms_fts) VALUES('rebuild')")
        now = time.time()
        meta = {"imported_at": now, "cluster_dir": str(cdir), "cluster_name": cluster_name(cdir),
                "game_version": game_version(), "shards": list(worlds)}
        cur.executemany("INSERT INTO meta VALUES(?,?)", [(k, json.dumps(v)) for k, v in meta.items()])
        con.commit()
        con.close()
        DB_POINTER.write_text(tmp.name)
        for old in DATA_DIR.glob("atlas_*.db"):
            if old != tmp:
                try:
                    old.unlink()
                except OSError:
                    pass  # still open by the server; removed on a later import
        prune_tiles(keep=20)
        status = {"state": "ok", "finished": now, "duration": now - t0, "cluster_dir": str(cdir),
                  "snapshots": {s: {"file": w["source_file"], "mtime": w["source_mtime"], "sha1": w["sha1"]} for s, w in worlds.items()},
                  "tiles": {s: {"hash": infos[s]["tiles_hash"], "width": worlds[s]["width"]} for s in worlds}}
        write_status(status)
        log(f"Import finished in {now - t0:.2f}s")
        return status
    except Exception as ex:
        import traceback
        traceback.print_exc()
        write_status({"state": "error", "error": str(ex), "finished": time.time(), "previous": read_status().get("finished")})
        raise


def prune_tiles(keep=20):
    """Keep the tile caches of the most recently used worlds only."""
    dirs = [d for sd in TILES_DIR.glob("*") if sd.is_dir() for d in sd.iterdir() if d.is_dir()]
    dirs.sort(key=lambda d: (d / "grid.json").stat().st_mtime if (d / "grid.json").exists() else 0, reverse=True)
    for d in dirs[keep:]:
        shutil.rmtree(d, ignore_errors=True)


SHARD_LABEL = {"Master": "Surface", "Caves": "Caves"}


def link_shards(infos):
    """Pair cave entrances/exits (and the Great Whirlpool) across shards by their saved
    worldmigrator portal id, and resolve bosses that live in the other shard."""
    for s, info in infos.items():
        others = {o: i for o, i in infos.items() if o != s}
        portals = []
        for m in info["migrators"]:
            tgt = None
            for o, oi in others.items():
                for om in oi["migrators"]:
                    if om["portal_id"] is not None and str(om["portal_id"]) == str(m["portal_id"]):
                        tgt = {"shard": o, "id": om["id"], "x": om["x"], "z": om["z"], "prefab": om["prefab"]}
                        break
                if tgt:
                    break
            portals.append({**m, "target": tgt})
        info["migrators"] = portals
        info["shard_label"] = SHARD_LABEL.get(s, s)
        for b in info["bosses"]:
            if b["status"] != "other_shard":
                continue
            found = None
            for o, oi in others.items():
                ob = next((x for x in oi["bosses"] if x["key"] == b["key"]), None)
                if ob and ob["status"] in ("present", "spawner"):
                    found = (o, ob["status"])
            if found:
                b["other_shard"], b["other_status"] = found
            elif b.get("shard") in infos:
                b["status"] = "absent"
                b["other_shard"] = b.get("shard")
            else:
                b["other_shard"] = b.get("shard")


def cluster_name(cdir):
    ini = Path(cdir) / "cluster.ini"
    if ini.exists():
        m = re.search(r"cluster_name\s*=\s*(.*)", ini.read_text(encoding="utf-8", errors="replace"))
        if m:
            return m.group(1).strip()
    return Path(cdir).name


def _jsonable(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, Counter):
        return dict(o)
    return str(o)


def write_status(s):
    prev = read_status()
    if s.get("state") == "running":
        s = {**prev, **s}
    STATUS_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATUS_FILE.write_text(json.dumps(s, indent=1))


def read_status():
    if STATUS_FILE.exists():
        try:
            return json.loads(STATUS_FILE.read_text())
        except Exception:
            return {}
    return {}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="re-render map tiles")
    ap.add_argument("--prerender", action="store_true", help="render every map tile now (otherwise on demand)")
    ap.add_argument("--cluster", help="cluster folder to import (default: config.json / newest world)")
    ap.add_argument("--wiki", action="store_true", help="look up new names on the DST wiki (network)")
    a = ap.parse_args()
    import_cluster(force_tiles=a.force, cluster=a.cluster, prerender=a.prerender, wiki_network=a.wiki)
