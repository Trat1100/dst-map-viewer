import type { EntityDetail, Marker, SearchResponse, Status, WorldInfo } from "./types";
import { maskText } from "./privacy";

async function j<T>(url: string, init?: RequestInit): Promise<T> {
  const r = await fetch(url, init);
  if (!r.ok) throw new Error(`${r.status} ${await maskText(await r.text())}`);
  return JSON.parse(await maskText(await r.text()));
}

export const api = {
  status: () => j<Status>("/api/status"),
  worlds: () => j<{ current: string; clusters: any[] }>("/api/worlds"),
  selectWorld: (path: string) =>
    j("/api/worlds/select", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ path }) }),
  world: (shard: string) => j<WorldInfo>(`/api/world/${shard}`),
  entities: (shard: string) =>
    j<{ prefabs: string[]; categories: string[]; entities: [number, number, number, number, number][] }>(`/api/entities/${shard}`),
  entity: (id: number) => j<EntityDetail>(`/api/entity/${id}`),
  prefab: (shard: string, prefab: string) => j<any>(`/api/prefab/${shard}/${encodeURIComponent(prefab)}`),
  search: (q: string, shard: string) => j<SearchResponse>(`/api/search?q=${encodeURIComponent(q)}&shard=${shard}`),
  suggest: (q: string, shard: string) => j<any[]>(`/api/suggest?q=${encodeURIComponent(q)}&shard=${shard}`),
  nearest: (shard: string, x: number, z: number, opts: { prefab?: string; category?: string; k?: number } = {}) =>
    j<any[]>(
      `/api/nearest/${shard}?x=${x}&z=${z}&k=${opts.k ?? 12}` +
        (opts.prefab ? `&prefab=${opts.prefab}` : "") +
        (opts.category ? `&category=${opts.category}` : "")
    ),
  stats: (shard: string) => j<any>(`/api/stats/${shard}`),
  refresh: (force = false) => j<any>(`/api/refresh?force=${force}`, { method: "POST" }),
  autoRefresh: (enabled: boolean) =>
    j("/api/autorefresh", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ enabled }) }),
  markers: (shard: string) => j<Marker[]>(`/api/markers?shard=${shard}`),
  addMarker: (m: Marker) =>
    j<{ id: number }>("/api/markers", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(m) }),
  editMarker: (m: Marker) =>
    j(`/api/markers/${m.id}`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(m) }),
  delMarker: (id: number) => j(`/api/markers/${id}`, { method: "DELETE" }),
  importMarkers: (rows: any[]) =>
    j("/api/markers/import", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(rows) }),
};

export function iconUrl(icon: string | null | undefined) {
  return icon ? `/icons/${icon}` : null;
}

export function fmtTime(t?: number) {
  if (!t) return "—";
  return new Date(t * 1000).toLocaleString();
}

export function fmtCoord(v: number) {
  return (Math.round(v * 100) / 100).toFixed(2);
}
