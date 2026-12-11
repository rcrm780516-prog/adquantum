// Declaración mínima de Leaflet 1.9.4 cargado globalmente en index.html
interface LeafletLatLng {
  lat: number;
  lng: number;
}
interface LeafletLayer {
  addTo(target: LeafletMap | LeafletLayerGroup): this;
  bindPopup(html: string): this;
}
interface LeafletLayerGroup extends LeafletLayer {
  clearLayers(): this;
}
interface LeafletMap {
  setView(center: [number, number], zoom: number, options?: Record<string, unknown>): this;
  fitBounds(bounds: [number, number][], options?: Record<string, unknown>): this;
  on(event: string, fn: (e: { latlng: LeafletLatLng }) => void): this;
  remove(): void;
  invalidateSize(): void;
}
interface LeafletStatic {
  map(el: HTMLElement, options?: Record<string, unknown>): LeafletMap;
  tileLayer(url: string, options?: Record<string, unknown>): LeafletLayer;
  layerGroup(): LeafletLayerGroup;
  circle(latlng: [number, number], options?: Record<string, unknown>): LeafletLayer;
  circleMarker(latlng: [number, number], options?: Record<string, unknown>): LeafletLayer;
}

declare global {
  interface Window {
    L?: LeafletStatic;
  }
}

export {};
