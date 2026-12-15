import { fmtCoord, fmtTime, iconUrl } from "../api";
import type { Ctx } from "../App";
import type { Entity, EntityDetail } from "../types";

function PropTree({ v }: { v: any }) {
  if (v === null || v === undefined) return <span className="muted">—</span>;
  if (typeof v !== "object") return <span className="pv">{String(v)}</span>;
  if (Array.isArray(v))
    return (
      <span className="pv">
        [{v.slice(0, 12).map((x, i) => (
          <span key={i}>
            {i > 0 && ", "}
            {typeof x === "object" ? JSON.stringify(x) : String(x)}
          </span>
        ))}
        {v.length > 12 && ` … +${v.length - 12}`}]
      </span>
    );
  return (
    <div className="ptree">
      {Object.entries(v).map(([k, x]) => (
        <div key={k} className="prow">
          <span className="pk">{k}</span>
          {typeof x === "object" && x !== null && !Array.isArray(x) ? <PropTree v={x} /> : <PropTree v={x} />}
        </div>
      ))}
    </div>
  );
}

export function EntityPanel(props: {
  ctx: Ctx;
  detail: EntityDetail | null;
  cluster: Entity[] | null;
  close: () => void;
  openEntity: (id: number, fly?: boolean) => void;
  selectPrefab: (prefab: string) => void;
  hidePrefab: (prefab: string) => void;
  addMarker: (name: string, x: number, z: number) => void;
  center: (x: number, z: number) => void;
  notify: (t: string) => void;
}) {
  const { detail: d, cluster } = props;
  const info = props.ctx.prefabInfo;
  if (cluster) {
    return (
      <div className="panel right">
        <div className="panel-head">
          <b>{cluster.length} entities here</b>
          <button className="x" onClick={props.close}>×</button>
        </div>
        <div className="panel-body">
          {cluster.slice(0, 300).map((e) => (
            <div key={e.id} className="rowbtn" onClick={() => props.openEntity(e.id, true)}>
              {info[e.prefab]?.icon && <img src={iconUrl(info[e.prefab].icon)!} />}
              <span>{info[e.prefab]?.name || e.prefab}</span>
              <span className="muted small">
                {fmtCoord(e.x)}, {fmtCoord(e.z)}
              </span>
            </div>
          ))}
        </div>
      </div>
    );
  }
  if (!d) return null;
  const linkOther = d.links[0] ? (d.links[0].a === d.id ? { id: d.links[0].b, x: d.links[0].bx, z: d.links[0].bz } : { id: d.links[0].a, x: d.links[0].ax, z: d.links[0].az }) : null;
  return (
    <div className="panel right">
      <div className="panel-head">
        <div className="ent-title">
          {d.icon && <img className="big-icon" src={iconUrl(d.icon)!} />}
          <div>
            <div className="ent-name">{d.name || d.prefab}</div>
            <div className="muted small">
              <code>{d.prefab}</code> · {d.category_label}
              {d.modded ? " · modded" : ""}
            </div>
          </div>
        </div>
        <button className="x" onClick={props.close}>×</button>
      </div>
      <div className="panel-body">
        <table className="kv">
          <tbody>
            <tr><td>X</td><td><b>{fmtCoord(d.x)}</b></td></tr>
            <tr><td>Z</td><td><b>{fmtCoord(d.z)}</b></td></tr>
            <tr><td>Shard</td><td>{d.shard === "Master" ? "Surface" : d.shard}</td></tr>
            <tr><td>Biome</td><td>{d.biome || "—"}</td></tr>
            <tr><td>Ground</td><td>{d.tile ? props.ctx.world.tile_names[d.tile] || d.tile : "—"}{d.ocean ? " (ocean)" : ""}</td></tr>
            {d.uid != null && <tr><td>Save ID</td><td>{d.uid}</td></tr>}
            {d.skin && <tr><td>Skin</td><td>{d.skin}</td></tr>}
            <tr><td>Same type</td><td>{d.count} in this world</td></tr>
            <tr><td>Snapshot</td><td>{fmtTime(d.snapshot_time)}</td></tr>
          </tbody>
        </table>
        {(d.category === "creature" || d.category === "player" || d.category === "boss") && (
          <div className="note">Position is the last saved location in the snapshot, not live.</div>
        )}
        {linkOther && (
          <div className="linkbox">
            🌀 {d.prefab.startsWith("tentacle_pillar") ? "Connected Big Tentacle" : "Connected wormhole"} at {fmtCoord(linkOther.x)}, {fmtCoord(linkOther.z)}{" "}
            <button onClick={() => props.openEntity(linkOther.id, true)}>Go to exit</button>
          </div>
        )}
        {d.migrator && (
          <div className="linkbox cave">
            {d.migrator.target ? (
              <>
                {d.shard === "Master" ? "⬇ Leads down to the Caves" : "⬆ Leads up to the Surface"}: arrives at{" "}
                <b>{props.ctx.world.prefabs.find((x) => x.prefab === d.migrator!.target!.prefab)?.name || (d.migrator.target.shard === "Master" ? "the sinkhole" : "the stairs")}</b>{" "}
                (X {fmtCoord(d.migrator.target.x)}, Z {fmtCoord(d.migrator.target.z)}).
                <div className="btnrow">
                  <button onClick={() => props.openEntity(d.migrator!.target!.id, true)}>
                    {d.migrator.target.shard === "Master" ? "Go up ⬆" : "Go down ⬇"}
                  </button>
                </div>
              </>
            ) : (
              <>
                🕳 Portal #{d.migrator.portal_id} → shard {d.migrator.linked_world}. Its other end is not in the saved shards of this world.
              </>
            )}
          </div>
        )}
        <div className="btnrow">
          <button onClick={() => { navigator.clipboard.writeText(`${fmtCoord(d.x)}, ${fmtCoord(d.z)}`); props.notify("Coordinates copied"); }}>📋 Copy coords</button>
          <button onClick={() => props.center(d.x, d.z)}>🎯 Center</button>
          <button onClick={() => props.addMarker(d.name || d.prefab, d.x, d.z)}>📍 Marker</button>
          <button onClick={() => props.selectPrefab(d.prefab)}>👁 Show all of type</button>
          <button onClick={() => props.hidePrefab(d.prefab)}>🚫 Hide this type</button>
          {d.wiki && (
            <a className="btn" href={d.wiki} target="_blank" rel="noreferrer">
              📖 Wiki
            </a>
          )}
        </div>
        {d.contents.length > 0 && (
          <>
            <h4>Contents ({d.contents.length} slots)</h4>
            <div className="contents">
              {d.contents.map((c, i) => (
                <div key={i} className="slot" title={c.prefab}>
                  {c.icon ? <img src={iconUrl(c.icon)!} /> : <span className="muted small">{c.prefab}</span>}
                  <span className="slot-n">{c.stack > 1 ? c.stack : ""}</span>
                  <span className="slot-name">{c.name || c.prefab}</span>
                </div>
              ))}
            </div>
          </>
        )}
        {Object.keys(d.props).length > 0 && (
          <>
            <h4>Saved properties</h4>
            <PropTree v={d.props} />
          </>
        )}
      </div>
    </div>
  );
}
