# DST Map Viewer

**An offline, Google-Maps-style interactive map viewer for your Don't Starve Together worlds:
the Surface and the Caves.**

Point it at any DST world, whether vanilla, custom worldgen or modded. It reads the save and shows the whole map,
styled after the game, with every saved object on it. You can search, filter, inspect, measure and export it all
without launching the game.

* 🗺 **Real terrain** from the save's tile grid, drawn with the game's own minimap textures. Icons are the game's own minimap and inventory art.
* ☀⛏ **Surface + Caves**. One click switches between them. Sinkholes link to their stairs and back
  (*Go down ⬇ / Go up ⬆*). Wormholes and Big Tentacle pairs are linked too.
* 🔎 **Search like Google Maps**: names, aliases (*Walrus Hut → Walrus Camp*), typos, plurals, categories, biomes,
  set pieces, terrain and items stored in chests. Results from the other shard are tagged and open with one click.
* 🧭 **Info panel** for every object: coordinates, biome, ground type, saved properties, container contents and a wiki link.
* 👑 **Bosses tab** shows what is in the world, what has only a spawner, and what lives in the other shard.
* 📏 Measure tool, nearest-things search, heatmaps, stats, custom markers, CSV/JSON export, PNG export and share links.
* 🔄 **Auto-update**: when DST saves, the map refreshes itself. Opening another world takes about 3 seconds.
  Terrain tiles are rendered on demand.
* 🔒 **Local and read-only**. Saves are copied before they are read. The site listens on 127.0.0.1 only, and nothing is uploaded.

> This is a **snapshot** viewer. It shows the world as of the last save DST wrote (start of each day / server shutdown),
> not live positions.

---

## Install (Windows)

1. Install **Python 3.10+** from [python.org](https://www.python.org/downloads/) and tick *"Add python.exe to PATH"*.
2. Download this repository (green **Code** button → *Download ZIP*) and unzip it anywhere.
3. Double-click **`Install.bat`**. It sets up Python packages, extracts the icons and textures it needs from
   **your own** DST install (read-only), and imports your most recently saved world.
4. Double-click **`Start-Atlas.bat`**. The viewer opens at **http://localhost:8765**.

The web front-end is pre-built in `web/dist`. Node.js is only needed if you change the front-end code.

### Linux / macOS
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp config.example.json config.json
.venv/bin/python -m atlas.gamedata     # extract icons/textures from your DST install
.venv/bin/python -m atlas.build        # import the newest world
.venv/bin/python -m atlas              # start the viewer
```
The Steam library is found automatically (`~/.steam`, `~/.local/share/Steam`, Flatpak, `~/Library/Application Support/Steam`).
If it is not found, set `"game_dir"` in `config.json`.

## Opening worlds

Click the **world name** in the top-right card:
* Every world on your PC is listed (Documents\Klei\DoNotStarveTogether, OneDrive, beta branch, dedicated servers in `~/.klei`). Click one to open it.
* Or paste any path: a `Cluster_N` folder, its `Master`/`Caves` folder, or a file inside it. Dedicated-server
  clusters and copied backups work too. Extra folders to scan can be added to `"extra_world_folders"` in `config.json`.

Custom and modded worlds work because everything is read from the save itself: tiles, worldgen rooms and objects.
Objects added by mods appear in the *Modded* category under their prefab name.

## Scripts

| Script | What it does |
|---|---|
| `Install.bat` | One-time setup: Python venv, packages, asset extraction, first import. |
| `Start-Atlas.bat` | Starts the viewer at http://localhost:8765 (or the next free port). Close the window to stop it. |
| `Refresh-World.bat` | Re-imports the newest save by hand. The viewer also does this automatically. |
| `Export-Maps.bat` | Writes full-world 8K and 16K PNG maps for each shard to `exports\`. |

## Using the map

* **Search bar** (top left; press `/` or `Ctrl+K`): click a result to show it and fit the map to it. **Ctrl+click** adds to the selection.
  *▼ list locations* lists every instance with coordinates. Type `120, -340` to jump to a coordinate.
* **Quick chips** under the search bar: Bosses, Landmarks, Cave links, Wormholes, Creature homes, Your bases, Resources, Creatures.
* **☰ menu**: Layers (per-category / per-object toggles, biome borders and labels, icon size), Legend, Bosses, Stats,
  Markers and Tools (measure, coordinates, nearest, heatmaps, exports).
* **Click an icon** for its info panel. **Right-click** the map for nearest things, add marker, measure or copy coordinates.
* **Orientation:** the map matches the in-game map with the camera at heading 0°: screen right = +Z, down = +X.
  1 turf tile = 4 world units.

## How it works

```
save (Lua) ──copy──► data/snapshots ──Lua sandbox (lupa)──► atlas/save.py
                                                     tiles, topology, entities, shard links
your DST install (read-only) ──► atlas/gamedata.py        ▼
  scripts.zip, minimap/inventory atlases (.tex)     atlas/build.py ─ biomes, regions, landmarks,
                                                           │          categories, wormhole + cave links
                                                           ├─► SQLite (R-Tree + FTS5)
                                                           └─► atlas/tileservice.py ─► WebP tiles (on demand)
FastAPI (atlas/server.py, 127.0.0.1) ◄── React + Leaflet + canvas overlay (web/)
```

* Saves (`<shard>/save/session/<id>/<n>`) are plain Lua. They are executed in an empty Lua sandbox, on a copy.
* `map.tiles` / `map.nodeidtilemap` are base64 `VRSN` grids (uint16 per tile). Tile IDs are resolved through `map.world_tile_map`.
* Biomes come from worldgen room names in `map.topology`, with the dominant turf as fallback. The caves have their own table
  (Mushtree forests, Ruins: Labyrinth/Military/Sacred, Atrium, Archive, Lunar Grotto, …).
* Shard links pair `worldmigrator` ids: a Surface sinkhole with id *n* ↔ a Caves stairs with id *n*.
* Textures and icons are decoded from Klei's KTEX format (DXT1/3/5) in `atlas/ktex.py`.
* Names come from the game's `STRINGS.NAMES`. Wiki links are checked against the dontstarve.wiki.gg API
  (only prefab names are sent; can be turned off with `"wiki_lookups": false`).

## Data and assets

* **No game assets or world data are in this repository.** Icons and textures are extracted on your PC from your own
  copy of the game into `web/public/icons` and `data/`. Both are git-ignored.
* Your markers live in `data/user.db`, stored per world, and are never touched by refreshes.

## Tests

`python tests/validate_world.py` (with the viewer running) checks the imported world against the raw save:
coordinates on land and ocean tiles, rendered orientation, counts, search, wormhole and cave links, and the API.

See [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

## License

Code: MIT (see [LICENSE](LICENSE)). Fonts: Open Sans, Stint Ultra Condensed and Bellefair (SIL Open Font License).
*Don't Starve Together* and its art are © Klei Entertainment. This is an unofficial fan tool, not affiliated with Klei.
