import { useEffect, useState } from "react";
import { api, fmtTime } from "../api";
import type { Ctx } from "../App";
import type { Status } from "../types";
import { privacyOn, setPrivacy } from "../privacy";

const SEASON_ICON: Record<string, string> = { autumn: "🍂", winter: "❄", spring: "🌧", summer: "☀" };

function ago(t?: number) {
  if (!t) return "—";
  const s = Date.now() / 1000 - t;
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  return `${Math.floor(s / 86400)} days ago`;
}

export function TopRight(props: {
  ctx: Ctx;
  status: Status | null;
  shards: string[];
  switchShard: (s: string) => void;
  notify: (t: string) => void;
}) {
  const { world, shard } = props.ctx;
  const st = props.status;
  const [worldsOpen, setWorldsOpen] = useState(false);
  const [clusters, setClusters] = useState<any[]>([]);
  const [path, setPath] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const importing = st?.importing || st?.import.state === "running";
  const m = world.meta_all || {};

  useEffect(() => {
    if (worldsOpen) api.worlds().then((w) => setClusters(w.clusters));
  }, [worldsOpen]);

  const open = async (p: string) => {
    setErr(null);
    try {
      await api.selectWorld(p);
      props.notify("Opening world…");
      setWorldsOpen(false);
      setPath("");
    } catch (ex: any) {
      const msg = String(ex.message || ex).replace(/^\d+\s*/, "");
      try {
        setErr(JSON.parse(msg).detail);
      } catch {
        setErr(msg);
      }
    }
  };

  return (
    <div className="topright">
      <div className="world-card">
        <div className="world-title">
          <button className="world-name" title="Open another world" onClick={() => setWorldsOpen(!worldsOpen)}>
            <span className="world-name-text">{m.cluster_name || "World"}</span> <span className="caret">▾</span>
          </button>
          <span className="day-badge" title={`${world.season}, ${world.phase}`}>
            {SEASON_ICON[world.season] || "◷"} Day {world.day}
          </span>
        </div>
        {props.shards.length > 1 && (
          <div className="shard-switch" role="tablist">
            {props.shards.map((s) => (
              <button key={s} className={s === shard ? "on" : ""} onClick={() => s !== shard && props.switchShard(s)}>
                {s === "Master" ? "☀ Surface" : s === "Caves" ? "⛏ Caves" : s}
              </button>
            ))}
          </div>
        )}
        <div className="world-sub">
          {world.season} · day {world.elapsed_days_in_season + 1} of {world.elapsed_days_in_season + world.remaining_days_in_season} · {world.phase}
        </div>
        <div className="world-sub" title={fmtTime(world.source_mtime)}>
          Saved {ago(world.source_mtime)} {importing && <span className="busy">· updating…</span>}
          {st?.import.state === "error" && <span className="err"> · last refresh failed</span>}
        </div>
        <div className="world-actions">
          <button
            disabled={importing}
            title="Re-read the newest save now"
            onClick={async () => {
              await api.refresh();
              props.notify("Reading the newest save…");
            }}
          >
            ⟳ Refresh
          </button>
          <label title="Re-read automatically whenever the game saves (every in-game day / on exit)">
            <input type="checkbox" checked={!!st?.auto_refresh} onChange={(e) => api.autoRefresh(e.target.checked)} /> Auto-update
          </label>
        </div>
      </div>
      {worldsOpen && (
        <div className="worlds-menu">
          <div className="wm-title">Open a world</div>
          <div className="wm-path">
            <input
              placeholder="Paste a cluster folder path…"
              value={path}
              onChange={(e) => setPath(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && path.trim() && open(path)}
            />
            <button disabled={!path.trim()} onClick={() => open(path)}>
              Open
            </button>
          </div>
          {err && <div className="note note-absent">{err}</div>}
          <div className="muted small wm-help">
            A cluster folder contains <code>Master</code> (and usually <code>Caves</code>), e.g.
            <code> Documents\Klei\DoNotStarveTogether\&lt;id&gt;\Cluster_1</code>. Dedicated-server and modded worlds work too. Saves are only read.
          </div>
          <div className="wm-title">Worlds on this PC</div>
          {clusters.map((c, i) => (
            <div key={c.path + i} className={`wm-row ${c.current ? "current" : ""}`} onClick={() => !c.current && open("#" + i)} title={c.path}>
              <div>
                <b>{c.name}</b> <span className="muted small">{c.folder}</span>
                <div className="muted small">
                  {c.shards.map((s: string) => (s === "Master" ? "Surface" : s)).join(" + ")} · played {ago(c.mtime)}
                </div>
              </div>
              {c.current ? <span className="tag">open</span> : <span className="wm-open">Open ›</span>}
            </div>
          ))}
          {!clusters.length && <div className="muted small">Looking for worlds…</div>}
          <label className="wm-privacy" title="Replaces world names, your Windows user name, Klei account and player ids everywhere — for screenshots and streaming">
            <input type="checkbox" checked={privacyOn()} onChange={(e) => setPrivacy(e.target.checked)} /> Hide world &amp; player names (privacy mode)
          </label>
        </div>
      )}
    </div>
  );
}
