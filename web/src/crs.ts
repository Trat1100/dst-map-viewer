import L from "leaflet";

/**
 * Map coordinates.
 * The map is drawn like the in-game map with the camera at heading 0:
 *   screen right = world +Z,  screen down = world +X.
 * Leaflet CRS.Simple: lng = world Z, lat = -world X.
 * pixel(zoom) = 2^zoom / 8 * (coord + extent/2)   (8 world units per pixel at zoom 0)
 */
export function makeCRS(extent: number) {
  const h = extent / 16;
  return L.extend({}, L.CRS.Simple, {
    transformation: new L.Transformation(1 / 8, h, -1 / 8, h),
  }) as L.CRS;
}

export const toLatLng = (x: number, z: number) => L.latLng(-x, z);
export const fromLatLng = (ll: L.LatLng) => ({ x: -ll.lat, z: ll.lng });

export const CATEGORY_COLORS: Record<string, string> = {
  boss: "#ff4d4f",
  landmark: "#ffd666",
  wormhole: "#ff85c0",
  cave_entrance: "#b37feb",
  structure: "#d9d9d9",
  player_structure: "#40a9ff",
  resource: "#95de64",
  creature: "#ff9c6e",
  creature_home: "#ffc069",
  ocean: "#5cdbd3",
  item: "#fff1b8",
  player: "#ffffff",
  marker: "#8c8c8c",
  modded: "#f759ab",
  stored: "#91caff",
};

/** zoom at which a category's individual markers start to show (unless searched/forced) */
export const CATEGORY_MIN_ZOOM: Record<string, number> = {
  boss: 0,
  landmark: 0,
  wormhole: 0,
  cave_entrance: 0,
  player: 0,
  creature_home: 3,
  player_structure: 3,
  structure: 4,
  creature: 4,
  ocean: 5,
  item: 5,
  resource: 5,
  marker: 6,
  modded: 3,
};

export const CATEGORY_ORDER = [
  "boss",
  "landmark",
  "wormhole",
  "cave_entrance",
  "player",
  "player_structure",
  "creature_home",
  "creature",
  "structure",
  "resource",
  "ocean",
  "item",
  "marker",
  "modded",
];
