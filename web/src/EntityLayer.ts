import L from "leaflet";
import { CATEGORY_COLORS, CATEGORY_MIN_ZOOM, fromLatLng, toLatLng } from "./crs";
import type { Entity, Link, Marker, Migrator, Region, Landmark } from "./types";

/**
 * Canvas overlay that draws all entity icons, clusters, links, biome boundaries,
 * labels and markers. Only entities inside the viewport are drawn (uniform grid
 * spatial index); at low zoom, same-type entities that overlap are clustered
 * into one icon with a count badge.
 */

export interface OverlayState {
  entities: Entity[];
  prefabNames: string[];
  prefabIcons: Record<string, string | null>;
  prefabLabels: Record<string, string>;
  hiddenCats: Set<string>;
  hiddenPrefabs: Set<string>;
  forcedPrefabs: Set<string>; // search selections: always drawn, highlighted
  onlyResults: boolean;
  showBoundaries: boolean;
  showBiomeLabels: boolean;
  showLinks: boolean;
  showMarkers: boolean;
  boundaries: number[][];
  regions: Region[];
  links: Link[];
  migrators: Migrator[];
  markers: Marker[];
  highlightBiome: string | null;
  regionBiome: Record<number, string>;
  selectedId: number | null;
  landmarkHighlight: Landmark | null;
  measure: { x: number; z: number }[];
  pin: { x: number; z: number; label?: string } | null;
  iconScale: number;
}

const ICONS = new Map<string, HTMLImageElement>();
function icon(src: string, onload: () => void) {
  let im = ICONS.get(src);
  if (!im) {
    im = new Image();
    im.src = "/icons/" + src;
    im.onload = onload;
    ICONS.set(src, im);
  }
  return im.complete && im.naturalWidth ? im : null;
}

class Grid {
  cell = 64;
  map = new Map<string, Entity[]>();
  constructor(ents: Entity[]) {
    for (const e of ents) {
      const k = `${Math.floor(e.x / this.cell)},${Math.floor(e.z / this.cell)}`;
      let a = this.map.get(k);
      if (!a) this.map.set(k, (a = []));
      a.push(e);
    }
  }
  query(minx: number, maxx: number, minz: number, maxz: number, out: Entity[]) {
    const c = this.cell;
    for (let i = Math.floor(minx / c); i <= Math.floor(maxx / c); i++)
      for (let j = Math.floor(minz / c); j <= Math.floor(maxz / c); j++) {
        const a = this.map.get(`${i},${j}`);
        if (a) for (const e of a) if (e.x >= minx && e.x <= maxx && e.z >= minz && e.z <= maxz) out.push(e);
      }
    return out;
  }
}

export interface Hit {
  kind: "entity" | "cluster" | "marker";
  ents?: Entity[];
  marker?: Marker;
  px: number;
  py: number;
  r: number;
}

export class EntityOverlay extends L.Layer {
  canvas!: HTMLCanvasElement;
  st: OverlayState;
  grid: Grid | null = null;
  hits: Hit[] = [];
  raf = 0;
  _m!: L.Map;

  constructor(st: OverlayState) {
    super();
    this.st = st;
  }

  setState(st: Partial<OverlayState>) {
    if (st.entities && st.entities !== this.st.entities) this.grid = new Grid(st.entities);
    Object.assign(this.st, st);
    this.redraw();
  }

  pad = 0.35; // extra canvas around the viewport so panning never shows blank edges
  origin = L.point(0, 0); // container point of the canvas' top-left corner
  _center!: L.LatLng;
  _zoom = 0;

  onAdd(map: L.Map) {
    this._m = map;
    if (!map.getPane("entities")) {
      const pane = map.createPane("entities");
      pane.style.zIndex = "450";
      pane.style.pointerEvents = "none";
    }
    this.canvas = L.DomUtil.create("canvas", "entity-canvas leaflet-zoom-animated") as HTMLCanvasElement;
    map.getPane("entities")!.appendChild(this.canvas);
    this.grid = new Grid(this.st.entities);
    map.on("moveend zoomend viewreset resize", this.update, this);
    map.on("move", this.onMove, this);
    map.on("zoomanim", this.onZoomAnim, this);
    this.update();
    (document as any).fonts?.ready?.then(() => this.redraw());
    return this;
  }

  onRemove(map: L.Map) {
    map.off("moveend zoomend viewreset resize", this.update, this);
    map.off("move", this.onMove, this);
    map.off("zoomanim", this.onZoomAnim, this);
    this.canvas.remove();
    return this;
  }

  onMove() {
    // panning: the pane carries the canvas along; re-render only when the padding is nearly used up
    const m = this._m as any;
    if (m._animatingZoom || !this._layerTopLeft) return;
    const size = this._m.getSize();
    const padPx = size.multiplyBy(this.pad);
    const d = this._m.containerPointToLayerPoint([0, 0]).subtract(this._layerTopLeft.add(padPx));
    if (Math.abs(d.x) > padPx.x * 0.75 || Math.abs(d.y) > padPx.y * 0.75) this.redraw();
  }

  /** Mirror Leaflet's tile zoom animation so icons scale together with the terrain. */
  onZoomAnim(e: L.ZoomAnimEvent) {
    const map = this._m as any;
    if (!this._center) return;
    const scale = map.getZoomScale(e.zoom, this._zoom);
    const size = map.getSize();
    const viewHalf = size.multiplyBy(0.5 + this.pad);
    const currentCenterPoint = map.project(this._center, e.zoom);
    const topLeftOffset = viewHalf.multiplyBy(-scale).add(currentCenterPoint).subtract(map._getNewPixelOrigin(e.center, e.zoom));
    L.DomUtil.setTransform(this.canvas, topLeftOffset, scale);
  }

  _layerTopLeft: L.Point | null = null;

  update() {
    if (this.raf) cancelAnimationFrame(this.raf);
    this.raf = 0;
    this.draw();
  }

  redraw = () => {
    if (this.raf) return;
    this.raf = requestAnimationFrame(() => {
      this.raf = 0;
      this.draw();
    });
  };

  visible(e: Entity, zoom: number) {
    const st = this.st;
    const pf = st.prefabNames[e.pi];
    if (st.forcedPrefabs.has(pf)) return 2;
    if (st.onlyResults) return 0;
    if (st.hiddenCats.has(e.category) || st.hiddenPrefabs.has(pf)) return 0;
    const mz = CATEGORY_MIN_ZOOM[e.category] ?? 4;
    return zoom >= mz ? 1 : 0;
  }

  draw() {
    const map = this._m;
    if (!map) return;
    const size = map.getSize();
    const padPx = size.multiplyBy(this.pad).round();
    const full = size.add(padPx.multiplyBy(2));
    const dpr = window.devicePixelRatio || 1;
    const cv = this.canvas;
    if (cv.width !== full.x * dpr || cv.height !== full.y * dpr) {
      cv.width = full.x * dpr;
      cv.height = full.y * dpr;
      cv.style.width = full.x + "px";
      cv.style.height = full.y + "px";
    }
    // place the canvas (layer coordinates) so that its (pad, pad) pixel is the container's (0, 0)
    const topLeft = map.containerPointToLayerPoint(padPx.multiplyBy(-1)).round();
    this._layerTopLeft = topLeft;
    L.DomUtil.setPosition(cv, topLeft);
    this._center = map.getCenter();
    this._zoom = map.getZoom();
    const ctx = cv.getContext("2d")!;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, cv.width, cv.height);
    ctx.setTransform(dpr, 0, 0, dpr, padPx.x * dpr, padPx.y * dpr);
    this.hits = this.render(ctx, map, size, padPx);
  }

  /** Draw everything onto ctx for the current map view (also used for PNG export). */
  render(ctx: CanvasRenderingContext2D, map: L.Map, size: L.Point, padPx: L.Point = L.point(0, 0)): Hit[] {
    const st = this.st;
    const zoom = map.getZoom();
    const p1 = fromLatLng(map.containerPointToLatLng(padPx.multiplyBy(-1)));
    const p2 = fromLatLng(map.containerPointToLatLng(size.add(padPx)));
    const M = Math.max(padPx.x, padPx.y) + 50; // off-screen margin still drawn
    const minx = Math.min(p1.x, p2.x) - 8, maxx = Math.max(p1.x, p2.x) + 8;
    const minz = Math.min(p1.z, p2.z) - 8, maxz = Math.max(p1.z, p2.z) + 8;
    const pt = (x: number, z: number) => map.latLngToContainerPoint(toLatLng(x, z));
    const scale = Math.pow(2, zoom) / 8; // px per world unit
    const hits: Hit[] = [];

    // biome highlight
    if (st.highlightBiome) {
      ctx.fillStyle = "rgba(255, 214, 102, 0.18)";
      ctx.strokeStyle = "rgba(255, 214, 102, 0.9)";
      ctx.lineWidth = 2;
      for (const r of st.regions) {
        if (r.biome !== st.highlightBiome) continue;
        const a = pt(r.minx, r.minz), c = pt(r.maxx, r.maxz);
        ctx.strokeRect(Math.min(a.x, c.x), Math.min(a.y, c.y), Math.abs(c.x - a.x), Math.abs(c.y - a.y));
      }
    }

    // biome boundaries
    if (st.showBoundaries) {
      ctx.strokeStyle = "rgba(255, 245, 200, 0.55)";
      ctx.lineWidth = Math.max(1, Math.min(2.5, scale * 0.6));
      ctx.setLineDash([4, 3]);
      ctx.beginPath();
      for (const s of st.boundaries) {
        if (Math.max(s[0], s[2]) < minx || Math.min(s[0], s[2]) > maxx || Math.max(s[1], s[3]) < minz || Math.min(s[1], s[3]) > maxz) continue;
        const a = pt(s[0], s[1]), c = pt(s[2], s[3]);
        ctx.moveTo(a.x, a.y);
        ctx.lineTo(c.x, c.y);
      }
      ctx.stroke();
      ctx.setLineDash([]);
    }

    // wormhole links
    if (st.showLinks) {
      for (const l of st.links) {
        const a = pt(l.ax, l.az), c = pt(l.bx, l.bz);
        ctx.strokeStyle = "rgba(255, 133, 192, 0.85)";
        ctx.lineWidth = 2;
        ctx.setLineDash([8, 6]);
        ctx.beginPath();
        ctx.moveTo(a.x, a.y);
        const mx = (a.x + c.x) / 2, my = (a.y + c.y) / 2 - Math.hypot(c.x - a.x, c.y - a.y) * 0.15;
        ctx.quadraticCurveTo(mx, my, c.x, c.y);
        ctx.stroke();
        ctx.setLineDash([]);
      }
    }

    // entities
    const cand = this.grid ? this.grid.query(minx, maxx, minz, maxz, []) : [];
    const iconPx = Math.max(14, Math.min(34, 10 + zoom * 3.5)) * st.iconScale;
    const cell = zoom >= 7 ? 0 : Math.max(12, iconPx * 0.9);
    const buckets = new Map<string, { ents: Entity[]; x: number; y: number; forced: boolean }>();
    const order: string[] = [];
    for (const e of cand) {
      const v = this.visible(e, zoom);
      if (!v) continue;
      const p = pt(e.x, e.z);
      const key = cell ? `${e.pi}:${Math.floor(p.x / cell)}:${Math.floor(p.y / cell)}` : `${e.id}`;
      let bk = buckets.get(key);
      if (!bk) {
        bk = { ents: [], x: 0, y: 0, forced: v === 2 };
        buckets.set(key, bk);
        order.push(key);
      }
      bk.ents.push(e);
      bk.x += p.x;
      bk.y += p.y;
    }
    // draw forced (search results) last so they are on top
    order.sort((a, b) => Number(buckets.get(a)!.forced) - Number(buckets.get(b)!.forced));
    for (const key of order) {
      const bk = buckets.get(key)!;
      const n = bk.ents.length;
      const x = bk.x / n, y = bk.y / n;
      const e = bk.ents[0];
      const pf = st.prefabNames[e.pi];
      const src = st.prefabIcons[pf];
      const s = iconPx * (e.category === "boss" || e.category === "landmark" ? 1.25 : 1);
      if (bk.forced) {
        ctx.beginPath();
        ctx.arc(x, y, s * 0.72, 0, Math.PI * 2);
        ctx.fillStyle = "rgba(255, 214, 0, 0.30)";
        ctx.fill();
        ctx.lineWidth = 2;
        ctx.strokeStyle = "#ffd400";
        ctx.stroke();
      }
      const im = src ? icon(src, this.redraw) : null;
      if (im) {
        const r = im.naturalWidth / im.naturalHeight;
        const w = r >= 1 ? s : s * r, h = r >= 1 ? s / r : s;
        ctx.drawImage(im, x - w / 2, y - h / 2, w, h);
      } else {
        ctx.beginPath();
        ctx.arc(x, y, Math.max(3, s * 0.22), 0, Math.PI * 2);
        ctx.fillStyle = CATEGORY_COLORS[e.category] || "#fff";
        ctx.fill();
        ctx.lineWidth = 1;
        ctx.strokeStyle = "rgba(0,0,0,0.7)";
        ctx.stroke();
      }
      if (n > 1) {
        const t = String(n);
        ctx.font = "bold 10px system-ui, sans-serif";
        const tw = ctx.measureText(t).width + 6;
        ctx.fillStyle = "rgba(20,20,24,0.9)";
        ctx.beginPath();
        ctx.roundRect(x + s * 0.2, y - s * 0.6, tw, 13, 6);
        ctx.fill();
        ctx.fillStyle = "#fff";
        ctx.fillText(t, x + s * 0.2 + 3, y - s * 0.6 + 10);
      }
      if (st.selectedId != null && bk.ents.some((q) => q.id === st.selectedId)) {
        ctx.beginPath();
        ctx.arc(x, y, s * 0.8, 0, Math.PI * 2);
        ctx.lineWidth = 3;
        ctx.strokeStyle = "#4dabff";
        ctx.stroke();
      }
      hits.push({ kind: n > 1 ? "cluster" : "entity", ents: bk.ents, px: x, py: y, r: s * 0.55 });
    }

    // labels for landmarks / bosses at higher zoom
    if (zoom >= 4) {
      ctx.font = "16px 'Stint Ultra Condensed', 'Arial Narrow', sans-serif";
      ctx.textAlign = "center";
      const placed: [number, number, number, number][] = [];
      for (const h of hits) {
        const e = h.ents![0];
        if (h.kind !== "entity" || !["landmark", "boss", "cave_entrance", "wormhole", "player"].includes(e.category)) continue;
        const label = st.prefabLabels[st.prefabNames[e.pi]];
        const w = ctx.measureText(label).width, x0 = h.px - w / 2, y0 = h.py + h.r;
        if (placed.some(([a, b, c, d]) => x0 < c && x0 + w > a && y0 < d && y0 + 15 > b)) continue; // no overlapping labels
        placed.push([x0, y0, x0 + w, y0 + 15]);
        ctx.lineWidth = 3;
        ctx.strokeStyle = "rgba(0,0,0,0.8)";
        ctx.strokeText(label, h.px, h.py + h.r + 12);
        ctx.fillStyle = "#f6e7c1";
        ctx.fillText(label, h.px, h.py + h.r + 12);
      }
      ctx.textAlign = "start";
    }

    // biome labels
    if (st.showBiomeLabels) {
      ctx.textAlign = "center";
      const minTiles = zoom <= 1 ? 400 : zoom <= 2 ? 150 : zoom <= 3 ? 50 : 15;
      const placed: number[][] = [];
      const regs = [...st.regions].sort((a, b) => b.tiles - a.tiles);
      for (const r of regs) {
        if (r.tiles < minTiles || r.biome.includes("Ocean") || r.biome === "World Edge" || r.biome === "Cave Wall") continue;
        const isWater = /Brine|Waterlogged|Ice Floe/.test(r.biome);
        if (isWater && r.tiles < minTiles * 3) continue;
        const p = pt(r.lx ?? r.cx, r.lz ?? r.cz);
        if (p.x < -M || p.y < -M || p.x > size.x + M || p.y > size.y + M) continue;
        const fs = zoom <= 2 ? 15 : 18;
        ctx.font = `${fs}px Bellefair, Georgia, serif`;
        const w = ctx.measureText(r.biome).width + 6;
        const box = [p.x - w / 2, p.y - fs, p.x + w / 2, p.y + 4];
        if (placed.some((q) => q[0] < box[2] && q[2] > box[0] && q[1] < box[3] && q[3] > box[1])) continue;
        placed.push(box);
        ctx.lineWidth = 4;
        ctx.strokeStyle = "rgba(12,9,6,0.85)";
        ctx.strokeText(r.biome, p.x, p.y);
        ctx.fillStyle = "#f2deb0";
        ctx.fillText(r.biome, p.x, p.y);
      }
      ctx.textAlign = "start";
    }

    // landmark highlight circle (search result)
    if (st.landmarkHighlight) {
      const lm = st.landmarkHighlight;
      const c = pt(lm.x, lm.z);
      ctx.beginPath();
      ctx.arc(c.x, c.y, lm.radius * scale, 0, Math.PI * 2);
      ctx.lineWidth = 3;
      ctx.setLineDash([10, 6]);
      ctx.strokeStyle = "#ffd400";
      ctx.stroke();
      ctx.setLineDash([]);
    }

    // custom markers
    if (st.showMarkers) {
      for (const m of st.markers) {
        const p = pt(m.x, m.z);
        if (p.x < -M || p.y < -M || p.x > size.x + M || p.y > size.y + M) continue;
        ctx.fillStyle = m.color || "#ffcc33";
        ctx.strokeStyle = "#111";
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        ctx.moveTo(p.x, p.y);
        ctx.bezierCurveTo(p.x - 10, p.y - 14, p.x - 8, p.y - 24, p.x, p.y - 24);
        ctx.bezierCurveTo(p.x + 8, p.y - 24, p.x + 10, p.y - 14, p.x, p.y);
        ctx.fill();
        ctx.stroke();
        ctx.beginPath();
        ctx.arc(p.x, p.y - 16, 3.5, 0, Math.PI * 2);
        ctx.fillStyle = "#111";
        ctx.fill();
        ctx.font = "600 11px system-ui, sans-serif";
        ctx.textAlign = "center";
        ctx.lineWidth = 3;
        ctx.strokeStyle = "rgba(0,0,0,0.85)";
        ctx.strokeText(m.name, p.x, p.y + 12);
        ctx.fillStyle = "#fff";
        ctx.fillText(m.name, p.x, p.y + 12);
        ctx.textAlign = "start";
        hits.push({ kind: "marker", marker: m, px: p.x, py: p.y - 14, r: 12 });
      }
    }

    // pin (coordinate navigation / nearest search origin)
    if (st.pin) {
      const p = pt(st.pin.x, st.pin.z);
      ctx.beginPath();
      ctx.arc(p.x, p.y, 7, 0, Math.PI * 2);
      ctx.fillStyle = "#ff4d4f";
      ctx.fill();
      ctx.lineWidth = 2;
      ctx.strokeStyle = "#fff";
      ctx.stroke();
    }

    // measurement
    if (st.measure.length) {
      ctx.strokeStyle = "#69c0ff";
      ctx.fillStyle = "#69c0ff";
      ctx.lineWidth = 2.5;
      ctx.beginPath();
      st.measure.forEach((m, i) => {
        const p = pt(m.x, m.z);
        if (i) ctx.lineTo(p.x, p.y);
        else ctx.moveTo(p.x, p.y);
      });
      ctx.stroke();
      for (const m of st.measure) {
        const p = pt(m.x, m.z);
        ctx.beginPath();
        ctx.arc(p.x, p.y, 4, 0, Math.PI * 2);
        ctx.fill();
      }
    }
    return hits;
  }

  hitTest(px: number, py: number): Hit | null {
    let best: Hit | null = null;
    let bd = Infinity;
    for (const h of this.hits) {
      const d = Math.hypot(h.px - px, h.py - py);
      if (d <= Math.max(h.r, 8) && d < bd) {
        bd = d;
        best = h;
      }
    }
    return best;
  }
}
