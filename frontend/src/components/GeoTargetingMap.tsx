import { useEffect, useRef } from "react";

export interface MapGeoPin {
  id: string;
  name: string;
  label: string;
  kind: "colonia" | "city" | "country";
  country_code: string;
  latitude: number;
  longitude: number;
  radius_km: number;
  city_key?: string | null;
}

interface GeoTargetingMapProps {
  scope: "LOCAL" | "NATIONAL" | "INTERNATIONAL";
  pins: MapGeoPin[];
  onMapClick?: (lat: number, lng: number) => void;
}

/**
 * Mapa interactivo en tema Negro Obsidiana + Dorado Metálico (CartoDB Dark Matter + Leaflet).
 * Dibuja pines dorados y radios de alcance en tiempo real para países, ciudades y colonias.
 */
export function GeoTargetingMap({ scope, pins, onMapClick }: GeoTargetingMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<ReturnType<NonNullable<typeof window.L>["map"]> | null>(null);
  const layerRef = useRef<ReturnType<NonNullable<typeof window.L>["layerGroup"]> | null>(null);
  const onClickRef = useRef(onMapClick);
  onClickRef.current = onMapClick;

  useEffect(() => {
    const el = containerRef.current;
    const L = window.L;
    if (!el || !L || mapRef.current) return;

    const map = L.map(el, {
      center: [23.6345, -102.5528], // Centro de México por defecto
      zoom: 5,
      zoomControl: true,
      scrollWheelZoom: true,
    });

    L.tileLayer("https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png", {
      attribution: "&copy; OpenStreetMap &copy; CARTO",
      subdomains: "abcd",
      maxZoom: 19,
    }).addTo(map);

    const group = L.layerGroup().addTo(map);
    map.on("click", (e) => {
      if (onClickRef.current) {
        onClickRef.current(Number(e.latlng.lat.toFixed(5)), Number(e.latlng.lng.toFixed(5)));
      }
    });

    mapRef.current = map;
    layerRef.current = group;

    const timer = window.setTimeout(() => map.invalidateSize(), 150);
    return () => {
      window.clearTimeout(timer);
      map.remove();
      mapRef.current = null;
      layerRef.current = null;
    };
  }, []);

  useEffect(() => {
    const L = window.L;
    const map = mapRef.current;
    const group = layerRef.current;
    if (!L || !map || !group) return;

    group.clearLayers();

    if (pins.length === 0) {
      map.setView([23.6345, -102.5528], scope === "INTERNATIONAL" ? 3 : 5);
      return;
    }

    const bounds: [number, number][] = [];
    for (const pin of pins) {
      const coords: [number, number] = [pin.latitude, pin.longitude];
      bounds.push(coords);

      const radiusMeters =
        pin.kind === "country"
          ? 280_000
          : Math.max(1, pin.radius_km) * 1000;

      L.circle(coords, {
        radius: radiusMeters,
        color: "#f6d086",
        weight: 2,
        fillColor: "#e2a44c",
        fillOpacity: pin.kind === "country" ? 0.14 : 0.22,
      })
        .bindPopup(
          `<div style="color:#0b0c10;font-size:12px;"><strong>${pin.label}</strong><br/>${
            pin.kind === "country" ? "Alcance país completo" : `Radio: ${pin.radius_km} km`
          }</div>`,
        )
        .addTo(group);

      L.circleMarker(coords, {
        radius: 7,
        color: "#090a0e",
        weight: 2,
        fillColor: "#f6d086",
        fillOpacity: 1,
      })
        .bindPopup(`<div style="color:#0b0c10;font-size:12px;"><strong>${pin.label}</strong></div>`)
        .addTo(group);
    }

    if (bounds.length === 1) {
      const only = pins[0];
      const zoom = only.kind === "country" ? 5 : only.kind === "colonia" ? 12 : 10;
      map.setView(bounds[0], zoom);
    } else {
      map.fitBounds(bounds, { padding: [45, 45], maxZoom: scope === "LOCAL" ? 11 : 5 });
    }
  }, [pins, scope]);

  return (
    <div className="relative overflow-hidden rounded-xl border border-line bg-ink">
      <div ref={containerRef} className="h-[340px] w-full z-0" />
      <div className="pointer-events-none absolute bottom-3 left-3 z-[400] rounded-lg border border-brand/30 bg-ink/90 px-3 py-1.5 text-[11px] text-slate-200 backdrop-blur">
        {scope === "LOCAL"
          ? "💡 Haz clic en cualquier punto del mapa para marcar tu colonia o zona exacta"
          : scope === "NATIONAL"
            ? "🇲🇽 Cobertura nacional activa en el mapa"
            : "🌎 Cobertura internacional multi-país activa"}
      </div>
    </div>
  );
}
