import React, { useEffect, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";

const COLORS = { high: "#ef555b", moderate: "#f3c657", low: "#43b783", unclassified: "#aab5bd" };
const LABELS = { high: "High or Critical", moderate: "Medium", low: "Low", unclassified: "Unclassified" };

export function IncidentMap({ data, onSelect }) {
  const container = useRef(null);
  const layers = useRef(null);
  const onSelectRef = useRef(onSelect);
  const [tileError, setTileError] = useState(false);
  onSelectRef.current = onSelect;

  useEffect(() => {
    const map = L.map(container.current, { scrollWheelZoom: false }).setView([40.7128, -73.97], 10);
    const tiles = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>',
    }).addTo(map);
    tiles.on("tileerror", () => setTileError(true));
    layers.current = L.layerGroup().addTo(map);
    return () => { layers.current = null; map.remove(); };
  }, []);

  useEffect(() => {
    const layer = layers.current;
    if (!layer) return;
    layer.clearLayers();
    if (!data) return;
    for (const zone of data.zones) {
      const color = COLORS[zone.band];
      const hint = `${LABELS[zone.band]} · ${zone.count} incident${zone.count === 1 ? "" : "s"}`
        + (zone.reassessment_count ? ` · ${zone.reassessment_count} for reassessment` : "");
      L.rectangle([[zone.south, zone.west], [zone.north, zone.east]], {
        color, weight: 1, fillOpacity: .3,
      }).bindTooltip(hint).addTo(layer);
    }
    for (const point of data.points) {
      const marker = L.circleMarker([point.latitude, point.longitude], {
        radius: 4, color: "#0e1713", weight: 1, fillColor: COLORS[point.band], fillOpacity: 1,
      });
      marker.bindTooltip(`Incident #${point.incident_id} · ${LABELS[point.band]}${point.precision === "approximate" ? " · approximate location" : ""}`);
      marker.on("click", () => onSelectRef.current(point.incident_id)).addTo(layer);
    }
  }, [data]);

  return (
    <>
      <div className="incident-map" ref={container} role="region" aria-label="New York City incident heat map" />
      <div className="map-legend" aria-label="Map legend">
        {Object.entries(LABELS).map(([band, label]) => <span key={band}><i style={{ background: COLORS[band] }} />{label}</span>)}
      </div>
      {data && <p className="muted map-note">
        {data.points.length} mapped · {data.unmapped_count} without a mappable location.
        Zones show the highest saved threat level in the selected results.
      </p>}
      {tileError && <p className="muted map-note">Base map tiles are unavailable. Incident overlays are still visible.</p>}
    </>
  );
}
