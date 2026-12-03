"use client";

import { useEffect } from "react";
import { CircleMarker, MapContainer, TileLayer, Tooltip, useMap } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import type { Scored } from "@/lib/score";

const DAEGU: [number, number] = [35.8714, 128.6014];

function FlyTo({ p }: { p: Scored | undefined }) {
  const map = useMap();
  useEffect(() => {
    if (p) map.flyTo([p.lat, p.lng], Math.max(map.getZoom(), 15), { duration: 0.6 });
  }, [p, map]);
  return null;
}

const color = (s: number) => (s >= 80 ? "#16a34a" : s >= 65 ? "#ca8a04" : "#9ca3af");

export default function Map({
  places,
  selectedId,
  onSelect,
}: {
  places: Scored[];
  selectedId: number | null;
  onSelect: (id: number) => void;
}) {
  return (
    <MapContainer center={DAEGU} zoom={12} className="map" scrollWheelZoom>
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      <FlyTo p={places.find((p) => p.id === selectedId)} />
      {places.map((p) => (
        <CircleMarker
          key={p.id}
          center={[p.lat, p.lng]}
          radius={p.id === selectedId ? 11 : 7}
          pathOptions={{ color: "#fff", weight: 1.5, fillColor: color(p.score), fillOpacity: 0.9 }}
          eventHandlers={{ click: () => onSelect(p.id) }}
        >
          <Tooltip>
            {p.name} · {p.score}
          </Tooltip>
        </CircleMarker>
      ))}
    </MapContainer>
  );
}
