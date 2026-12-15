export interface PrefabInfo {
  prefab: string;
  name: string;
  category: string;
  icon: string | null;
  count: number;
  modded: number;
  wiki: string | null;
}

export interface Region {
  id: number;
  biome: string;
  tiles: number;
  cx: number;
  cz: number;
  lx?: number;
  lz?: number;
  minx: number;
  maxx: number;
  minz: number;
  maxz: number;
}

export interface Landmark {
  name: string;
  kind: string;
  x: number;
  z: number;
  radius: number;
  aliases: string[];
  biome?: string;
  count: number;
  points?: number[][];
}

export interface Link {
  kind: string;
  a: number;
  b: number;
  ax: number;
  az: number;
  bx: number;
  bz: number;
}

export interface Migrator {
  id: number;
  prefab: string;
  x: number;
  z: number;
  portal_id: number;
  received: number;
  linked_world: string;
  target?: { shard: string; id: number; x: number; z: number; prefab: string } | null;
}

export interface Boss {
  key: string;
  name: string;
  note: string;
  status: "present" | "spawner" | "absent" | "other_shard";
  shard?: string;
  other_shard?: string;
  other_status?: string;
  present: { prefab: string; count: number; ids: number[] }[];
  spawner_found: { prefab: string; count: number; ids: number[] }[];
}

export interface WorldInfo {
  shard: string;
  width: number;
  height: number;
  meta: Record<string, any>;
  day: number;
  phase: string;
  season: string;
  elapsed_days_in_season: number;
  remaining_days_in_season: number;
  source_file: string;
  source_mtime: number;
  biomes: string[];
  regions: Region[];
  boundaries: number[][];
  landmarks: Landmark[];
  links: Link[];
  migrators: Migrator[];
  tile_counts: Record<string, number>;
  tile_names: Record<string, string>;
  players: { prefab: string; x: number; z: number; saved: number }[];
  bosses: Boss[];
  prefabs: PrefabInfo[];
  categories: Record<string, string>;
  tiles_hash: string;
  extent: number;
  max_native_zoom: number;
  shard_label?: string;
  n_entities: number;
  n_stored: number;
  meta_all: Record<string, any>;
}

/** compact entity: [id, prefabIndex, x, z, categoryIndex] */
export type CEnt = [number, number, number, number, number];

export interface Entity {
  id: number;
  prefab: string;
  pi: number;
  x: number;
  z: number;
  category: string;
}

export interface SearchGroup {
  shard: string;
  type: "prefab" | "biome" | "landmark" | "tile" | "category" | "stored";
  target: string;
  score: number;
  matched: string;
  label?: string;
  category?: string;
  icon?: string | null;
  count?: number;
  wiki?: string | null;
  prefab?: string;
  stored?: number;
  stack?: number;
  x?: number;
  z?: number;
  radius?: number;
  kind?: string;
  biome?: string;
  tiles?: number;
}

export interface SearchResponse {
  query: string;
  results: SearchGroup[];
  notes: { kind: string; text: string; boss?: string }[];
}

export interface EntityDetail {
  id: number;
  shard: string;
  prefab: string;
  uid: number | null;
  x: number;
  z: number;
  category: string;
  category_label: string;
  biome: string | null;
  region: number;
  ocean: number;
  tile: string | null;
  skin: string | null;
  props: Record<string, any>;
  n_items: number;
  name?: string;
  icon?: string | null;
  wiki?: string | null;
  count?: number;
  modded?: number;
  contents: { prefab: string; stack: number; name: string | null; icon: string | null }[];
  snapshot_time: number;
  links: Link[];
  migrator: Migrator | null;
}

export interface Marker {
  id?: number;
  shard: string;
  name: string;
  x: number;
  z: number;
  color: string;
  icon: string;
  note: string;
  collection: string;
}

export interface Status {
  import: { state: string; finished?: number; started?: number; duration?: number; error?: string; snapshots?: any };
  meta: Record<string, any>;
  importing: boolean;
  pending_snapshot: any;
  auto_refresh: boolean;
}
