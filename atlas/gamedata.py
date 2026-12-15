"""Extract reference data from the installed Don't Starve Together game (read-only).

Produces data/gamedb.json and web icon PNGs:
  * tile definitions (name, ground name, minimap texture, ocean colour, render order)
  * prefab display names from STRINGS.NAMES
  * every prefab defined in scripts/prefabs/*.lua with its tags, components and minimap icon
  * craftable recipes (to flag player-built structures)
  * minimap atlas + inventory image icons exported as PNGs
"""
import json
import os
import re
import zipfile
from pathlib import Path

import lupa

from .ktex import load_tex, read_ktex, parse_atlas_xml, crop_element
from .config import ROOT, GAME_DIR

SCRIPTS = ROOT / "gamedata" / "scripts"
OUT_DB = ROOT / "data" / "gamedb.json"
ICON_DIR = ROOT / "web" / "public" / "icons"
TEX_DIR = ROOT / "data" / "textures"


def ensure_scripts():
    if (SCRIPTS / "tiledefs.lua").exists():
        return
    z = zipfile.ZipFile(GAME_DIR / "data" / "databundles" / "scripts.zip")
    z.extractall(ROOT / "gamedata")


def _sandbox_runtime():
    L = lupa.LuaRuntime(unpack_returned_tuples=True)
    L.execute(
        """
        local function perm() return setmetatable({},{__index=function() return perm() end,
            __call=function() return perm() end, __concat=function() return "" end}) end
        PERM = perm
        """
    )
    return L


def load_tiledefs():
    L = _sandbox_runtime()
    L.execute(
        """
        TILES={}
        local TM=setmetatable({},{__index=function(t,k) return function() end end})
        TM.AddTile=function(name,range,data,ground,mini,turf)
            table.insert(TILES,{name=name,range=range,data=data,ground=ground,mini=mini}) end
        TSB=setmetatable({require=function(n) return TM end, table=table, string=string, math=math,
            pairs=pairs, ipairs=ipairs},
            {__index=function(t,k) if k:match("^WORLD_TILES") then return 0 end;
                return setmetatable({},{__index=function() return 0 end}) end})
        """
    )
    src = (SCRIPTS / "tiledefs.lua").read_text(encoding="utf-8")
    fn = L.eval('function(s) local f,e=load(s,"tiledefs","t",TSB); if not f then error(e) end; return f end')(src)
    fn()
    tiles = {}
    for order, t in enumerate(L.globals().TILES.values()):
        g, m, d = t["ground"], t["mini"], t["data"]
        colors = None
        if g and g["colors"]:
            colors = list(g["colors"]["minimap_color"].values())
        tiles[t["name"]] = {
            "order": order,
            "range": t["range"],
            "ground_name": d["ground_name"] if d else t["name"].title(),
            "noise": g["noise_texture"] if g else None,
            "mini": m["noise_texture"] if m else None,
            "minimap_color": colors,
        }
    return tiles


def load_names():
    L = _sandbox_runtime()
    L.execute(
        """SB=setmetatable({table=table,string=string,math=math,pairs=pairs,ipairs=ipairs,type=type,
        tostring=tostring,next=next,require=function() return PERM() end},{__index=function(t,k) return PERM() end})"""
    )
    src = (SCRIPTS / "strings.lua").read_text(encoding="utf-8")
    fn = L.eval('function(s) local f,e=load(s,"strings","t",SB); if not f then error(e) end; return f end')(src)
    try:
        fn()
    except Exception:
        pass
    names = {}
    for k, v in L.eval("SB").STRINGS["NAMES"].items():
        if isinstance(v, str):
            names[k.lower()] = v
    return names


PREFAB_RE = re.compile(r'Prefab\(\s*"([A-Za-z0-9_]+)"')
PREFAB_RE2 = re.compile(r'Prefab\(\s*\'([A-Za-z0-9_]+)\'')
ICON_RE = re.compile(r'SetIcon\(\s*"([^"]+)"')
TAG_RE = re.compile(r'AddTag\(\s*"([A-Za-z0-9_]+)"')
COMP_RE = re.compile(r'AddComponent\(\s*"([A-Za-z0-9_]+)"')
PLACER_RE = re.compile(r'MakePlacer\(\s*"([A-Za-z0-9_]+)"')


QUOTED_RE = re.compile(r'"([a-z0-9_]{3,})"')


def scan_prefab_files():
    prefabs = {}
    quoted = {}
    for f in sorted((SCRIPTS / "prefabs").glob("*.lua")):
        src = f.read_text(encoding="utf-8", errors="replace")
        for q in set(QUOTED_RE.findall(src)):
            quoted.setdefault(q, []).append(f.stem)
        names = set(PREFAB_RE.findall(src)) | set(PREFAB_RE2.findall(src))
        icons = list(dict.fromkeys(ICON_RE.findall(src)))
        tags = sorted(set(TAG_RE.findall(src)))
        comps = sorted(set(COMP_RE.findall(src)))
        for n in names:
            rec = {"file": f.stem, "file_icons": icons, "tags": tags, "components": comps}
            if n not in prefabs or f.stem == n:
                prefabs[n] = rec
        # files whose name is itself the prefab (loops/generated prefabs)
        if f.stem not in prefabs and not names:
            prefabs.setdefault(f.stem, {"file": f.stem, "file_icons": icons, "tags": tags, "components": comps})
    return prefabs, quoted


def attach_generated(prefabs, quoted, wanted):
    """Prefabs built by helper functions (e.g. tree("evergreen")) have no literal Prefab("x");
    attach them to the most plausible defining file."""
    byfile = {}
    for v in prefabs.values():
        if v.get("file"):
            byfile.setdefault(v["file"], v)
    for name in wanted:
        cur = prefabs.get(name)
        if cur and cur.get("file"):
            continue
        files = quoted.get(name) or []
        if not files:
            continue
        stem = name.split("_")[0]
        best = None
        for f in files:
            if f == name or f.startswith(stem) or stem.startswith(f.rstrip("s")) or name.startswith(f.rstrip("s")):
                best = f
                break
        if best is None and len(files) == 1:
            best = files[0]
        if best and best in byfile:
            src = byfile[best]
            prefabs[name] = {"file": best, "file_icons": src["file_icons"], "tags": src["tags"],
                             "components": src["components"], "generated": True}


RECIPE_RE = re.compile(r'Recipe2?\(\s*"([A-Za-z0-9_]+)"')


def load_recipes():
    out = set()
    for fn in ("recipes.lua", "recipes_filter.lua"):
        p = SCRIPTS / fn
        if p.exists():
            out |= set(RECIPE_RE.findall(p.read_text(encoding="utf-8", errors="replace")))
    return out


def export_icons():
    """Export minimap atlas + inventory icons to web/public/icons/{mm,inv}/<name>.png."""
    (ICON_DIR / "mm").mkdir(parents=True, exist_ok=True)
    (ICON_DIR / "inv").mkdir(parents=True, exist_ok=True)
    mm = {}
    mmdir = GAME_DIR / "data" / "minimap"
    for xml in sorted(mmdir.glob("minimap_data*.xml")):
        tex, els = parse_atlas_xml(xml.read_text(encoding="utf-8"))
        img = load_tex(mmdir / tex)
        for name, uv in els.items():
            key = name[:-4] if name.endswith(".png") else name
            out = ICON_DIR / "mm" / f"{key}.png"
            if not out.exists():
                crop_element(img, uv).save(out)
            mm[key] = f"mm/{key}.png"
    inv = {}
    z = zipfile.ZipFile(GAME_DIR / "data" / "databundles" / "images.zip")
    names = z.namelist()
    for xmlname in sorted(n for n in names if re.match(r"images/inventoryimages\d*\.xml$", n)):
        tex, els = parse_atlas_xml(z.read(xmlname).decode("utf-8"))
        texpath = "images/" + tex
        if texpath not in names:
            continue
        img = read_ktex(z.read(texpath))
        for name, uv in els.items():
            key = name[:-4] if name.endswith(".tex") else name
            out = ICON_DIR / "inv" / f"{key}.png"
            if not out.exists():
                crop_element(img, uv).resize((64, 64)).save(out)
            inv[key] = f"inv/{key}.png"
    return mm, inv


def export_tile_textures(tiles):
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    tdir = GAME_DIR / "data" / "levels" / "textures"
    done = set()
    for t in tiles.values():
        for key in ("mini", "noise"):
            name = t.get(key)
            if not name or name in done:
                continue
            p = tdir / (name + ".tex")
            if p.exists():
                load_tex(p).save(TEX_DIR / (name + ".png"))
                done.add(name)
    return sorted(done)


# Prefabs whose minimap icon is chosen at runtime (variables), verified against the atlas.
ICON_OVERRIDES = {
    "cave_entrance": "cave_closed", "cave_entrance_open": "cave_open", "cave_entrance_ruins": "cave_closed",
    "cave_exit": "cave_open2", "multiplayer_portal": "portal_dst", "multiplayer_portal_moonrock": "portal_dst",
    "hermithouse": "hermitcrab_home", "hermithouse_construction1": "hermitcrab_home",
    "hermithouse_construction2": "hermitcrab_home", "hermithouse_construction3": "hermitcrab_home",
    "pond": "pond", "pond_mos": "pond_mos", "pond_cave": "pond_cave", "oasislake": "oasis",
    "evergreen_sparse": "evergreen_lumpy", "deciduoustree": "tree_leaf", "twiggytree": "twiggy",
    "marsh_tree": "marshtree", "rock1": "rock", "rock2": "rock_gold", "rock_moon": "rock_moon",
    "spiderden": "spiderden", "spiderden_2": "spiderden_2", "spiderden_3": "spiderden_3",
    "walrus_camp": "igloo", "monkeyqueen": "monkey_queen", "monkeyisland_portal": "monkey_island_portal",
    "moon_altar_rock_glass": "moon_altar_glass_rock", "moon_altar_rock_seed": "moon_altar_seed_rock",
    "moon_altar_rock_idol": "moon_altar_idol_rock", "moon_fissure": "moon_altar_glass_rock",
    "beequeenhive": "beequeenhive", "beequeenhivegrown": "beequeenhivegrown", "dragonfly_spawner": "lava_pond",
    "crabking": "crabking", "antlion_spawner": "antlion", "antlion": "antlion", "moonbase": "moonbase",
    "statue_marble": "statue", "statue_marble_muse": "statue", "statue_marble_pawn": "statue_small",
    "sculpture_knightbody": "sculpture_knightbody_full", "sculpture_bishopbody": "sculpture_bishopbody_full",
    "sculpture_rookbody": "sculpture_rookbody_full", "gravestone": "gravestones", "mound": "gravestones",
    "resurrectionstone": "resurrection_stone", "pigtorch": "pigshrine", "sinkhole": "sinkhole",
    "wobster_den": "wobster_den", "moonglass_rock": "rock_moonglass", "lunarrift_portal": "lunarrift_portal",
    "shadowrift_portal": "shadowrift_portal", "hermitcrab": "hermitcrab_home", "messagebottle": "messagebottletreasure_marker",
    "junk_pile": "junk_pile", "junk_pile_big": "junk_pile_big", "wagpunk_workstation": "wagpunk_workstation",
    "oceantree": "oceantree_tall", "oceantree_pillar": "oceantree_pillar", "watertree_pillar": "oceantree_pillar",
    "palmconetree": "palmcone_tree", "monkeyhut": "monkeyhut", "monkeypillar": "monkeybarrel",
    "pirate_flag_pole": "pirate_flag_pole", "chessjunk1": "chessjunk", "chessjunk2": "chessjunk", "chessjunk3": "chessjunk",
    "terrarium": "terrarium", "klaus_sack": "klaus_sack", "lightninggoat": None, "rock_petrified_tree": "petrified_tree",
    "rock_petrified_tree_med": "petrified_tree", "rock_petrified_tree_tall": "petrified_tree", "rock_petrified_tree_short": "petrified_tree",
}


def resolve_icon(prefab, info, mm, inv):
    if prefab in ICON_OVERRIDES and ICON_OVERRIDES[prefab] in mm:
        return mm[ICON_OVERRIDES[prefab]]
    if prefab in mm:
        return mm[prefab]
    if info:
        icons = [i[:-4] if i.endswith(".png") else i for i in info.get("file_icons", [])]
        icons = [i for i in icons if i in mm]
        if len(icons) >= 1:
            # prefer an icon whose name shares the prefab stem
            for i in icons:
                if i.startswith(prefab) or prefab.startswith(i):
                    return mm[i]
            if len(icons) == 1:
                return mm[icons[0]]
    if prefab in inv:
        return inv[prefab]
    fb = ICON_FALLBACK.get(prefab)
    if fb:
        kind, key = fb.split(":")
        src = mm if kind == "mm" else inv
        if key in src:
            return src[key]
    return None


# Creatures/objects with no minimap or inventory image of their own: use the closest
# related original game image (their signature drop/part).
ICON_FALLBACK = {
    "lightninggoat": "inv:lightninggoathorn", "pigman": "inv:pigskin", "merm": "inv:mermhat",
    "tallbird": "inv:tallbirdegg", "deer": "inv:deer_antler1", "otter": "mm:otter_den",
    "catcoon": "inv:coontail", "frog": "inv:froglegs", "icehound": "inv:houndstooth", "hound": "inv:houndstooth",
    "tentacle": "inv:tentaclespike", "smallghost": "inv:ghostflower", "fruitdragon": "inv:dragonfruit",
    "cookiecutter": "inv:cookiecuttershell", "rook": "inv:gears", "knight": "inv:gears", "bishop": "inv:gears",
    "wobster_sheller": "inv:wobster_sheller_land", "babybeefalo": "inv:beefalowool", "beefalo": "inv:beefalowool",
    "flower": "inv:petals", "flower_evil": "inv:petals_evil", "red_mushroom": "inv:red_cap",
    "green_mushroom": "inv:green_cap", "blue_mushroom": "inv:blue_cap", "carrot_planted": "inv:carrot",
    "carrat_planted": "inv:carrat", "tumbleweed": "inv:cutgrass", "rabbithole": "inv:rabbit",
    "molehill": "inv:mole", "houndbone": "inv:boneshard", "skeleton": "inv:boneshard",
    "scorched_skeleton": "inv:boneshard", "dead_sea_bones": "inv:boneshard", "pighead": "inv:pigskin",
    "mermhead": "inv:mermhat", "oasis_cactus": "mm:oasis_cactus", "watertree_root": "inv:log",
    "dock_woodposts": "inv:boards", "fence_junk": "inv:wagpunk_bits", "boatfragment03": "inv:boards",
    "boatfragment04": "inv:boards", "boatfragment05": "inv:boards", "moonrock_pieces": "inv:moonrocknugget",
    "rock_flintless_low": "mm:rock_flintless", "stagehand": "inv:stagehand", "stageusher": "inv:stagehand",
    "wanderingtrader": "inv:beefalowool", "moon_fissure_plugged": "mm:moon_altar_glass_rock",
    "monkeyisland_portal_debris": "inv:gears", "hedgehound_bush": "inv:stinger", "oceanvine_deco": "mm:oceanvine",
    "bullkelp_beachedroot": "inv:bullkelp_root", "twiggy_nut_sapling": "inv:twiggy_nut",
    "farm_soil": "inv:soil_amender", "weed_forgetmelots": "inv:forgetmelots", "weed_firenettle": "inv:firenettles",
    "weed_ivy": "inv:weed_ivy", "beebox_hermit": "mm:beebox_hermitcrab", "hermithouse_construction1": "mm:hermitcrab_home",
    "moose_nesting_ground": "inv:goose_feather", "deerspawningground": "inv:deer_antler1",
    "crabking_spawner": "mm:crabking", "stafflight": "inv:yellowstaff", "playing_card": "inv:playing_card",
    "w_radio": "inv:w_radio", "singingshell_octave3": "inv:singingshell_octave3",
    "singingshell_octave4": "inv:singingshell_octave4", "singingshell_octave5": "inv:singingshell_octave5",
    "farm_plant_watermelon": "inv:watermelon", "farm_plant_dragonfruit": "inv:dragonfruit",
    "farm_plant_durian": "inv:durian", "shadow_container": "inv:magician_chest",
    "rabbitkinghorn_container": "inv:rabbitkinghorn",
}


def build(verbose=True):
    ensure_scripts()
    tiles = load_tiledefs()
    names = load_names()
    prefabs, quoted = scan_prefab_files()
    recipes = load_recipes()
    mm, inv = export_icons()
    textures = export_tile_textures(tiles)
    attach_generated(prefabs, quoted, set(names) | set(quoted))
    for k in list(names):
        prefabs.setdefault(k, {"file": None, "file_icons": [], "tags": [], "components": []})
    out_prefabs = {}
    known = sorted(set(quoted))
    for p, info in prefabs.items():
        out_prefabs[p] = {
            "name": names.get(p),
            "file": info["file"],
            "tags": info["tags"],
            "components": info["components"],
            "craftable": p in recipes,
            "icon": resolve_icon(p, info, mm, inv),
            "inv_icon": inv.get(p),
        }
    db = {
        "tiles": tiles,
        "prefabs": out_prefabs,
        "minimap_icons": sorted(mm),
        "textures": textures,
        "known_strings": known,
    }
    OUT_DB.parent.mkdir(parents=True, exist_ok=True)
    OUT_DB.write_text(json.dumps(db, indent=0), encoding="utf-8")
    if verbose:
        print(f"gamedb: {len(tiles)} tiles, {len(out_prefabs)} prefabs, {len(mm)} minimap icons, {len(inv)} inventory icons")
    return db


if __name__ == "__main__":
    if GAME_DIR is None:
        raise SystemExit("Don't Starve Together install not found. Run `python -m atlas.setup` or set game_dir in config.json.")
    build()
