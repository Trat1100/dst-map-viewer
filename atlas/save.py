"""Read a DST shard save (read-only) and convert it to plain Python data.

The save file is Lua source that builds a `savedata` table.  We always copy the
snapshot into data/snapshots/ first and parse the copy inside a Lua sandbox
with an empty environment, so the original save is never touched and the save
cannot call any game/OS functions.
"""
import base64
import hashlib
import shutil
import time
from pathlib import Path

import lupa
import numpy as np

from .config import DATA_DIR

SNAP_DIR = DATA_DIR / "snapshots"


def latest_snapshot(shard_dir: Path):
    """Return (session_file, meta_file, player_files) of the newest complete snapshot."""
    sess_root = shard_dir / "save" / "session"
    best = None
    for sess in sess_root.iterdir() if sess_root.exists() else []:
        if not sess.is_dir():
            continue
        for f in sess.iterdir():
            if f.is_file() and f.name.isdigit() and (f.with_name(f.name + ".meta")).exists():
                key = (f.stat().st_mtime, int(f.name))
                if best is None or key > best[0]:
                    best = (key, f)
    if not best:
        return None
    f = best[1]
    players = []
    for pdir in f.parent.iterdir():
        if pdir.is_dir():
            files = sorted((p for p in pdir.iterdir() if p.is_file() and p.name.isdigit()), key=lambda p: int(p.name))
            if files:
                players.append(files[-1])
    return f, f.with_name(f.name + ".meta"), players


def _stable(path: Path, wait=0.4):
    """True when the file is not being written right now. Files untouched for a few
    seconds are stable immediately; only a file that was just written is watched."""
    st = path.stat()
    if time.time() - st.st_mtime > 3:
        return True
    time.sleep(wait)
    return path.stat().st_size == st.st_size


def copy_snapshot(src: Path, label: str) -> Path:
    """Copy a save file into the isolated snapshot folder (never modify the original)."""
    SNAP_DIR.mkdir(parents=True, exist_ok=True)
    for _ in range(10):
        if _stable(src):
            break
    dst = SNAP_DIR / f"{label}_{src.parent.name}_{src.name}"
    if not dst.exists() or dst.stat().st_size != src.stat().st_size:
        shutil.copyfile(src, dst)
    return dst


_L = None


def _lua():
    global _L
    if _L is None:
        _L = lupa.LuaRuntime(unpack_returned_tuples=True)
        _L.execute(
            """
            function __atlas_load(src)
                local f, err = load(src, "savedata", "t", {})
                if not f then error(err) end
                return f()
            end
            """
        )
    return _L


def lua_to_py(v, depth=0):
    if depth > 40:
        return None
    if lupa.lua_type(v) == "table":
        keys = list(v.keys())
        if keys and all(isinstance(k, int) for k in keys) and sorted(keys) == list(range(1, len(keys) + 1)):
            return [lua_to_py(v[k], depth + 1) for k in sorted(keys)]
        out = {}
        for k in keys:
            out[str(k)] = lua_to_py(v[k], depth + 1)
        return out
    if lupa.lua_type(v) == "function":
        return None
    if isinstance(v, bytes):
        return v.decode("utf-8", "replace")
    return v


def _table_end(src: str, start: int) -> int:
    """Index of the brace closing the table opened at `start` (string-aware)."""
    depth, i, n = 0, start, len(src)
    while i < n:
        c = src[i]
        if c == '"' or c == "'":
            q = c
            i += 1
            while i < n and src[i] != q:
                i += 2 if src[i] == "\\" else 1
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return n - 1


def load_lua_file(path: Path):
    raw = path.read_bytes()
    if raw.startswith(b"KLEI"):
        # KLEI header + (possibly) compressed payload; plain-text saves start with "KLEI     1 "
        raw = raw[11:] if raw[4:11].strip() == b"1" else raw
    src = raw.decode("utf-8", "replace")
    # some files (player saves) carry a short binary prefix before the Lua code
    starts = [i for i in (src.find("local savedata"), src.find("return")) if i != -1]
    if starts:
        src = src[min(starts):]
    end = src.rfind("return savedata")
    if end != -1:
        src = src[: end + len("return savedata")]
    elif src.startswith("return"):
        src = src[: _table_end(src, src.find("{")) + 1]
    return _lua().globals().__atlas_load(src)


def decode_grid(b64: str, w: int, h: int, dtype="<u2"):
    """Decode a VRSN base64 map grid (9-byte header + uint16 per tile)."""
    b = base64.b64decode(b64)
    if b[:4] != b"VRSN":
        raise ValueError("unexpected map grid header")
    arr = np.frombuffer(b[9:9 + w * h * 2], dtype=dtype).reshape(h, w)
    return arr.copy()


def parse_shard(shard_dir: Path, shard_name: str):
    snap = latest_snapshot(shard_dir)
    if not snap:
        raise FileNotFoundError(f"no session snapshot in {shard_dir}")
    session_file, meta_file, player_files = snap
    copy = copy_snapshot(session_file, shard_name)
    sha = hashlib.sha1(copy.read_bytes()).hexdigest()
    sd = load_lua_file(copy)
    m = sd["map"]
    W, H = int(m["width"]), int(m["height"])
    tiles = decode_grid(m["tiles"], W, H)
    nodeids = decode_grid(m["nodeidtilemap"], W, H) if m["nodeidtilemap"] else None
    tile_map = {k: int(v) for k, v in m["world_tile_map"].items()}
    topo = m["topology"]
    ids = lua_to_py(topo["ids"]) or []
    nodes_raw = lua_to_py(topo["nodes"]) or []
    nodes = []
    for i, n in enumerate(nodes_raw):
        nodes.append({
            "idx": i,
            "id": ids[i] if i < len(ids) else str(i),
            "type": n.get("type"),
            "cent": n.get("cent"),
            "poly": n.get("poly"),
            "tags": n.get("tags") or [],
            "area": n.get("area"),
        })
    persist = lua_to_py(m["persistdata"]) or {}
    world_net = lua_to_py(sd["world_network"]) or {}
    meta = lua_to_py(sd["meta"]) or {}
    ents = {}
    for prefab, lst in sd["ents"].items():
        out = []
        for e in lst.values():
            d = {"x": float(e["x"] or 0), "z": float(e["z"] or 0)}
            if e["id"] is not None:
                d["id"] = int(e["id"])
            if e["skinname"]:
                d["skin"] = e["skinname"]
            if e["data"] is not None:
                d["data"] = lua_to_py(e["data"])
            out.append(d)
        ents[prefab] = out
    players = []
    for pf in player_files:
        try:
            pcopy = copy_snapshot(pf, f"{shard_name}_player")
            p = lua_to_py(load_lua_file(pcopy))
            if p and "x" in p:
                players.append({"userid_folder": pf.parent.name, "x": p["x"], "z": p["z"],
                                "prefab": p.get("prefab"), "saved": pf.stat().st_mtime,
                                "inventory": p.get("data", {}).get("inventory")})
        except Exception as ex:  # player saves are optional
            print("  player save skipped:", pf, ex)
    overrides = lua_to_py(topo["overrides"]) or {}
    return {
        "shard": shard_name,
        "source_file": str(session_file),
        "source_mtime": session_file.stat().st_mtime,
        "snapshot_copy": str(copy),
        "sha1": sha,
        "meta": meta,
        "map_prefab": m["prefab"],
        "width": W,
        "height": H,
        "tile_map": tile_map,
        "tiles": tiles,
        "nodeids": nodeids,
        "nodes": nodes,
        "persist": persist,
        "world_network": world_net.get("persistdata", {}),
        "overrides": overrides,
        "ents": ents,
        "players": players,
    }
