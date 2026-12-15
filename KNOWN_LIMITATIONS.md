# Known limitations

These are the real technical limits. Nothing here is papered over with generated data.

## Scope
* **Surface (Master) and Caves** are imported. Other shards a modded cluster may have (extra shard folders) are
  imported too and shown as their own shard. Their biome names fall back to turf names.
* A sinkhole or stairs whose partner shard is not saved in the cluster (for example a surface-only world with caves disabled)
  shows its portal number only.

## Snapshot, not live
* Everything is the state of the **last save** DST wrote (the game saves at the start of each day and when the server shuts down).
  Creatures, players and dropped items show their **last saved position**.
* Some objects are never written to the save (temporary effects, projectiles, things in unloaded/“sleeping” form that the
  game regenerates). Bosses that are not physically spawned (Deerclops, Bearger, Treeguards, Lord of the Fruit Flies)
  have no location. The Bosses tab explains how each one appears.
* Dragonfly is saved *inside* its spawner (`childreninside = 1`), so the spawner location is shown.

## Rendering
* Terrain is reconstructed from the saved tile grid with the game's own minimap textures and render order. Edge blending
  imitates the in-game minimap but is not pixel-identical to Klei's shader.
* Orientation equals the in-game map at **camera heading 0°**. The default 45° camera view is the same map rotated 45°.
  The web map does not rotate.
* Native tile detail ends at zoom 6 (8 px per world unit). Deeper zoom scales those tiles.
* Some creatures have no minimap or inventory image in the game files (e.g. Volt Goat, Pig Man). They use the closest
  related original game image (horn, pig skin, …), or a coloured dot when no sensible image exists (spawn-point markers, decals).
* The in-game **fog of war** (explored areas) is not applied. The whole saved world is shown.

## Search and data
* Categories are derived automatically from the game's prefab definitions (tags, components, recipes) plus curated rules
  for important landmarks. A few edge cases may sit in a neighbouring category (e.g. a natural Pig House vs. a
  player-built one cannot be told apart from the save: both are "Pig House").
* "Player structures" are prefabs that have a crafting recipe. Naturally generated craftable objects (Pig Houses,
  Merm Houses) are shown under creature homes.
* Biome names come from worldgen room names. Regions that worldgen labels generically (`Blank`, `BGNoise`) are named by
  their dominant turf. Biome areas are based on turf tiles, so player-placed turf is reported as its turf type.
* Wiki links are attached only when the wiki API confirmed the page exists. Pure markers/spawners have none.
* **Modded entities:** prefabs that exist in the save but not in the base game are put in the *Modded* category with
  their raw prefab name. Mod assets (icons, names) are not loaded. Modded turf types are drawn as a neutral ground colour.
* **Distances** are straight-line. Walking distance (pathing around ocean, cliffs and walls) is not computed. The tool
  says so and gives a base-speed time estimate only.

## Research
* External exporters and libraries from GitHub or the Klei forums were not used. The save format is plain Lua, so the
  installed game's own scripts were used as the authoritative reference instead.

## Environment
* The site is local only (127.0.0.1). The "share link" is a local URL that works on this PC while the viewer runs.
* Rebuilding the web front-end needs Node.js. Running the viewer needs only Python.
* Opening a world takes a few seconds (parse + index). Terrain tiles are rendered on demand the first time they are viewed, then cached.
