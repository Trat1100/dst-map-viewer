import L from "leaflet";
import { toLatLng } from "./crs";
import type { Entity } from "./types";

/** Build a density heatmap image overlay for the given entities. */
export function heatmapOverlay(ents: Entity[], halfSpan: number, cellUnits = 8): L.ImageOverlay | null {
  if (!ents.length) return null;
  const n = Math.ceil((halfSpan * 2) / cellUnits);
  const grid = new Float32Array(n * n);
  for (const e of ents) {
    const i = Math.floor((e.x + halfSpan) / cellUnits); // row = x
    const j = Math.floor((e.z + halfSpan) / cellUnits); // col = z
    if (i >= 0 && j >= 0 && i < n && j < n) grid[i * n + j] += 1;
  }
  // separable box blur x3 ~ gaussian
  const tmp = new Float32Array(n * n);
  const R = 3;
  for (let pass = 0; pass < 3; pass++) {
    for (let i = 0; i < n; i++)
      for (let j = 0; j < n; j++) {
        let s = 0;
        for (let k = -R; k <= R; k++) {
          const jj = j + k;
          if (jj >= 0 && jj < n) s += grid[i * n + jj];
        }
        tmp[i * n + j] = s / (2 * R + 1);
      }
    for (let i = 0; i < n; i++)
      for (let j = 0; j < n; j++) {
        let s = 0;
        for (let k = -R; k <= R; k++) {
          const ii = i + k;
          if (ii >= 0 && ii < n) s += tmp[ii * n + j];
        }
        grid[i * n + j] = s / (2 * R + 1);
      }
  }
  let max = 0;
  for (const v of grid) max = Math.max(max, v);
  if (!max) return null;
  const cv = document.createElement("canvas");
  cv.width = n;
  cv.height = n;
  const ctx = cv.getContext("2d")!;
  const img = ctx.createImageData(n, n);
  for (let k = 0; k < n * n; k++) {
    const t = Math.sqrt(grid[k] / max);
    if (t < 0.03) continue;
    // ramp: blue -> green -> yellow -> red
    const r = Math.round(255 * Math.min(1, Math.max(0, (t - 0.35) * 2.5)));
    const g = Math.round(255 * Math.min(1, t * 2) * (t > 0.85 ? (1 - t) * 6 : 1));
    const b = Math.round(255 * Math.max(0, 1 - t * 2.2));
    img.data[k * 4] = r;
    img.data[k * 4 + 1] = Math.max(0, Math.min(255, g));
    img.data[k * 4 + 2] = b;
    img.data[k * 4 + 3] = Math.round(70 + 150 * t);
  }
  ctx.putImageData(img, 0, 0);
  const bounds = L.latLngBounds(toLatLng(-halfSpan, -halfSpan), toLatLng(halfSpan, halfSpan));
  return L.imageOverlay(cv.toDataURL(), bounds, { opacity: 0.75, interactive: false, className: "heatmap" });
}
