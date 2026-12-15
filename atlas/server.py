"""Local web server for DST Map Viewer (binds to 127.0.0.1 only by default)."""
import csv
import io
import json
import math
import sqlite3
import threading
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import build, catalog, wiki
from .tileservice import SERVICE as TILES
from .config import DATA_DIR, ROOT, cluster_dir, cluster_info, list_clusters, CONFIG_FILE, _cfg
from .save import latest_snapshot
from .search import SearchIndex

USER_DB = DATA_DIR / "user.db"
WEB_DIST = ROOT / "web" / "dist"
WEB_PUBLIC = ROOT / "web" / "public"

app = FastAPI(title="DST Map Viewer")


class State:
    con = None
    search = None
    lock = threading.RLock()
    importing = False
    last_error = None
    pending_snapshot = None
    auto_refresh = True


S = State()


def open_db():
    with S.lock:
        if S.con:
            S.con.close()
            S.con = None
        path = build.current_db()
        if not path:
            S.con = None
            S.search = None
            return
        S.db_path = path
        con = sqlite3.connect(path, check_same_thread=False)
        con.row_factory = sqlite3.Row
        S.con = con
        S.search = SearchIndex(con)
        S.world_cache = {}


def db():
    if S.con is None or getattr(S, "db_path", None) != build.current_db():
        open_db()
    if S.con is None:
        raise HTTPException(503, "World not imported yet - run Refresh-World.bat")
    return S.con


def user_db():
    con = sqlite3.connect(USER_DB, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.executescript("""
    CREATE TABLE IF NOT EXISTS markers(id INTEGER PRIMARY KEY, shard TEXT, name TEXT, x REAL, z REAL,
        color TEXT, icon TEXT, note TEXT, collection TEXT, created REAL);
    """)
    cols = [r[1] for r in con.execute("PRAGMA table_info(markers)")]
    if "cluster" not in cols:
        con.execute("ALTER TABLE markers ADD COLUMN cluster TEXT")
        con.execute("UPDATE markers SET cluster=?", (current_cluster(),))
        con.commit()
    return con


def current_cluster():
    try:
        return meta().get("cluster_dir") or str(cluster_dir())
    except HTTPException:
        return str(cluster_dir())


def world_info(shard):
    cache = getattr(S, "world_cache", {})
    if shard not in cache:
        r = db().execute("SELECT json FROM world_info WHERE shard=?", (shard,)).fetchone()
        if not r:
            raise HTTPException(404, f"shard {shard} not imported")
        cache[shard] = json.loads(r[0])
        S.world_cache = cache
    return cache[shard]


def meta():
    return {r[0]: json.loads(r[1]) for r in db().execute("SELECT key, value FROM meta")}


# ---------------------------------------------------------------------------
@app.get("/api/status")
def status():
    st = build.read_status()
    m = meta() if build.current_db() else {}
    return {"import": st, "meta": m, "importing": S.importing, "pending_snapshot": S.pending_snapshot,
            "auto_refresh": S.auto_refresh, "server_time": time.time()}


@app.get("/api/worlds")
def worlds():
    cur = str(cluster_dir())
    out = list_clusters()
    for c in out:
        c["current"] = (Path(c["path"]).resolve() == Path(cur).resolve())
    return {"current": cur, "clusters": out}


@app.get("/api/private_terms")
def private_terms():
    """Personal strings the UI masks in privacy mode: world names, account/user folders, player ids."""
    import os
    import re as _re
    terms = {}
    for c in list_clusters():
        num = _re.sub(r"\D", "", c.get("folder") or "")
        if c.get("name"):
            terms[c["name"]] = f"World {num or len(terms) + 1}"
        par = c.get("parent") or ""
        if len(par) >= 5 and par not in ("DoNotStarveTogether", "DoNotStarveTogetherBetaBranch", "Klei"):
            terms[par] = "klei-account"
    try:
        m = meta()
        if m.get("cluster_name") and m["cluster_name"] not in terms:
            terms[m["cluster_name"]] = "My World"
    except Exception:  # noqa: BLE001
        pass
    for u in {Path.home().name, os.environ.get("USERNAME", ""), os.environ.get("USER", "")}:
        if len(u) >= 3:
            terms[u] = "you"
    try:
        for (props,) in db().execute("SELECT props FROM entities WHERE category='player'"):
            f = (json.loads(props or "{}") or {}).get("player_save_folder")
            if f and len(f) >= 4:
                terms[f] = "player"
    except Exception:  # noqa: BLE001
        pass
    return sorted(terms.items(), key=lambda kv: -len(kv[0]))


class WorldSelect(BaseModel):
    path: str


def resolve_cluster_path(raw: str) -> Path:
    """Accept a cluster folder, a shard folder inside it, a file inside the save, or "#n" (n-th listed world)."""
    if raw.startswith("#") and raw[1:].isdigit():
        cl = list_clusters()
        if int(raw[1:]) < len(cl):
            return Path(cl[int(raw[1:])]["path"])
    p = Path(raw.strip().strip('"')).expanduser()
    for cand in [p, *p.parents][:6]:
        if cand.is_dir() and cluster_info(cand):
            return cand
    raise HTTPException(400, f"No Don't Starve Together world save found at {raw}. Point to a cluster folder "
                             "(the one that contains Master / Caves, e.g. ...\\Klei\\DoNotStarveTogether\\<id>\\Cluster_1).")


@app.post("/api/worlds/select")
def select_world(sel: WorldSelect):
    p = resolve_cluster_path(sel.path)
    cfg = _cfg()
    cfg["cluster_dir"] = str(p)
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    started = start_import(cluster=p)
    return {"ok": True, "path": str(p), "started": started}


@app.get("/api/worlds/check")
def check_world(path: str):
    p = resolve_cluster_path(path)
    return cluster_info(p)


@app.get("/api/world/{shard}")
def world(shard: str):
    info = dict(world_info(shard))
    prefabs = [dict(r) for r in db().execute(
        "SELECT prefab, name, category, icon, count, modded, wiki FROM prefabs WHERE shard=? ORDER BY count DESC", (shard,))]
    info["prefabs"] = prefabs
    info["categories"] = catalog.CATEGORIES
    info["meta_all"] = meta()
    return info


@app.get("/api/entities/{shard}")
def entities(shard: str):
    """Compact list of every ground entity: [id, prefab, x, z, category]."""
    rows = db().execute("SELECT id, prefab, x, z, category FROM entities WHERE shard=?", (shard,)).fetchall()
    prefabs = {}
    cats = {}
    data = []
    for r in rows:
        pi = prefabs.setdefault(r["prefab"], len(prefabs))
        ci = cats.setdefault(r["category"], len(cats))
        data.append([r["id"], pi, round(r["x"], 2), round(r["z"], 2), ci])
    return {"prefabs": list(prefabs), "categories": list(cats), "entities": data}


@app.get("/api/bbox/{shard}")
def bbox(shard: str, minx: float, maxx: float, minz: float, maxz: float, prefabs: str = "", limit: int = 5000):
    """Viewport query through the R-Tree spatial index."""
    q = ("SELECT e.id, e.prefab, e.x, e.z, e.category FROM ents_rtree t JOIN entities e ON e.id=t.id "
         "WHERE t.minx<=? AND t.maxx>=? AND t.minz<=? AND t.maxz>=? AND e.shard=?")
    args = [maxx, minx, maxz, minz, shard]
    if prefabs:
        pl = prefabs.split(",")
        q += " AND e.prefab IN (%s)" % ",".join("?" * len(pl))
        args += pl
    rows = db().execute(q + " LIMIT ?", args + [limit]).fetchall()
    return [dict(r) for r in rows]


@app.get("/api/nearest/{shard}")
def nearest(shard: str, x: float, z: float, prefab: str = "", category: str = "", k: int = 10):
    """k nearest saved entities to a point (expanding R-Tree search)."""
    con = db()
    r = 32.0
    found = []
    while r < 4096:
        q = ("SELECT e.id, e.prefab, e.x, e.z, e.category, e.biome FROM ents_rtree t JOIN entities e ON e.id=t.id "
             "WHERE t.minx<=? AND t.maxx>=? AND t.minz<=? AND t.maxz>=? AND e.shard=? AND e.category NOT IN ('marker')")
        args = [x + r, x - r, z + r, z - r, shard]
        if prefab:
            q += " AND e.prefab=?"
            args.append(prefab)
        if category:
            q += " AND e.category=?"
            args.append(category)
        found = [dict(a) for a in con.execute(q, args)]
        if len(found) >= k:
            break
        r *= 2
    for f in found:
        f["dist"] = math.hypot(f["x"] - x, f["z"] - z)
    found.sort(key=lambda f: f["dist"])
    names = {p["prefab"]: p["name"] for p in [dict(a) for a in con.execute("SELECT prefab, name FROM prefabs WHERE shard=?", (shard,))]}
    for f in found:
        f["name"] = names.get(f["prefab"], f["prefab"])
    return found[:k]


@app.get("/api/entity/{eid}")
def entity(eid: int):
    con = db()
    r = con.execute("SELECT * FROM entities WHERE id=?", (eid,)).fetchone()
    if not r:
        raise HTTPException(404)
    e = dict(r)
    e["props"] = json.loads(e["props"] or "{}")
    p = con.execute("SELECT name, category, icon, wiki, count, modded FROM prefabs WHERE shard=? AND prefab=?",
                    (e["shard"], e["prefab"])).fetchone()
    e.update({k: p[k] for k in p.keys()} if p else {})
    e["category_label"] = catalog.CATEGORIES.get(e["category"], e["category"])
    items = con.execute("SELECT s.prefab, s.stack, g.name, g.icon FROM stored_items s LEFT JOIN game_prefabs g ON g.prefab=s.prefab "
                        "WHERE s.container=?", (eid,)).fetchall()
    e["contents"] = [dict(i) for i in items]
    info = world_info(e["shard"])
    e["snapshot_time"] = info["source_mtime"]
    # linked endpoints
    links = [l for l in info["links"] if l["a"] == eid or l["b"] == eid]
    e["links"] = links
    mig = [m for m in info["migrators"] if m["id"] == eid]
    e["migrator"] = mig[0] if mig else None
    return e


@app.get("/api/prefab/{shard}/{prefab}")
def prefab_entities(shard: str, prefab: str):
    con = db()
    rows = con.execute("SELECT id, x, z, biome, category, n_items FROM entities WHERE shard=? AND prefab=?", (shard, prefab)).fetchall()
    p = con.execute("SELECT * FROM prefabs WHERE shard=? AND prefab=?", (shard, prefab)).fetchone()
    stored = con.execute("SELECT s.container, SUM(s.stack) AS stack, e.x, e.z, e.prefab AS container_prefab, "
                         "COALESCE(cp.name, e.prefab) AS container_name FROM stored_items s JOIN entities e ON e.id=s.container "
                         "LEFT JOIN prefabs cp ON cp.prefab=e.prefab AND cp.shard=e.shard "
                         "WHERE s.shard=? AND s.prefab=? GROUP BY s.container", (shard, prefab)).fetchall()
    return {"prefab": dict(p) if p else {"prefab": prefab, "count": 0}, "entities": [dict(r) for r in rows],
            "stored_in": [dict(r) for r in stored]}


@app.get("/api/search")
def search(q: str, shard: str = "Master", only: bool = False):
    """Search every shard of the world (results carry their shard); the shard being
    viewed ranks first. only=true limits the search to that shard."""
    db()
    return S.search.search(q, shard if only else None, prefer=shard)


@app.get("/api/suggest")
def suggest(q: str, shard: str = "Master"):
    db()
    return S.search.suggest(q, None, prefer=shard)


@app.get("/api/region/{shard}/{biome}")
def region(shard: str, biome: str):
    info = world_info(shard)
    return [r for r in info["regions"] if r["biome"] == biome]


@app.get("/api/stats/{shard}")
def stats(shard: str):
    con = db()
    cats = [dict(r) for r in con.execute("SELECT category, COUNT(*) AS n FROM entities WHERE shard=? GROUP BY category ORDER BY n DESC", (shard,))]
    by_biome = [dict(r) for r in con.execute("SELECT biome, category, COUNT(*) AS n FROM entities WHERE shard=? GROUP BY biome, category", (shard,))]
    stored = [dict(r) for r in con.execute(
        "SELECT s.prefab, g.name, SUM(s.stack) AS total, COUNT(DISTINCT s.container) AS containers FROM stored_items s "
        "LEFT JOIN game_prefabs g ON g.prefab=s.prefab WHERE s.shard=? GROUP BY s.prefab ORDER BY total DESC", (shard,))]
    info = world_info(shard)
    return {"categories": cats, "by_biome": by_biome, "stored": stored, "tile_counts": info["tile_counts"],
            "tile_names": info["tile_names"], "regions": len(info["regions"])}


@app.get("/api/export/search")
def export_search(q: str, shard: str = "Master", fmt: str = "csv"):
    res = search(q, shard, only=True)
    con = db()
    rows = []
    for g in res["results"]:
        if g["type"] == "prefab":
            for r in con.execute("SELECT id, prefab, x, z, biome, category FROM entities WHERE shard=? AND prefab=?", (shard, g["target"])):
                rows.append({"result": g.get("label"), "type": "entity", "id": r["id"], "prefab": r["prefab"],
                             "x": r["x"], "z": r["z"], "biome": r["biome"], "category": r["category"], "shard": shard})
        elif g["type"] == "landmark":
            rows.append({"result": g.get("label"), "type": "landmark", "id": "", "prefab": "", "x": g.get("x"),
                         "z": g.get("z"), "biome": g.get("biome"), "category": "landmark", "shard": shard})
        elif g["type"] == "stored":
            for r in con.execute("SELECT s.container, s.stack, e.x, e.z, e.prefab FROM stored_items s JOIN entities e ON e.id=s.container "
                                 "WHERE s.shard=? AND s.prefab=?", (shard, g["target"])):
                rows.append({"result": g.get("label"), "type": f"stored in {r['prefab']}", "id": r["container"],
                             "prefab": g["target"], "x": r["x"], "z": r["z"], "biome": "", "category": "stored", "shard": shard})
    name = "".join(c if c.isalnum() else "_" for c in q)[:40] or "search"
    if fmt == "json":
        return Response(json.dumps({"query": q, "snapshot": world_info(shard)["source_mtime"], "rows": rows}, indent=1),
                        media_type="application/json",
                        headers={"Content-Disposition": f'attachment; filename="dst_{name}.json"'})
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=["result", "type", "id", "prefab", "x", "z", "biome", "category", "shard"])
    w.writeheader()
    w.writerows(rows)
    return Response(buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="dst_{name}.csv"'})


# --- custom markers (kept in user.db, untouched by world refreshes) ---------
class Marker(BaseModel):
    shard: str = "Master"
    name: str
    x: float
    z: float
    color: str = "#ffcc33"
    icon: str = ""
    note: str = ""
    collection: str = "Default"


@app.get("/api/markers")
def markers(shard: str = "Master"):
    con = user_db()
    return [dict(r) for r in con.execute("SELECT * FROM markers WHERE shard=? AND cluster=? ORDER BY created",
                                         (shard, current_cluster()))]


@app.post("/api/markers")
def add_marker(m: Marker):
    con = user_db()
    cur = con.execute("INSERT INTO markers(shard,name,x,z,color,icon,note,collection,created,cluster) VALUES(?,?,?,?,?,?,?,?,?,?)",
                      (m.shard, m.name, m.x, m.z, m.color, m.icon, m.note, m.collection, time.time(), current_cluster()))
    con.commit()
    return {"id": cur.lastrowid}


@app.put("/api/markers/{mid}")
def edit_marker(mid: int, m: Marker):
    con = user_db()
    con.execute("UPDATE markers SET name=?, x=?, z=?, color=?, icon=?, note=?, collection=? WHERE id=?",
                (m.name, m.x, m.z, m.color, m.icon, m.note, m.collection, mid))
    con.commit()
    return {"ok": True}


@app.delete("/api/markers/{mid}")
def del_marker(mid: int):
    con = user_db()
    con.execute("DELETE FROM markers WHERE id=?", (mid,))
    con.commit()
    return {"ok": True}


@app.get("/api/markers/export")
def export_markers():
    con = user_db()
    rows = [dict(r) for r in con.execute("SELECT * FROM markers WHERE cluster=?", (current_cluster(),))]
    return Response(json.dumps(rows, indent=1), media_type="application/json",
                    headers={"Content-Disposition": 'attachment; filename="dst_markers.json"'})


@app.post("/api/markers/import")
async def import_markers(req: Request):
    rows = await req.json()
    con = user_db()
    for m in rows:
        con.execute("INSERT INTO markers(shard,name,x,z,color,icon,note,collection,created,cluster) VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (m.get("shard", "Master"), m.get("name", "Marker"), float(m["x"]), float(m["z"]), m.get("color", "#ffcc33"),
                     m.get("icon", ""), m.get("note", ""), m.get("collection", "Imported"), time.time(), current_cluster()))
    con.commit()
    return {"imported": len(rows)}


# --- refresh / snapshot watcher ----------------------------------------------
def start_import(force=False, cluster=None):
    with S.lock:
        if S.importing:
            S.queued_cluster = cluster or getattr(S, "queued_cluster", None) or cluster_dir()
            return False
        S.importing = True

    def run():
        target = cluster
        while True:
            try:
                st = build.import_cluster(force_tiles=force, cluster=target)
                open_db()
                S.last_error = None
                S.pending_snapshot = None
                prefill(st)
                threading.Thread(target=enrich_wiki, daemon=True).start()
            except Exception as ex:
                S.last_error = str(ex)
            with S.lock:
                nxt = getattr(S, "queued_cluster", None)
                S.queued_cluster = None
                if not nxt:
                    S.importing = False
                    return
                target = nxt

    threading.Thread(target=run, daemon=True).start()
    return True


def prefill(st=None):
    """Queue every map tile of the current world for background rendering."""
    st = st or build.read_status()
    TILES.start()
    for shard, t in (st.get("tiles") or {}).items():
        TILES.prefill(build.TILES_DIR / shard / t["hash"], t["width"])


def enrich_wiki():
    """Look up wiki pages for names not in the local cache (public game names only),
    then re-index quietly so wiki links and aliases appear. Disable with "wiki_lookups": false."""
    if not _cfg().get("wiki_lookups", True):
        return
    try:
        titles = set()
        for s in meta().get("shards", []):
            titles |= set(world_info(s).get("wiki_titles", []))
        before = wiki.missing(titles)
        if before:
            wiki.resolve(sorted(titles), verbose=False)
            if len(wiki.missing(titles)) < len(before):  # only when something new was learned
                start_import(cluster=meta().get("cluster_dir"))
    except Exception as ex:  # noqa: BLE001
        S.last_error = f"wiki: {ex}"


@app.post("/api/refresh")
def refresh(force: bool = False):
    started = start_import(force)
    return {"started": started, "importing": S.importing}


class AutoRefresh(BaseModel):
    enabled: bool


@app.post("/api/autorefresh")
def set_autorefresh(a: AutoRefresh):
    S.auto_refresh = a.enabled
    return {"auto_refresh": S.auto_refresh}


def watcher():
    """Poll the cluster's session folders; when a new completed snapshot appears, re-import."""
    seen = None
    while True:
        try:
            snaps = []
            cdir = Path(current_cluster())
            for s in build.detect_shards(cdir):
                sn = latest_snapshot(cdir / s)
                if sn:
                    snaps.append((str(sn[0]), sn[0].stat().st_mtime, sn[0].stat().st_size))
            key = tuple(snaps)
            st = build.read_status()
            known = st.get("snapshots", {})
            newer = any(m > (known.get(Path(f).parent.parent.parent.parent.name, {}).get("mtime") or 0) + 1
                        for f, m, _ in snaps) if known else False
            if seen is not None and key != seen or newer:
                time.sleep(3)  # let the game finish writing the .meta
                S.pending_snapshot = snaps
                if S.auto_refresh and not S.importing:
                    start_import(cluster=cdir)
            seen = key
        except Exception as ex:
            S.last_error = f"watcher: {ex}"
        time.sleep(10)


@app.on_event("startup")
def on_start():
    S.auto_refresh = bool(_cfg().get("auto_refresh", True))
    TILES.start()
    if build.current_db():
        open_db()
        prefill()
    threading.Thread(target=watcher, daemon=True).start()


@app.on_event("shutdown")
def on_stop():
    if TILES.pool:
        TILES.pool.shutdown(wait=False, cancel_futures=True)


# --- static: tiles, icons, app ------------------------------------------------
@app.get("/tiles/{shard}/{thash}/{z}/{x}/{y}.webp")
async def tile(shard: str, thash: str, z: int, x: int, y: int):
    import asyncio
    if not (shard.isalnum() and thash.isalnum()) or not (0 <= z <= 6):
        raise HTTPException(404)
    tdir = build.TILES_DIR / shard / thash
    p = tdir / str(z) / str(x) / f"{y}.webp"
    if not p.exists():
        if not (tdir / "grid.npz").exists():
            raise HTTPException(404)
        from .tileservice import tile_bounds
        width = getattr(S, "grid_width", {}).get(str(tdir))
        if width is None:
            width = json.loads((tdir / "grid.json").read_text(encoding="utf-8"))["width"]
            S.grid_width = {**getattr(S, "grid_width", {}), str(tdir): width}
        lo, hi = tile_bounds(width, z)
        if not (lo <= x <= hi and lo <= y <= hi):
            return Response(status_code=204)  # outside the world: nothing to draw
        TILES.start()
        try:
            await asyncio.wait_for(asyncio.wrap_future(TILES.request(tdir, z, x, y)), timeout=60)
        except Exception:  # noqa: BLE001
            return Response(status_code=503, headers={"Retry-After": "1"})
    return FileResponse(p, media_type="image/webp", headers={"Cache-Control": "public, max-age=31536000, immutable"})


@app.get("/api/tiles/progress")
def tiles_progress():
    return TILES.progress()


app.mount("/icons", StaticFiles(directory=WEB_PUBLIC / "icons"), name="icons")
EXPORTS = ROOT / "exports"
EXPORTS.mkdir(exist_ok=True)
app.mount("/exports", StaticFiles(directory=EXPORTS), name="exports")


@app.get("/{path:path}")
def spa(path: str):
    if WEB_DIST.exists():
        p = WEB_DIST / path
        if path and p.is_file():
            return FileResponse(p)
        return FileResponse(WEB_DIST / "index.html")
    return JSONResponse({"error": "frontend not built - run: cd web && npm run build"}, status_code=500)
