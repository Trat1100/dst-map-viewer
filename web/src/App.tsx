import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { api, fmtCoord, fmtTime } from "./api";
import { makeCRS, toLatLng, fromLatLng } from "./crs";
import { EntityOverlay, type OverlayState } from "./EntityLayer";
import { heatmapOverlay } from "./heatmap";
import type { Entity, EntityDetail, Landmark, Marker, SearchGroup, SearchResponse, Status, WorldInfo } from "./types";
import { TopBar } from "./components/TopBar";
import { Sidebar } from "./components/Sidebar";
import { EntityPanel } from "./components/EntityPanel";
import { TopRight } from "./components/TopRight";

export interface Selection {
  key: string; // `${shard}:${type}:${target}`
  group: SearchGroup;
}

export interface Ctx {
  world: WorldInfo;
  shard: string;
  entities: Entity[];
  prefabNames: string[];
  prefabInfo: Record<string, WorldInfo["prefabs"][number]>;
  map: L.Map | null;
}

export default function App() {
  const mapDiv = useRef<HTMLDivElement>(null);
  const mapRef = useRef<L.Map | null>(null);
  const overlayRef = useRef<EntityOverlay | null>(null);
  const tileRef = useRef<L.TileLayer | null>(null);
  const heatRef = useRef<L.ImageOverlay | null>(null);
  const pendingRef = useRef<null | ((w: WorldInfo) => void)>(null);
  const clusterRef = useRef<string | null>(null);
  const loadedShardRef = useRef<string | null>(null);
  const firstMapRef = useRef(true);

  const [shard, setShard] = useState(() => new URLSearchParams(location.hash.slice(1)).get("shard") || "Master");
  const [world, setWorld] = useState<WorldInfo | null>(null);
  const [entities, setEntities] = useState<Entity[]>([]);
  const [prefabNames, setPrefabNames] = useState<string[]>([]);
  const [status, setStatus] = useState<Status | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [search, setSearch] = useState<SearchResponse | null>(null);
  const [resultsOpen, setResultsOpen] = useState(true);
  const [selections, setSelections] = useState<Selection[]>([]);
  const [onlyResults, setOnlyResults] = useState(false);
  const [hiddenCats, setHiddenCats] = useState<Set<string>>(new Set(["marker"]));
  const [hiddenPrefabs, setHiddenPrefabs] = useState<Set<string>>(new Set());
  const [layers, setLayers] = useState({ terrain: true, boundaries: false, biomeLabels: true, links: true, markers: true });
  const [heatPrefabs, setHeatPrefabs] = useState<string[]>([]);
  const [highlightBiome, setHighlightBiome] = useState<string | null>(null);
  const [landmarkHL, setLandmarkHL] = useState<Landmark | null>(null);
  const [detail, setDetail] = useState<EntityDetail | null>(null);
  const [clusterList, setClusterList] = useState<Entity[] | null>(null);
  const [markers, setMarkers] = useState<Marker[]>([]);
  const [cursor, setCursor] = useState<{ x: number; z: number } | null>(null);
  const [zoom, setZoom] = useState(2);
  const [tool, setTool] = useState<"none" | "measure" | "marker">("none");
  const [measure, setMeasure] = useState<{ x: number; z: number }[]>([]);
  const [pin, setPin] = useState<{ x: number; z: number; label?: string } | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [sideTab, setSideTab] = useState("layers");
  const [ctxMenu, setCtxMenu] = useState<{ px: number; py: number; x: number; z: number } | null>(null);
  const [nearest, setNearest] = useState<{ x: number; z: number; rows: any[] } | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [iconScale, setIconScale] = useState(1);

  const notify = useCallback((t: string) => {
    setToast(t);
    window.setTimeout(() => setToast(null), 2600);
  }, []);

  // ------------------------------------------------------------------ loading
  const load = useCallback(async () => {
    try {
      setError(null);
      const s0 = await api.status();
      const shards: string[] = s0.meta?.shards || ["Master"];
      if (!shards.includes(shard)) {
        setShard(shards[0]);
        return;
      }
      const cl = s0.meta?.cluster_dir || null;
      if (clusterRef.current && cl !== clusterRef.current) {
        // another world was opened: drop everything tied to the old one
        setSearch(null);
        setSelections([]);
        setDetail(null);
        setClusterList(null);
        setLandmarkHL(null);
        setHighlightBiome(null);
        setPin(null);
        setMeasure([]);
        setNearest(null);
        history.replaceState(null, "", "#shard=" + shard);
      }
      clusterRef.current = cl;
      const [w, e, s] = await Promise.all([api.world(shard), api.entities(shard), api.status()]);
      loadedShardRef.current = shard;
      setWorld(w);
      setPrefabNames(e.prefabs);
      setEntities(e.entities.map(([id, pi, x, z, ci]) => ({ id, pi, x, z, prefab: e.prefabs[pi], category: e.categories[ci] })));
      setStatus(s);
      setMarkers(await api.markers(shard));
      const pend = pendingRef.current;
      if (pend) {
        pendingRef.current = null;
        window.setTimeout(() => pend(w), 200);
      }
    } catch (ex: any) {
      setError(String(ex.message || ex));
    }
  }, [shard]);

  useEffect(() => {
    load();
  }, [load]);

  // poll import status (refresh / new save detected / another world opened)
  useEffect(() => {
    let lastFinished: number | undefined;
    const t = window.setInterval(async () => {
      try {
        const s = await api.status();
        setStatus(s);
        const f = s.import.finished;
        if (lastFinished && f && f !== lastFinished && s.import.state === "ok") {
          notify(s.meta?.cluster_dir !== clusterRef.current ? `Opened “${s.meta?.cluster_name}”` : "Map updated from the newest save");
          load();
        }
        lastFinished = f;
      } catch {}
    }, 1500);
    return () => window.clearInterval(t);
  }, [load, notify]);

  const prefabInfo = useMemo(() => {
    const m: Record<string, WorldInfo["prefabs"][number]> = {};
    world?.prefabs.forEach((p) => (m[p.prefab] = p));
    return m;
  }, [world]);

  // ------------------------------------------------------------------ map setup
  useEffect(() => {
    if (!world || !mapDiv.current || loadedShardRef.current !== shard) return;
    if (mapRef.current) {
      mapRef.current.remove();
      mapRef.current = null;
    }
    const half = (world.width * 4) / 2;
    const crs = makeCRS(world.extent);
    const map = L.map(mapDiv.current, {
      crs,
      minZoom: 0,
      maxZoom: 10,
      zoomSnap: 0,
      zoomDelta: 0.5,
      wheelPxPerZoomLevel: 110,
      wheelDebounceTime: 20,
      zoomAnimation: true,
      fadeAnimation: true,
      zoomControl: false,
      attributionControl: false,
      preferCanvas: true,
      maxBounds: L.latLngBounds(toLatLng(-half - 400, -half - 400), toLatLng(half + 400, half + 400)),
      inertia: true,
    });
    mapRef.current = map;
    const tl = L.tileLayer(`/tiles/${shard}/${world.tiles_hash}/{z}/{x}/{y}.webp`, {
      maxNativeZoom: world.max_native_zoom,
      maxZoom: 10,
      minZoom: 0,
      tileSize: 256,
      noWrap: true,
      keepBuffer: 4,
      updateWhenZooming: false,
      className: "terrain-tiles",
    });
    tl.addTo(map);
    tileRef.current = tl;

    const ov = new EntityOverlay({} as OverlayState);
    overlayRef.current = ov;

    const h = parseHash();
    if (firstMapRef.current && h.x != null && h.z != null && (!h.shard || h.shard === shard)) map.setView(toLatLng(h.x, h.z), h.zoom ?? 4);
    else map.fitBounds(L.latLngBounds(toLatLng(-half, -half), toLatLng(half, half)));
    setZoom(map.getZoom());
    map.on("mousemove", (ev: L.LeafletMouseEvent) => setCursor(fromLatLng(ev.latlng)));
    map.on("zoomend", () => setZoom(map.getZoom()));
    map.on("dragstart", () => setResultsOpen(false));
    map.on("moveend", () => {
      const c = fromLatLng(map.getCenter());
      const hs = new URLSearchParams(location.hash.slice(1));
      hs.set("shard", shard);
      hs.set("x", c.x.toFixed(1));
      hs.set("z", c.z.toFixed(1));
      hs.set("zoom", map.getZoom().toFixed(2));
      history.replaceState(null, "", "#" + hs.toString());
    });
    const first = firstMapRef.current;
    firstMapRef.current = false;
    if (first && h.q) window.setTimeout(() => window.dispatchEvent(new CustomEvent("atlas-search", { detail: h.q })), 300);
    return () => {
      map.remove();
      mapRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [world?.tiles_hash, shard]);

  // ------------------------------------------------------------------ overlay state sync
  const forced = useMemo(() => {
    const s = new Set<string>();
    for (const sel of selections) {
      const g = sel.group;
      if (g.shard !== shard) continue;
      if (g.type === "prefab") s.add(g.target);
      if (g.type === "category") entities.forEach((e) => e.category === g.target && s.add(e.prefab));
      if (g.type === "landmark") {
        // landmarks with linked prefabs (e.g. Junkyard)
        const lm = world?.landmarks[Number(g.target)] as any;
        lm?.prefabs?.forEach((p: string) => s.add(p));
      }
    }
    return s;
  }, [selections, entities, world, shard]);

  const regionBiome = useMemo(() => {
    const m: Record<number, string> = {};
    world?.regions.forEach((r) => (m[r.id] = r.biome));
    return m;
  }, [world]);

  useEffect(() => {
    const map = mapRef.current;
    const ov = overlayRef.current;
    if (!map || !ov || !world) return;
    const st: OverlayState = {
      entities,
      prefabNames,
      prefabIcons: Object.fromEntries(world.prefabs.map((p) => [p.prefab, p.icon])),
      prefabLabels: Object.fromEntries(world.prefabs.map((p) => [p.prefab, p.name])),
      hiddenCats,
      hiddenPrefabs,
      forcedPrefabs: forced,
      onlyResults,
      showBoundaries: layers.boundaries,
      showBiomeLabels: layers.biomeLabels,
      showLinks: layers.links,
      showMarkers: layers.markers,
      boundaries: world.boundaries,
      regions: world.regions,
      links: world.links,
      migrators: world.migrators,
      markers,
      highlightBiome,
      regionBiome,
      selectedId: detail?.id ?? null,
      landmarkHighlight: landmarkHL,
      measure,
      pin,
      iconScale,
    };
    if (!map.hasLayer(ov)) {
      ov.st = st;
      ov.addTo(map);
    } else ov.setState(st);
  }, [entities, prefabNames, world, hiddenCats, hiddenPrefabs, forced, onlyResults, layers, markers, highlightBiome,
      detail, landmarkHL, measure, pin, regionBiome, iconScale]);

  // terrain toggle
  useEffect(() => {
    const tl = tileRef.current;
    if (tl) tl.setOpacity(layers.terrain ? 1 : 0);
  }, [layers.terrain, world]);

  // heatmap
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !world) return;
    if (heatRef.current) {
      map.removeLayer(heatRef.current);
      heatRef.current = null;
    }
    if (heatPrefabs.length) {
      const set = new Set(heatPrefabs);
      const ov = heatmapOverlay(entities.filter((e) => set.has(e.prefab) || set.has("cat:" + e.category)), (world.width * 4) / 2);
      if (ov) {
        ov.addTo(map);
        heatRef.current = ov;
      }
    }
  }, [heatPrefabs, entities, world]);

  // ------------------------------------------------------------------ entities / shards
  const switchShard = useCallback((s: string, then?: (w: WorldInfo) => void) => {
    setDetail(null);
    setClusterList(null);
    setLandmarkHL(null);
    setHighlightBiome(null);
    setPin(null);
    setMeasure([]);
    setNearest(null);
    setHeatPrefabs([]);
    pendingRef.current = then || null;
    setShard(s);
  }, []);

  const openEntity = useCallback(
    async (id: number, fly = false) => {
      const d = await api.entity(id);
      if (d.shard !== shard) {
        switchShard(d.shard, () => {
          mapRef.current?.setView(toLatLng(d.x, d.z), 6);
          setDetail(d);
        });
        return;
      }
      setDetail(d);
      setClusterList(null);
      if (fly && mapRef.current) mapRef.current.flyTo(toLatLng(d.x, d.z), Math.max(mapRef.current.getZoom(), 6), { duration: 0.8 });
    },
    [shard, switchShard]
  );

  // ------------------------------------------------------------------ map clicks
  useEffect(() => {
    const map = mapRef.current;
    const ov = overlayRef.current;
    if (!map || !ov) return;
    const onClick = (ev: L.LeafletMouseEvent) => {
      setCtxMenu(null);
      const p = fromLatLng(ev.latlng);
      if (tool === "measure") {
        setMeasure((m) => [...m, p]);
        return;
      }
      if (tool === "marker") {
        const name = prompt("Marker name", "Waypoint");
        if (name) {
          api.addMarker({ shard, name, x: p.x, z: p.z, color: "#ffcc33", icon: "", note: "", collection: "Default" }).then(() =>
            api.markers(shard).then(setMarkers)
          );
        }
        setTool("none");
        return;
      }
      setResultsOpen(false);
      const h = ov.hitTest(ev.containerPoint.x, ev.containerPoint.y);
      if (!h) return;
      if (h.kind === "marker" && h.marker) {
        setSidebarOpen(true);
        setSideTab("markers");
        return;
      }
      if (h.ents && h.ents.length === 1) openEntity(h.ents[0].id);
      else if (h.ents) {
        setClusterList(h.ents);
        setDetail(null);
      }
    };
    const onCtx = (ev: L.LeafletMouseEvent) => {
      const p = fromLatLng(ev.latlng);
      setCtxMenu({ px: ev.containerPoint.x, py: ev.containerPoint.y, ...p });
    };
    const onMove = (ev: L.LeafletMouseEvent) => {
      const h = ov.hitTest(ev.containerPoint.x, ev.containerPoint.y);
      map.getContainer().style.cursor = h ? "pointer" : tool !== "none" ? "crosshair" : "";
    };
    map.on("click", onClick);
    map.on("contextmenu", onCtx);
    map.on("mousemove", onMove);
    return () => {
      map.off("click", onClick);
      map.off("contextmenu", onCtx);
      map.off("mousemove", onMove);
    };
  }, [tool, shard, world, openEntity]);

  // ------------------------------------------------------------------ search
  const groupPoints = useCallback(
    (g: SearchGroup): { x: number; z: number }[] => {
      if (!world) return [];
      if (g.type === "prefab") return entities.filter((e) => e.prefab === g.target);
      if (g.type === "category") return entities.filter((e) => e.category === g.target);
      if (g.type === "landmark") {
        const lm = world.landmarks[Number(g.target)];
        return [
          { x: lm.x - lm.radius, z: lm.z - lm.radius },
          { x: lm.x + lm.radius, z: lm.z + lm.radius },
        ];
      }
      if (g.type === "biome") {
        const pts: { x: number; z: number }[] = [];
        world.regions.filter((r) => r.biome === g.target).forEach((r) => pts.push({ x: r.minx, z: r.minz }, { x: r.maxx, z: r.maxz }));
        return pts;
      }
      return [];
    },
    [entities, world]
  );

  const fitPoints = useCallback((pts: { x: number; z: number }[]) => {
    const map = mapRef.current;
    if (!map || !pts.length) return;
    if (pts.length === 1) {
      map.flyTo(toLatLng(pts[0].x, pts[0].z), Math.max(map.getZoom(), 6), { duration: 0.8 });
      return;
    }
    const b = L.latLngBounds(pts.map((p) => toLatLng(p.x, p.z)));
    map.flyToBounds(b.pad(0.15), { maxZoom: 6.5, duration: 0.8 });
  }, []);

  const selectGroup = useCallback(
    async (g: SearchGroup, exclusive: boolean, fit: boolean) => {
      if (g.shard !== shard) {
        // result lives in the other shard: switch, then select it there
        switchShard(g.shard, () => window.dispatchEvent(new CustomEvent("atlas-select", { detail: g })));
        return;
      }
      const key = `${g.shard}:${g.type}:${g.target}`;
      setSelections((cur) => {
        const has = cur.some((s) => s.key === key);
        if (exclusive) return [{ key, group: g }];
        return has ? cur.filter((s) => s.key !== key) : [...cur, { key, group: g }];
      });
      if (g.type === "landmark" && world) setLandmarkHL(world.landmarks[Number(g.target)]);
      else if (exclusive) setLandmarkHL(null);
      if (g.type === "biome") setHighlightBiome(g.target);
      else if (exclusive) setHighlightBiome(null);
      if (fit) {
        let pts = groupPoints(g);
        if (g.type === "stored" && g.prefab) {
          const r = await api.prefab(shard, g.prefab);
          pts = r.stored_in;
        }
        fitPoints(pts);
      }
    },
    [groupPoints, fitPoints, world, shard, switchShard]
  );

  useEffect(() => {
    const h = (ev: Event) => selectGroup((ev as CustomEvent).detail, true, true);
    window.addEventListener("atlas-select", h);
    return () => window.removeEventListener("atlas-select", h);
  }, [selectGroup]);

  const runSearch = useCallback(
    async (q: string) => {
      const coord = q.match(/^\s*(-?\d+(?:\.\d+)?)\s*[,; ]\s*(-?\d+(?:\.\d+)?)\s*$/);
      if (coord) {
        const x = parseFloat(coord[1]);
        const z = parseFloat(coord[2]);
        setPin({ x, z, label: `${x}, ${z}` });
        mapRef.current?.flyTo(toLatLng(x, z), 6);
        notify(`Moved to X ${x}, Z ${z}`);
        return;
      }
      const r = await api.search(q, shard);
      setSearch(r);
      setResultsOpen(true);
      const hs = new URLSearchParams(location.hash.slice(1));
      hs.set("q", q);
      history.replaceState(null, "", "#" + hs.toString());
      // auto-select the best result (prefer one in the shard being viewed)
      const best = r.results.find((g) => g.shard === shard && (g.count ?? 0) > 0) || r.results[0];
      if (best && (best.count ?? 0) > 0) selectGroup(best, true, true);
    },
    [shard, selectGroup, notify]
  );

  useEffect(() => {
    const h = (ev: Event) => runSearch((ev as CustomEvent).detail);
    window.addEventListener("atlas-search", h);
    return () => window.removeEventListener("atlas-search", h);
  }, [runSearch]);

  const clearSelections = () => {
    setSelections([]);
    setLandmarkHL(null);
    setHighlightBiome(null);
  };

  // ------------------------------------------------------------------ actions
  const resetView = () => {
    if (!world || !mapRef.current) return;
    const half = (world.width * 4) / 2;
    mapRef.current.flyToBounds(L.latLngBounds(toLatLng(-half, -half), toLatLng(half, half)), { duration: 0.6 });
  };

  const exportPNG = async () => {
    const map = mapRef.current;
    const ov = overlayRef.current;
    if (!map || !ov) return;
    const size = map.getSize();
    const cv = document.createElement("canvas");
    cv.width = size.x;
    cv.height = size.y;
    const ctx = cv.getContext("2d")!;
    ctx.fillStyle = "#0a0c12";
    ctx.fillRect(0, 0, size.x, size.y);
    const mapRect = map.getContainer().getBoundingClientRect();
    if (layers.terrain) {
      const imgs = Array.from(map.getContainer().querySelectorAll<HTMLImageElement>(".terrain-tiles img.leaflet-tile-loaded"));
      for (const im of imgs) {
        const r = im.getBoundingClientRect();
        if (r.right < mapRect.left || r.left > mapRect.right || r.bottom < mapRect.top || r.top > mapRect.bottom) continue;
        try {
          ctx.drawImage(im, r.left - mapRect.left, r.top - mapRect.top, r.width, r.height);
        } catch {}
      }
    }
    if (heatRef.current) {
      const el = heatRef.current.getElement();
      if (el) {
        const r = el.getBoundingClientRect();
        ctx.globalAlpha = 0.75;
        ctx.drawImage(el, r.left - mapRect.left, r.top - mapRect.top, r.width, r.height);
        ctx.globalAlpha = 1;
      }
    }
    ov.render(ctx, map, size);
    const a = document.createElement("a");
    a.download = `dst_map_${shard.toLowerCase()}_${Date.now()}.png`;
    a.href = cv.toDataURL("image/png");
    a.click();
    notify("Exported current view as PNG");
  };

  const shareLink = () => {
    navigator.clipboard.writeText(location.href);
    notify("Map link copied (works on this PC while DST Map Viewer runs)");
  };

  const findNearest = async (x: number, z: number) => {
    setCtxMenu(null);
    setPin({ x, z });
    const rows = await api.nearest(shard, x, z, { k: 20 });
    setNearest({ x, z, rows });
    setSidebarOpen(true);
    setSideTab("tools");
  };

  if (error)
    return (
      <div className="fatal">
        <div className="loading-card">
          <div className="brand">DST Map Viewer</div>
          <p>Could not load the world: {error}</p>
          <p className="muted">Make sure Don't Starve Together has saved this world at least once, then press Retry.</p>
          <button onClick={load}>Retry</button>
        </div>
      </div>
    );

  const ctx: Ctx | null = world ? { world, shard, entities, prefabNames, prefabInfo, map: mapRef.current } : null;
  const importingOther = !!status?.importing;

  return (
    <div className={`app shard-${shard.toLowerCase()}`}>
      <div ref={mapDiv} className={`map ${tool !== "none" ? "tool-active" : ""}`} />
      <div className="map-vignette" />
      {!world && (
        <div className="loading">
          <div className="loading-card">
            <div className="brand">DST Map Viewer</div>
            <div className="spinner" />
            <div className="muted">Reading your world…</div>
          </div>
        </div>
      )}
      {ctx && (
        <>
          <TopBar
            ctx={ctx}
            search={search}
            runSearch={runSearch}
            clearSearch={() => {
              setSearch(null);
              clearSelections();
              const hs = new URLSearchParams(location.hash.slice(1));
              hs.delete("q");
              history.replaceState(null, "", "#" + hs.toString());
            }}
            selections={selections}
            selectGroup={selectGroup}
            clearSelections={clearSelections}
            onlyResults={onlyResults}
            setOnlyResults={setOnlyResults}
            heatPrefabs={heatPrefabs}
            setHeatPrefabs={setHeatPrefabs}
            openEntity={openEntity}
            fitPoints={fitPoints}
            resultsOpen={resultsOpen}
            setResultsOpen={setResultsOpen}
            toggleDrawer={() => setSidebarOpen((o) => !o)}
          />
          {sidebarOpen && (
            <Sidebar
              ctx={ctx}
              close={() => setSidebarOpen(false)}
              tab={sideTab}
              setTab={setSideTab}
              search={search}
              selections={selections}
              selectGroup={selectGroup}
              clearSelections={clearSelections}
              onlyResults={onlyResults}
              setOnlyResults={setOnlyResults}
              hiddenCats={hiddenCats}
              setHiddenCats={setHiddenCats}
              hiddenPrefabs={hiddenPrefabs}
              setHiddenPrefabs={setHiddenPrefabs}
              layers={layers}
              setLayers={setLayers}
              heatPrefabs={heatPrefabs}
              setHeatPrefabs={setHeatPrefabs}
              markers={markers}
              reloadMarkers={() => api.markers(shard).then(setMarkers)}
              openEntity={openEntity}
              fitPoints={fitPoints}
              measure={measure}
              setMeasure={setMeasure}
              tool={tool}
              setTool={setTool}
              nearest={nearest}
              findNearest={findNearest}
              pin={pin}
              setPin={setPin}
              exportPNG={exportPNG}
              shareLink={shareLink}
              iconScale={iconScale}
              setIconScale={setIconScale}
              status={status}
              notify={notify}
              setHighlightBiome={setHighlightBiome}
              highlightBiome={highlightBiome}
              switchShard={(s) => switchShard(s)}
            />
          )}
          <TopRight ctx={ctx} status={status} shards={status?.meta?.shards || [shard]} switchShard={(s) => switchShard(s)} notify={notify} />
          {(detail || clusterList) && (
            <EntityPanel
              ctx={ctx}
              detail={detail}
              cluster={clusterList}
              close={() => {
                setDetail(null);
                setClusterList(null);
              }}
              openEntity={openEntity}
              selectPrefab={(prefab) => {
                const p = prefabInfo[prefab];
                selectGroup({ shard, type: "prefab", target: prefab, score: 100, matched: prefab, label: p?.name, icon: p?.icon, count: p?.count, category: p?.category }, false, true);
              }}
              hidePrefab={(prefab) => setHiddenPrefabs((s) => new Set([...s, prefab]))}
              addMarker={async (name, x, z) => {
                await api.addMarker({ shard, name, x, z, color: "#ffcc33", icon: "", note: "", collection: "Default" });
                setMarkers(await api.markers(shard));
                notify("Marker added");
              }}
              center={(x, z) => mapRef.current?.flyTo(toLatLng(x, z), Math.max(mapRef.current.getZoom(), 6.5), { duration: 0.6 })}
              notify={notify}
            />
          )}
          <div className="map-controls">
            <button title="Zoom in" onClick={() => mapRef.current?.zoomIn()}>+</button>
            <button title="Zoom out" onClick={() => mapRef.current?.zoomOut()}>−</button>
            <button title="Show the whole world" onClick={resetView}>⤢</button>
            <button
              title="Full screen"
              onClick={() => (document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen())}
            >
              ⛶
            </button>
            <button title="Measure distance" className={tool === "measure" ? "on" : ""} onClick={() => { setTool(tool === "measure" ? "none" : "measure"); setSidebarOpen(true); setSideTab("tools"); }}>📏</button>
            <button title="Add marker (click on map)" className={tool === "marker" ? "on" : ""} onClick={() => setTool(tool === "marker" ? "none" : "marker")}>📍</button>
            <button title="Export current view as PNG" onClick={exportPNG}>🖼</button>
          </div>
          <div className="statusbar">
            <span>
              {cursor ? (
                <>
                  X <b>{fmtCoord(cursor.x)}</b> &nbsp; Z <b>{fmtCoord(cursor.z)}</b> &nbsp; tile ({Math.round(cursor.x / 4 + world!.width / 2)},{" "}
                  {Math.round(cursor.z / 4 + world!.height / 2)})
                </>
              ) : (
                "Move the mouse over the map"
              )}
            </span>
            <span>zoom {zoom.toFixed(1)}</span>
            {importingOther && <span className="busy">reading save…</span>}
            <span className="sb-right">
              {world!.meta_all?.cluster_name} · {shard === "Master" ? "Surface" : shard} · saved {fmtTime(world!.source_mtime)}
            </span>
          </div>
          {ctxMenu && (
            <div className="ctxmenu" style={{ left: ctxMenu.px, top: ctxMenu.py }} onMouseLeave={() => setCtxMenu(null)}>
              <div className="ctx-title">X {fmtCoord(ctxMenu.x)}, Z {fmtCoord(ctxMenu.z)}</div>
              <button onClick={() => findNearest(ctxMenu.x, ctxMenu.z)}>Nearest things from here</button>
              <button
                onClick={async () => {
                  const name = prompt("Marker name", "Waypoint");
                  if (name) {
                    await api.addMarker({ shard, name, x: ctxMenu.x, z: ctxMenu.z, color: "#ffcc33", icon: "", note: "", collection: "Default" });
                    setMarkers(await api.markers(shard));
                  }
                  setCtxMenu(null);
                }}
              >
                Add marker here
              </button>
              <button
                onClick={() => {
                  setTool("measure");
                  setMeasure([{ x: ctxMenu.x, z: ctxMenu.z }]);
                  setSidebarOpen(true);
                  setSideTab("tools");
                  setCtxMenu(null);
                }}
              >
                Measure from here
              </button>
              <button
                onClick={() => {
                  navigator.clipboard.writeText(`${fmtCoord(ctxMenu.x)}, ${fmtCoord(ctxMenu.z)}`);
                  notify("Coordinates copied");
                  setCtxMenu(null);
                }}
              >
                Copy coordinates
              </button>
            </div>
          )}
          {toast && <div className="toast">{toast}</div>}
        </>
      )}
    </div>
  );
}

function parseHash() {
  const h = new URLSearchParams(location.hash.slice(1));
  const num = (k: string) => (h.get(k) != null ? parseFloat(h.get(k)!) : undefined);
  return { x: num("x"), z: num("z"), zoom: num("zoom"), q: h.get("q") || undefined, shard: h.get("shard") || undefined };
}

export { fmtTime };
