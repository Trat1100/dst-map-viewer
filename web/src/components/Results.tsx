import { useEffect, useState } from "react";
import { api, fmtCoord, iconUrl } from "../api";
import type { Ctx, Selection } from "../App";
import { CATEGORY_COLORS } from "../crs";
import type { SearchGroup, SearchResponse } from "../types";

type Props = {
  ctx: Ctx;
  search: SearchResponse;
  selections: Selection[];
  selectGroup: (g: SearchGroup, exclusive: boolean, fit: boolean) => void;
  clearSelections: () => void;
  onlyResults: boolean;
  setOnlyResults: (b: boolean) => void;
  heatPrefabs: string[];
  setHeatPrefabs: (p: string[]) => void;
  openEntity: (id: number, fly?: boolean) => void;
  fitPoints: (pts: { x: number; z: number }[]) => void;
};

// ---------------------------------------------------------------------------
export function Results(p: Props) {
  const s = p.search;
  const [expanded, setExpanded] = useState<string | null>(null);
  const [detailRows, setDetailRows] = useState<any>(null);
  const sel = new Set(p.selections.map((x) => x.key));
  const { world, shard } = p.ctx;
  void fmtCoord;

  useEffect(() => {
    setExpanded(null);
  }, [s]);

  const expand = async (g: SearchGroup) => {
    const key = `${g.shard}:${g.type}:${g.target}`;
    if (expanded === key) {
      setExpanded(null);
      return;
    }
    setExpanded(key);
    if (g.type === "prefab" || g.type === "stored") setDetailRows(await api.prefab(g.shard, g.prefab || g.target));
    else setDetailRows(null);
  };

  return (
    <div>
      <div className="res-head">
        <span>
          <b>{s.results.filter((r) => (r.count ?? 0) > 0).length}</b> results for “{s.query}”
        </span>
        <span className="res-actions">
          <a href={`/api/export/search?q=${encodeURIComponent(s.query)}&shard=${shard}&fmt=csv`}>CSV</a>
          <a href={`/api/export/search?q=${encodeURIComponent(s.query)}&shard=${shard}&fmt=json`}>JSON</a>
        </span>
      </div>
      {s.notes.map((n, i) => (
        <div key={i} className={`note note-${n.kind}`}>
          {n.text}
        </div>
      ))}
      <div className="res-opts">
        <label>
          <input type="checkbox" checked={p.onlyResults} onChange={(e) => p.setOnlyResults(e.target.checked)} /> Hide everything except selected results
        </label>
        {p.selections.length > 0 && <button onClick={p.clearSelections}>Clear selection ({p.selections.length})</button>}
      </div>
      {s.results.map((g) => {
        const key = `${g.shard}:${g.type}:${g.target}`;
        const none = (g.count ?? 0) === 0;
        const other = g.shard !== shard;
        return (
          <div key={key} className={`res ${sel.has(key) ? "sel" : ""} ${none ? "none" : ""}`}>
            <div
              className="res-main"
              onClick={(e) => !none && p.selectGroup(g, !(e.ctrlKey || e.metaKey || e.shiftKey), true)}
              title="Click: show on map · Ctrl+click: add to selection"
            >
              <input
                type="checkbox"
                checked={sel.has(key)}
                disabled={none}
                onClick={(e) => e.stopPropagation()}
                onChange={() => p.selectGroup(g, false, !sel.has(key))}
              />
              {g.icon ? <img src={iconUrl(g.icon)!} /> : <span className="cat-dot" style={{ background: CATEGORY_COLORS[g.category || ""] || "#999" }} />}
              <div className="res-text">
                <div className="res-label">
                  {g.label || g.target}
                  {other && <span className="shard-badge" title="In the other shard — click to go there">{g.shard === "Master" ? "Surface" : g.shard} ↗</span>}
                </div>
                <div className="muted small">
                  {typeLabel(g)}
                  {g.prefab && g.type === "prefab" ? ` · ${g.prefab}` : ""}
                  {g.matched && g.label && g.matched.toLowerCase() !== g.label.toLowerCase() ? ` · matched “${g.matched}”` : ""}
                </div>
              </div>
              <div className="res-count">{none ? <span className="muted small">none saved</span> : countLabel(g)}</div>
            </div>
            {!none && !other && (
              <div className="res-more">
                <button onClick={() => expand(g)}>{expanded === key ? "▲ hide list" : "▼ list locations"}</button>
                {g.wiki && (
                  <a href={g.wiki} target="_blank" rel="noreferrer">
                    wiki
                  </a>
                )}
                {(g.type === "prefab" || g.type === "category") && (
                  <button onClick={() => p.setHeatPrefabs(p.heatPrefabs.includes(heatKey(g)) ? p.heatPrefabs.filter((x) => x !== heatKey(g)) : [...p.heatPrefabs, heatKey(g)])}>
                    {p.heatPrefabs.includes(heatKey(g)) ? "heatmap off" : "heatmap"}
                  </button>
                )}
              </div>
            )}
            {expanded === key && (
              <div className="res-list">
                {g.type === "landmark" && (
                  <div className="rowbtn" onClick={() => p.selectGroup(g, true, true)}>
                    Centre {fmtCoord(g.x!)}, {fmtCoord(g.z!)} · {g.biome || ""} · radius ≈ {Math.round(g.radius!)}
                  </div>
                )}
                {g.type === "biome" &&
                  world.regions
                    .filter((r) => r.biome === g.target)
                    .sort((a, b) => b.tiles - a.tiles)
                    .map((r) => (
                      <div key={r.id} className="rowbtn" onClick={() => p.fitPoints([{ x: r.minx, z: r.minz }, { x: r.maxx, z: r.maxz }])}>
                        {r.biome} area · {r.tiles} tiles · centre {fmtCoord(r.cx)}, {fmtCoord(r.cz)}
                      </div>
                    ))}
                {detailRows &&
                  detailRows.entities.slice(0, 500).map((e: any) => (
                    <div key={e.id} className="rowbtn" onClick={() => p.openEntity(e.id, true)}>
                      <span>
                        X {fmtCoord(e.x)}, Z {fmtCoord(e.z)}
                      </span>
                      <span className="muted small">{e.biome}</span>
                    </div>
                  ))}
                {detailRows?.entities.length > 500 && <div className="muted small">… {detailRows.entities.length - 500} more (use CSV export)</div>}
                {detailRows?.stored_in?.length > 0 && (
                  <>
                    <div className="muted small sub">Stored in containers / inventories:</div>
                    {detailRows.stored_in.map((c: any) => (
                      <div key={c.container} className="rowbtn" onClick={() => p.openEntity(c.container, true)}>
                        <span>
                          {c.stack}× in {c.container_name}
                        </span>
                        <span className="muted small">
                          {fmtCoord(c.x)}, {fmtCoord(c.z)}
                        </span>
                      </div>
                    ))}
                  </>
                )}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}

function heatKey(g: SearchGroup) {
  return g.type === "category" ? "cat:" + g.target : g.target;
}

function typeLabel(g: SearchGroup) {
  switch (g.type) {
    case "prefab":
      return g.category ? catName(g.category) : "entity";
    case "biome":
      return "Biome";
    case "landmark":
      return g.kind === "island" ? "Island" : g.kind === "biome" ? "Area" : "Location / set piece";
    case "tile":
      return "Terrain type";
    case "category":
      return "Category";
    case "stored":
      return "Item stored in containers";
  }
}

function countLabel(g: SearchGroup) {
  if (g.type === "biome") return `${g.count} area${g.count === 1 ? "" : "s"}`;
  if (g.type === "tile") return `${g.count} tiles`;
  if (g.type === "landmark") return "📍";
  if (g.type === "stored") return `${g.stack} in ${g.count}`;
  return (
    <>
      <b>{g.count}</b>
      {g.stored ? <span className="muted small"> +{g.stored} stored</span> : null}
    </>
  );
}

export const CAT_NAMES: Record<string, string> = {};
function catName(c: string) {
  return CAT_NAMES[c] || c.replace("_", " ");
}

function QuickQ({ q }: { q: string }) {
  return (
    <button className="chip" onClick={() => window.dispatchEvent(new CustomEvent("atlas-search", { detail: q }))}>
      {q}
    </button>
  );
}

