import { useEffect, useRef, useState } from "react";
import { api, iconUrl } from "../api";
import type { Ctx, Selection } from "../App";
import { CATEGORY_COLORS } from "../crs";
import type { SearchGroup, SearchResponse } from "../types";
import { Results } from "./Results";

/** Quick category chips shown next to the search bar (like Google Maps' "Restaurants · Hotels · …"). */
const CHIPS: [string, string, string][] = [
  ["boss", "Bosses", "☠"],
  ["landmark", "Landmarks", "★"],
  ["cave_entrance", "Cave links", "⇅"],
  ["wormhole", "Wormholes", "◎"],
  ["creature_home", "Creature homes", "⌂"],
  ["player_structure", "Your bases", "⚒"],
  ["resource", "Resources", "✿"],
  ["creature", "Creatures", "🐾"],
];

type Props = {
  ctx: Ctx;
  search: SearchResponse | null;
  runSearch: (q: string) => void;
  clearSearch: () => void;
  selections: Selection[];
  selectGroup: (g: SearchGroup, exclusive: boolean, fit: boolean) => void;
  clearSelections: () => void;
  onlyResults: boolean;
  setOnlyResults: (b: boolean) => void;
  heatPrefabs: string[];
  setHeatPrefabs: (p: string[]) => void;
  openEntity: (id: number, fly?: boolean) => void;
  fitPoints: (pts: { x: number; z: number }[]) => void;
  resultsOpen: boolean;
  setResultsOpen: (b: boolean) => void;
  toggleDrawer: () => void;
};

export function TopBar(p: Props) {
  const [q, setQ] = useState("");
  const [sug, setSug] = useState<any[]>([]);
  const [active, setActive] = useState(-1);
  const [focus, setFocus] = useState(false);
  const timer = useRef<number>();
  const input = useRef<HTMLInputElement>(null);
  const { shard, world } = p.ctx;

  useEffect(() => {
    const h = (ev: Event) => setQ((ev as CustomEvent).detail);
    window.addEventListener("atlas-search", h);
    return () => window.removeEventListener("atlas-search", h);
  }, []);

  // "/" or Ctrl+K focuses the search bar
  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement;
      if ((e.key === "/" && !/INPUT|TEXTAREA|SELECT/.test(t.tagName)) || (e.key.toLowerCase() === "k" && (e.ctrlKey || e.metaKey))) {
        e.preventDefault();
        input.current?.focus();
        input.current?.select();
      }
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, []);

  useEffect(() => {
    window.clearTimeout(timer.current);
    if (q.trim().length < 1) {
      setSug([]);
      return;
    }
    timer.current = window.setTimeout(async () => {
      try {
        setSug(await api.suggest(q, shard));
        setActive(-1);
      } catch {}
    }, 90);
  }, [q, shard]);

  const go = (text: string) => {
    setQ(text);
    setFocus(false);
    input.current?.blur();
    if (text.trim()) p.runSearch(text.trim());
  };

  const showSug = focus && q.trim().length > 0 && sug.length > 0;
  const catCounts: Record<string, number> = {};
  world.prefabs.forEach((x) => (catCounts[x.category] = (catCounts[x.category] || 0) + x.count));
  const selKeys = new Set(p.selections.map((s) => s.key));

  return (
    <div className="topbar">
      <div className="search-col">
        <div className={`searchbox ${showSug ? "with-sug" : ""}`}>
          <button className="hamburger" title="Menu: layers, legend, bosses, stats, markers, tools" onClick={p.toggleDrawer}>
            ☰
          </button>
          <input
            ref={input}
            value={q}
            spellCheck={false}
            placeholder={shard === "Master" ? "Search the world — Walrus Camp, Pig King, gold, 120, -340…" : "Search the caves — Ruins, Ancient Guardian, light bulbs, 120, -340…"}
            onChange={(e) => setQ(e.target.value)}
            onFocus={() => setFocus(true)}
            onBlur={() => window.setTimeout(() => setFocus(false), 150)}
            onKeyDown={(e) => {
              if (e.key === "ArrowDown") {
                setActive((a) => Math.min(a + 1, sug.length - 1));
                e.preventDefault();
              } else if (e.key === "ArrowUp") {
                setActive((a) => Math.max(a - 1, -1));
                e.preventDefault();
              } else if (e.key === "Enter") {
                go(active >= 0 && sug[active] ? sug[active].text : q);
              } else if (e.key === "Escape") {
                setFocus(false);
                input.current?.blur();
              }
            }}
          />
          {(q || p.search) && (
            <button
              className="clear"
              title="Clear search"
              onClick={() => {
                setQ("");
                p.clearSearch();
                input.current?.focus();
              }}
            >
              ×
            </button>
          )}
          <button className="go" onClick={() => go(q)} title="Search (Enter)">
            <svg width="18" height="18" viewBox="0 0 24 24"><path fill="currentColor" d="M15.5 14h-.8l-.3-.3A6.5 6.5 0 1 0 14 15.5l.3.3v.8l5 5 1.5-1.5-5-5zm-6 0a4.5 4.5 0 1 1 0-9 4.5 4.5 0 0 1 0 9z" /></svg>
          </button>
          {showSug && (
            <div className="suggestions">
              {sug.map((s, i) => (
                <div key={i} className={`sug ${i === active ? "active" : ""}`} onMouseDown={() => go(s.text)}>
                  {s.icon ? <img src={iconUrl(s.icon)!} /> : <span className="sug-dot" style={{ background: CATEGORY_COLORS[s.category] || "#5a4a35" }} />}
                  <span className="sug-text">
                    {s.text}
                    {s.matched && s.matched.toLowerCase() !== String(s.text).toLowerCase() && <span className="sug-alias"> — “{s.matched}”</span>}
                  </span>
                  <span className="sug-meta">
                    {s.shard !== shard && <span className="shard-badge">{s.shard === "Master" ? "Surface" : s.shard}</span>}
                    {s.type === "prefab" ? "" : s.type === "landmark" ? "place" : s.type}
                    {s.count != null && <b> {s.count}</b>}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        {p.search && (
          <div className={`results-card ${p.resultsOpen ? "open" : "collapsed"}`}>
            <button className="results-toggle" onClick={() => p.setResultsOpen(!p.resultsOpen)}>
              <span>
                {p.search.results.filter((r) => (r.count ?? 0) > 0).length} results for <b>“{p.search.query}”</b>
              </span>
              <span>{p.resultsOpen ? "▲ hide" : "▼ show"}</span>
            </button>
            {p.resultsOpen && (
              <div className="results-body">
                <Results {...p} search={p.search} />
              </div>
            )}
          </div>
        )}
      </div>

      <div className="chips">
        {CHIPS.filter(([c]) => catCounts[c]).map(([c, label, ico]) => {
          const key = `${shard}:category:${c}`;
          const on = selKeys.has(key);
          return (
            <button
              key={c}
              className={`chip-btn ${on ? "on" : ""}`}
              title={`Show every ${label.toLowerCase()} (${catCounts[c]}) — Ctrl+click to combine`}
              onClick={(e) =>
                on
                  ? p.selectGroup({ shard, type: "category", target: c, score: 100, matched: label, label, count: catCounts[c], category: "category" }, false, false)
                  : p.selectGroup({ shard, type: "category", target: c, score: 100, matched: label, label, count: catCounts[c], category: "category" }, !(e.ctrlKey || e.metaKey), false)
              }
            >
              <span className="chip-ico" style={{ color: CATEGORY_COLORS[c] }}>{ico}</span>
              {label}
            </button>
          );
        })}
      </div>
    </div>
  );
}
