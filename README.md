# DST Map Viewer

**An offline, Google-Maps-style interactive map viewer for your Don't Starve Together worlds:
the Surface and the Caves.**

Point it at any DST world, whether vanilla, custom worldgen or modded. It reads the save and shows the whole map,
styled after the game, with every saved object on it. You can search, filter, inspect, measure and export it all
without launching the game.

![Close-up of a world: Pig King, turf textures and every saved object](docs/screenshots/closeup.jpg)

* 🗺 **Real terrain** from the save's tile grid, drawn with the game's own minimap textures. Icons are the game's own minimap and inventory art.
* ☀⛏ **Surface + Caves**. One click switches between them. Sinkholes link to their stairs and back
  (*Go down ⬇ / Go up ⬆*). Wormholes and Big Tentacle pairs are linked too.
* 🔎 **Search like Google Maps**: names, aliases (*Walrus Hut → Walrus Camp*), typos, plurals, categories, biomes,
  set pieces, terrain and items stored in chests. Results from the other shard are tagged and open with one click.
* 🧭 **Info panel** for every object: coordinates, biome, ground type, saved properties, container contents and a wiki link.
* 👑 **Bosses tab** shows what is in the world, what has only a spawner, and what lives in the other shard.
* 📏 Measure tool, nearest-things search, heatmaps, stats, custom markers, CSV/JSON export, PNG export and share links.
* 🔄 **Auto-update**: when DST saves, the map refreshes itself. Opening another world takes a few seconds.
* 🙈 **Privacy mode** hides world names, your user name and account ids, which is useful for screenshots and streaming.
* 🔒 **Local and read-only**. Saves are copied before they are read. The site listens on 127.0.0.1 only, and nothing is uploaded.

> This is a **snapshot** viewer. It shows the world as of the last save DST wrote (start of each day / server shutdown),
> not live positions.

---

## Install: one double-click (Windows)

1. **Download**: click the green **Code** button at the top of this page → **Download ZIP**, then unzip it anywhere
   (for example on your Desktop).
2. **Double-click `Start-Map-Viewer.bat`**.

That's it. The first start takes 1–3 minutes and does everything by itself:
* installs Python for your user account if you don't have it (through Windows' own `winget`)
* sets up a private Python environment inside the folder (nothing is installed system-wide)
* finds your Don't Starve Together install through Steam. If it can't, it asks you to paste the game folder
  (Steam → right-click the game → *Manage* → *Browse local files*)
* extracts the map textures and icons from **your own** copy of the game (read-only)
* reads your most recently played world and opens the map in your browser

After that, `Start-Map-Viewer.bat` opens the map in a few seconds. Close its window to stop the viewer.

> Windows may show *"Windows protected your PC"* for a downloaded .bat file. Click **More info → Run anyway**.
> The script is plain text: open it in Notepad to see exactly what it does.

### Linux / macOS
```bash
sh start.sh
```
You need Python 3.10+. The Steam library is found automatically (`~/.steam`, `~/.local/share/Steam`, Flatpak,
`~/Library/Application Support/Steam`). If it is not found, setup asks for the game folder.

---

## Screenshots

*(Taken in privacy mode, so world names show as "World N".)*

**The whole world:** biomes, set pieces, bosses, wormhole links (pink) and cave entrances.
![Surface overview](docs/screenshots/surface.jpg)

**The Caves:** Ruins, Atrium, Archive, Lunar Grotto, mushtree forests. Switch with ☀ Surface / ⛏ Caves at the top right.
![Caves overview](docs/screenshots/caves.jpg)

**Search as you type:** names, aliases, typos, plurals, coordinates (`120, -340`).
![Search suggestions](docs/screenshots/search-suggestions.jpg)

**Search results:** every match is highlighted and the map fits them. *▼ list locations* lists each one with coordinates.
![Search results](docs/screenshots/search-results.jpg)

**Search reaches the other shard:** typing *ancient guardian* on the Surface jumps into the Caves' Labyrinth.
![Search into the Caves](docs/screenshots/search-caves.jpg)

**Info panel:** click any icon. Sinkholes show where they lead, with a **Go down ⬇** button to their stairs in the Caves.
![Info panel](docs/screenshots/info-panel.jpg)

**Bosses:** what is saved in the world, which spawn structures exist, and what lives in the other shard.
![Bosses tab](docs/screenshots/bosses.jpg)

**Layers:** turn categories, biome names, borders and links on or off, and change the icon size.
![Layers](docs/screenshots/layers.jpg)

---

## Switching maps (opening another world)

![Open a world](docs/screenshots/open-world.jpg)

1. Click the **world name** in the top-right card (here *World 4 ▾*).
2. Pick any world from **Worlds on this PC**. All your DST worlds are listed: normal, OneDrive, beta branch, and
   dedicated servers in `~/.klei`.
3. **Or paste a folder path** and press **Open**. This can be a `Cluster_N` folder, its `Master` / `Caves` folder, or any
   file inside it. Copied backups, dedicated-server clusters and worlds from friends work too.

The map switches in a few seconds and remembers your choice for next time. Use **☀ Surface / ⛏ Caves** to change shard.
Tick **Hide world & player names** at the bottom of that menu for privacy mode, or open the page with `?private=1`.

Custom and modded worlds work because everything is read from the save itself: tiles, worldgen rooms and objects.
Objects added by mods appear in the *Modded* category under their prefab name.

## Scripts

| Script | What it does |
|---|---|
| `Start-Map-Viewer.bat` | **The only one you need.** First run: full setup. After that: starts the viewer at http://localhost:8765 (or the next free port). |
| `start.sh` | The same for Linux / macOS. |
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
  copy of the game into `web/public/icons` and `data/`. Both are git-ignored. (The screenshots in `docs/` show game art for illustration only.)
* Your markers live in `data/user.db`, stored per world, and are never touched by refreshes.

## Tests

`python tests/validate_world.py` (with the viewer running) checks the imported world against the raw save:
coordinates on land and ocean tiles, rendered orientation, counts, search, wormhole and cave links, and the API.

See [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

## License

Code: MIT (see [LICENSE](LICENSE)). Fonts: Open Sans, Stint Ultra Condensed and Bellefair (SIL Open Font License).
*Don't Starve Together* and its art are © Klei Entertainment. This is an unofficial fan tool, not affiliated with Klei.
