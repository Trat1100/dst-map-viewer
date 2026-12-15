import { useEffect, useMemo, useState } from "react";
import { api, fmtCoord, fmtTime, iconUrl } from "../api";
import type { Ctx, Selection } from "../App";
import { CATEGORY_COLORS, CATEGORY_ORDER, CATEGORY_MIN_ZOOM } from "../crs";
import type { Marker, SearchGroup, SearchResponse, Status } from "../types";
import { CAT_NAMES } from "./Results";

type Props = {
  ctx: Ctx;
  tab: string;
  setTab: (t: string) => void;
  search: SearchResponse | null;
  selections: Selection[];
  selectGroup: (g: SearchGroup, exclusive: boolean, fit: boolean) => void;
  clearSelections: () => void;
  onlyResults: boolean;
  setOnlyResults: (b: boolean) => void;
  hiddenCats: Set<string>;
  setHiddenCats: (s: Set<string>) => void;
  hiddenPrefabs: Set<string>;
  setHiddenPrefabs: (s: Set<string>) => void;
  layers: { terrain: boolean; boundaries: boolean; biomeLabels: boolean; links: boolean; markers: boolean };
  setLayers: (l: any) => void;
  heatPrefabs: string[];
  setHeatPrefabs: (p: string[]) => void;
  markers: Marker[];
  reloadMarkers: () => void;
  openEntity: (id: number, fly?: boolean) => void;
  fitPoints: (pts: { x: number; z: number }[]) => void;
  measure: { x: number; z: number }[];
  setMeasure: (m: { x: number; z: number }[]) => void;
  tool: string;
  setTool: (t: any) => void;
  nearest: { x: number; z: number; rows: any[] } | null;
  findNearest: (x: number, z: number) => void;
  pin: any;
  setPin: (p: any) => void;
  exportPNG: () => void;
  shareLink: () => void;
  iconScale: number;
  setIconScale: (n: number) => void;
  status: Status | null;
  notify: (t: string) => void;
  setHighlightBiome: (b: string | null) => void;
  highlightBiome: string | null;
  switchShard: (s: string) => void;
};

export function shardName(s?: string) {
  return s === "Master" ? "Surface" : s || "";
}

const TABS = [
  ["layers", "Layers"],
  ["legend", "Legend"],
  ["bosses", "Bosses"],
  ["stats", "Stats"],
  ["markers", "Markers"],
  ["tools", "Tools"],
];

export function Sidebar(p: Props & { close: () => void }) {
  Object.assign(CAT_NAMES, p.ctx.world.categories);
  return (
    <div className="sidebar drawer">
      <div className="drawer-head">
        <span className="brand-small">DST Map Viewer</span>
        <button className="x" title="Close" onClick={p.close}>×</button>
      </div>
      <div className="tabs">
        {TABS.map(([k, l]) => (
          <button key={k} className={p.tab === k ? "on" : ""} onClick={() => p.setTab(k)}>
            {l}
          </button>
        ))}
      </div>
      <div className="tabbody">
        {p.tab === "layers" && <Layers {...p} />}
        {p.tab === "legend" && <Legend {...p} />}
        {p.tab === "bosses" && <Bosses {...p} />}
        {p.tab === "stats" && <Stats {...p} />}
        {p.tab === "markers" && <Markers {...p} />}
        {p.tab === "tools" && <Tools {...p} />}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
function Layers(p: Props) {
  const { world } = p.ctx;
  const [filter, setFilter] = useState("");
  const [openCat, setOpenCat] = useState<string | null>(null);
  const byCat = useMemo(() => {
    const m: Record<string, typeof world.prefabs> = {};
    world.prefabs.forEach((pf) => (m[pf.category] ||= []).push(pf));
    return m;
  }, [world]);
  const toggleCat = (c: string) => {
    const s = new Set(p.hiddenCats);
    s.has(c) ? s.delete(c) : s.add(c);
    p.setHiddenCats(s);
  };
  const togglePf = (pf: string) => {
    const s = new Set(p.hiddenPrefabs);
    s.has(pf) ? s.delete(pf) : s.add(pf);
    p.setHiddenPrefabs(s);
  };
  const L = p.layers;
  const lt = (k: keyof typeof L) => p.setLayers({ ...L, [k]: !L[k] });
  return (
    <div>
      <h4>Map layers</h4>
      <div className="toggles">
        <label><input type="checkbox" checked={L.terrain} onChange={() => lt("terrain")} /> Terrain</label>
        <label><input type="checkbox" checked={L.boundaries} onChange={() => lt("boundaries")} /> Biome boundaries</label>
        <label><input type="checkbox" checked={L.biomeLabels} onChange={() => lt("biomeLabels")} /> Biome names</label>
        <label><input type="checkbox" checked={L.links} onChange={() => lt("links")} /> Wormhole / tentacle links</label>
        <label><input type="checkbox" checked={L.markers} onChange={() => lt("markers")} /> Custom markers</label>
        <label><input type="checkbox" checked={p.onlyResults} onChange={(e) => p.setOnlyResults(e.target.checked)} /> Only search results</label>
      </div>
      <div className="slider">
        Icon size <input type="range" min={0.6} max={1.8} step={0.1} value={p.iconScale} onChange={(e) => p.setIconScale(parseFloat(e.target.value))} />
      </div>
      <h4>
        Entity categories{" "}
        <span className="muted small">(small objects appear as you zoom in)</span>
      </h4>
      <div className="btnrow">
        <button onClick={() => p.setHiddenCats(new Set())}>Show all</button>
        <button onClick={() => p.setHiddenCats(new Set(CATEGORY_ORDER))}>Hide all</button>
      </div>
      {CATEGORY_ORDER.filter((c) => byCat[c]).map((c) => (
        <div key={c} className="catrow">
          <div className="cathead">
            <input type="checkbox" checked={!p.hiddenCats.has(c)} onChange={() => toggleCat(c)} />
            <span className="cat-dot" style={{ background: CATEGORY_COLORS[c] }} />
            <span className="cat-name" onClick={() => setOpenCat(openCat === c ? null : c)}>
              {world.categories[c] || c}
            </span>
            <span className="muted small">
              {byCat[c].reduce((a, b) => a + b.count, 0)} · z≥{CATEGORY_MIN_ZOOM[c] ?? 4}
            </span>
            <button className="tiny" onClick={() => setOpenCat(openCat === c ? null : c)}>{openCat === c ? "▲" : "▼"}</button>
          </div>
          {openCat === c && (
            <div className="pflist">
              <input className="filter" placeholder="filter…" value={filter} onChange={(e) => setFilter(e.target.value)} />
              {byCat[c]
                .filter((pf) => !filter || (pf.name + pf.prefab).toLowerCase().includes(filter.toLowerCase()))
                .map((pf) => (
                  <label key={pf.prefab} className="pfrow">
                    <input type="checkbox" checked={!p.hiddenPrefabs.has(pf.prefab)} onChange={() => togglePf(pf.prefab)} />
                    {pf.icon ? <img src={iconUrl(pf.icon)!} /> : <span className="cat-dot" style={{ background: CATEGORY_COLORS[c] }} />}
                    <span>{pf.name}</span>
                    <span className="muted small">{pf.count}</span>
                  </label>
                ))}
            </div>
          )}
        </div>
      ))}
    </div>
  );
}

// ---------------------------------------------------------------------------
function Legend(p: Props) {
  const { world } = p.ctx;
  const tiles = Object.entries(world.tile_counts).sort((a, b) => b[1] - a[1]);
  const biomes = useMemo(() => {
    const m: Record<string, number> = {};
    world.regions.forEach((r) => (m[r.biome] = (m[r.biome] || 0) + r.tiles));
    return Object.entries(m).sort((a, b) => b[1] - a[1]);
  }, [world]);
  return (
    <div>
      <h4>Biomes <span className="muted small">(click to highlight)</span></h4>
      {biomes.map(([b, n]) => (
        <div key={b} className={`rowbtn ${p.highlightBiome === b ? "sel" : ""}`} onClick={() => p.setHighlightBiome(p.highlightBiome === b ? null : b)}>
          <span>{b}</span>
          <span className="muted small">{n} tiles</span>
        </div>
      ))}
      <h4>Terrain types</h4>
      {tiles.map(([t, n]) => (
        <div key={t} className="legrow">
          <span>{world.tile_names[t] || t}</span>
          <span className="muted small">{n} tiles</span>
        </div>
      ))}
      <h4>Marker categories</h4>
      {CATEGORY_ORDER.map((c) => (
        <div key={c} className="legrow">
          <span>
            <span className="cat-dot" style={{ background: CATEGORY_COLORS[c] }} /> {world.categories[c]}
          </span>
        </div>
      ))}
      <p className="muted small">
        Icons are the game’s own minimap/inventory images. Objects without any game icon are drawn as coloured dots. A number badge means
        several objects of the same type are grouped at this zoom level. A yellow ring marks selected search results; dashed pink curves
        link paired wormholes.
      </p>
      <p className="muted small">Map orientation: in-game camera heading 0° (screen right = +Z, screen down = +X).</p>
    </div>
  );
}

// ---------------------------------------------------------------------------
function Bosses(p: Props) {
  const { world, prefabInfo } = p.ctx;
  const statusText: Record<string, string> = {
    present: "Saved in the world",
    spawner: "Spawn structure found",
    absent: "Not in this snapshot",
    other_shard: "In the other shard",
  };
  const here = world.bosses.filter((b) => b.status !== "other_shard");
  const elsewhere = world.bosses.filter((b) => b.status === "other_shard");
  return (
    <div>
      <p className="muted small">
        Distinguishes bosses that are physically saved in the world, permanent spawn structures, and bosses that only appear under
        certain conditions.
      </p>
      {[...here, ...elsewhere].map((b) => (
        <div key={b.key} className={`boss boss-${b.status}`}>
          <div className="boss-head">
            <b>{b.name}</b>{" "}
            {b.status === "other_shard" ? (
              <button className="tag tag-other" onClick={() => b.other_shard && p.switchShard(b.other_shard)}>
                {b.other_status ? `${b.other_status === "present" ? "Saved" : "Spawner"} in ${shardName(b.other_shard)} ↗` : `${shardName(b.other_shard)} only`}
              </button>
            ) : (
              <span className={`tag tag-${b.status}`}>{statusText[b.status]}</span>
            )}
          </div>
          <div className="muted small">{b.note}</div>
          {[...b.present, ...b.spawner_found].map((x) => (
            <div key={x.prefab} className="rowbtn" onClick={() => {
              const pf = prefabInfo[x.prefab];
              p.selectGroup({ shard: p.ctx.shard, type: "prefab", target: x.prefab, score: 100, matched: x.prefab, label: pf?.name, icon: pf?.icon, count: pf?.count, category: pf?.category }, true, true);
            }}>
              {prefabInfo[x.prefab]?.icon && <img src={iconUrl(prefabInfo[x.prefab].icon)!} />}
              <span>{prefabInfo[x.prefab]?.name || x.prefab}</span>
              <span className="muted small">×{x.count}</span>
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}

// ---------------------------------------------------------------------------
function Stats(p: Props) {
  const { world, shard } = p.ctx;
  const [st, setSt] = useState<any>(null);
  const [biome, setBiome] = useState<string>("");
  useEffect(() => {
    api.stats(shard).then(setSt);
  }, [shard]);
  const top = (cat: string) => world.prefabs.filter((x) => x.category === cat).slice(0, 25);
  return (
    <div>
      <h4>World</h4>
      <table className="kv">
        <tbody>
          <tr><td>Size</td><td>{world.width}×{world.height} tiles ({world.width * 4}×{world.height * 4} units)</td></tr>
          <tr><td>Saved entities</td><td>{world.n_entities.toLocaleString()}</td></tr>
          <tr><td>Items in containers</td><td>{world.n_stored}</td></tr>
          <tr><td>Entity types</td><td>{world.prefabs.length}</td></tr>
          <tr><td>Biome areas</td><td>{world.regions.length}</td></tr>
          <tr><td>Game build</td><td>{world.meta.build_version}</td></tr>
        </tbody>
      </table>
      {st && (
        <>
          <h4>By category</h4>
          {st.categories.map((c: any) => (
            <Bar key={c.category} label={world.categories[c.category] || c.category} n={c.n} max={st.categories[0].n} color={CATEGORY_COLORS[c.category]} />
          ))}
          <h4>Resources</h4>
          {top("resource").map((x) => (
            <Bar key={x.prefab} label={x.name} n={x.count} max={top("resource")[0]?.count || 1} icon={x.icon} color="#95de64" />
          ))}
          <h4>Creatures</h4>
          {top("creature").map((x) => (
            <Bar key={x.prefab} label={x.name} n={x.count} max={top("creature")[0]?.count || 1} icon={x.icon} color="#ff9c6e" />
          ))}
          <h4>By biome</h4>
          <select value={biome} onChange={(e) => setBiome(e.target.value)}>
            <option value="">— choose a biome —</option>
            {[...new Set(st.by_biome.map((r: any) => r.biome))].filter(Boolean).sort().map((b: any) => (
              <option key={b}>{b}</option>
            ))}
          </select>
          {biome &&
            st.by_biome
              .filter((r: any) => r.biome === biome)
              .sort((a: any, b: any) => b.n - a.n)
              .map((r: any) => <Bar key={r.category} label={world.categories[r.category] || r.category} n={r.n} max={1 + Math.max(...st.by_biome.filter((q: any) => q.biome === biome).map((q: any) => q.n))} color={CATEGORY_COLORS[r.category]} />)}
          {st.stored.length > 0 && (
            <>
              <h4>Stored items (all containers)</h4>
              {st.stored.slice(0, 30).map((s: any) => (
                <div key={s.prefab} className="legrow">
                  <span>{s.name || s.prefab}</span>
                  <span className="muted small">{s.total} in {s.containers}</span>
                </div>
              ))}
            </>
          )}
        </>
      )}
    </div>
  );
}

function Bar({ label, n, max, color, icon }: { label: string; n: number; max: number; color?: string; icon?: string | null }) {
  return (
    <div className="bar">
      <span className="bar-label">
        {icon && <img src={iconUrl(icon)!} />}
        {label}
      </span>
      <span className="bar-track">
        <span className="bar-fill" style={{ width: `${(100 * n) / max}%`, background: color || "#888" }} />
      </span>
      <span className="bar-n">{n}</span>
    </div>
  );
}

// ---------------------------------------------------------------------------
function Markers(p: Props) {
  const [editing, setEditing] = useState<Marker | null>(null);
  const cols = useMemo(() => {
    const m: Record<string, Marker[]> = {};
    p.markers.forEach((mk) => (m[mk.collection || "Default"] ||= []).push(mk));
    return m;
  }, [p.markers]);
  return (
    <div>
      <p className="muted small">Markers are stored separately from world data and survive every refresh.</p>
      <div className="btnrow">
        <button onClick={() => p.setTool("marker")}>📍 Click map to add</button>
        <a className="btn" href="/api/markers/export">Export JSON</a>
        <label className="btn">
          Import JSON
          <input
            type="file"
            accept=".json"
            hidden
            onChange={async (e) => {
              const f = e.target.files?.[0];
              if (!f) return;
              await api.importMarkers(JSON.parse(await f.text()));
              p.reloadMarkers();
            }}
          />
        </label>
      </div>
      {Object.entries(cols).map(([c, ms]) => (
        <div key={c}>
          <h4>{c} <span className="muted small">({ms.length})</span></h4>
          {ms.map((m) => (
            <div key={m.id} className="rowbtn">
              <span className="cat-dot" style={{ background: m.color }} />
              <span onClick={() => p.fitPoints([m])}>{m.name}</span>
              <span className="muted small">{fmtCoord(m.x)}, {fmtCoord(m.z)}</span>
              <button className="tiny" onClick={() => setEditing({ ...m })}>✎</button>
              <button className="tiny" onClick={async () => { if (confirm(`Delete marker "${m.name}"?`)) { await api.delMarker(m.id!); p.reloadMarkers(); } }}>🗑</button>
            </div>
          ))}
        </div>
      ))}
      {editing && (
        <div className="editbox">
          <label>Name <input value={editing.name} onChange={(e) => setEditing({ ...editing, name: e.target.value })} /></label>
          <label>Collection <input value={editing.collection} onChange={(e) => setEditing({ ...editing, collection: e.target.value })} /></label>
          <label>Colour <input type="color" value={editing.color} onChange={(e) => setEditing({ ...editing, color: e.target.value })} /></label>
          <label>X <input type="number" value={editing.x} onChange={(e) => setEditing({ ...editing, x: parseFloat(e.target.value) })} /></label>
          <label>Z <input type="number" value={editing.z} onChange={(e) => setEditing({ ...editing, z: parseFloat(e.target.value) })} /></label>
          <label>Note <textarea value={editing.note} onChange={(e) => setEditing({ ...editing, note: e.target.value })} /></label>
          <div className="btnrow">
            <button onClick={async () => { await api.editMarker(editing); setEditing(null); p.reloadMarkers(); }}>Save</button>
            <button onClick={() => setEditing(null)}>Cancel</button>
          </div>
        </div>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
function Tools(p: Props) {
  const { world } = p.ctx;
  const [gx, setGx] = useState("");
  const [gz, setGz] = useState("");
  let dist = 0;
  for (let i = 1; i < p.measure.length; i++) dist += Math.hypot(p.measure[i].x - p.measure[i - 1].x, p.measure[i].z - p.measure[i - 1].z);
  const heatOpts = world.prefabs.filter((x) => x.count >= 5 && x.category !== "marker").slice(0, 120);
  return (
    <div>
      <h4>Distance measurement</h4>
      <div className="btnrow">
        <button className={p.tool === "measure" ? "on" : ""} onClick={() => p.setTool(p.tool === "measure" ? "none" : "measure")}>
          {p.tool === "measure" ? "Stop measuring" : "📏 Measure (click points)"}
        </button>
        <button onClick={() => p.setMeasure([])}>Clear</button>
      </div>
      {p.measure.length > 1 && (
        <div className="measure">
          Straight-line distance: <b>{dist.toFixed(1)}</b> units ({(dist / 4).toFixed(1)} tiles)
          <div className="muted small">
            ≈ {(dist / 6).toFixed(0)} s walking at base speed (6 units/s). This is a straight line — the real path may be longer because of
            ocean, cliffs and obstacles.
          </div>
        </div>
      )}
      <h4>Go to coordinates</h4>
      <div className="btnrow">
        <input placeholder="X" value={gx} onChange={(e) => setGx(e.target.value)} style={{ width: 80 }} />
        <input placeholder="Z" value={gz} onChange={(e) => setGz(e.target.value)} style={{ width: 80 }} />
        <button
          onClick={() => {
            const x = parseFloat(gx), z = parseFloat(gz);
            if (isNaN(x) || isNaN(z)) return;
            p.setPin({ x, z });
            p.fitPoints([{ x, z }]);
          }}
        >
          Go
        </button>
        {p.pin && <button onClick={() => p.findNearest(p.pin.x, p.pin.z)}>Nearest from pin</button>}
      </div>
      <h4>Nearest entities</h4>
      <p className="muted small">Right-click anywhere on the map → “Nearest entities from here”.</p>
      {p.nearest && (
        <div>
          <div className="muted small">From X {fmtCoord(p.nearest.x)}, Z {fmtCoord(p.nearest.z)} (straight-line):</div>
          {p.nearest.rows.map((r) => (
            <div key={r.id} className="rowbtn" onClick={() => p.openEntity(r.id, true)}>
              <span>{r.name}</span>
              <span className="muted small">{r.dist.toFixed(1)} u · {r.biome}</span>
            </div>
          ))}
        </div>
      )}
      <h4>Resource density heatmap</h4>
      <select
        value=""
        onChange={(e) => e.target.value && p.setHeatPrefabs([...new Set([...p.heatPrefabs, e.target.value])])}
      >
        <option value="">+ add a type to the heatmap…</option>
        <option value="cat:resource">All natural resources</option>
        <option value="cat:creature">All creatures</option>
        {heatOpts.map((x) => (
          <option key={x.prefab} value={x.prefab}>
            {x.name} ({x.count})
          </option>
        ))}
      </select>
      {p.heatPrefabs.length > 0 && (
        <div className="btnrow">
          {p.heatPrefabs.map((h) => (
            <span key={h} className="chip" onClick={() => p.setHeatPrefabs(p.heatPrefabs.filter((x) => x !== h))}>
              {h.startsWith("cat:") ? world.categories[h.slice(4)] : p.ctx.prefabInfo[h]?.name || h} ×
            </span>
          ))}
        </div>
      )}
      <h4>Export & share</h4>
      <div className="btnrow">
        <button onClick={p.exportPNG}>🖼 Current view → PNG</button>
        <button onClick={p.shareLink}>🔗 Copy map link</button>
      </div>
      <div className="muted small">
        Full-world high-resolution PNGs (8K / 16K) are in the <code>exports</code> folder of the app (create/update with Export-Maps.bat):
        <div className="btnrow">
          <a className="btn" href={`/exports/${p.ctx.shard}_8k.png`} target="_blank">8K PNG</a>
          <a className="btn" href={`/exports/${p.ctx.shard}_16k.png`} target="_blank">16K PNG</a>
        </div>
      </div>
    </div>
  );
}
