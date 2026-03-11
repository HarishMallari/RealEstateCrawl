"use client";

import { useEffect, useState, useMemo } from "react";
import dynamic from "next/dynamic";
import { fetchHeatmapData } from "@/lib/api";
import { formatPrice, formatPricePerSqft, zoneColor } from "@/lib/format";

// Dynamically import leaflet (no SSR)
const MapContainer = dynamic(
  () => import("react-leaflet").then((m) => m.MapContainer),
  { ssr: false }
);
const TileLayer = dynamic(
  () => import("react-leaflet").then((m) => m.TileLayer),
  { ssr: false }
);
const CircleMarker = dynamic(
  () => import("react-leaflet").then((m) => m.CircleMarker),
  { ssr: false }
);
const Popup = dynamic(
  () => import("react-leaflet").then((m) => m.Popup),
  { ssr: false }
);

// Bangalore center coordinates
const BLR_CENTER: [number, number] = [12.9716, 77.5946];
const BLR_ZOOM = 11;

function priceColor(pricePerSqft: number): string {
  if (pricePerSqft >= 15000) return "#ef4444"; // red — very expensive
  if (pricePerSqft >= 10000) return "#f97316"; // orange — expensive
  if (pricePerSqft >= 7000) return "#eab308";  // yellow — moderate
  if (pricePerSqft >= 5000) return "#22c55e";  // green — affordable
  return "#3b82f6";                             // blue — budget
}

function priceRadius(count: number): number {
  if (count >= 100) return 18;
  if (count >= 50) return 14;
  if (count >= 20) return 10;
  return 7;
}

export default function HeatmapPage() {
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState("all");

  useEffect(() => {
    async function load() {
      try {
        const res = await fetchHeatmapData();
        setData(res.data?.points || []);
      } catch (err) {
        console.error(err);
      } finally {
        setLoading(false);
      }
    }
    load();
  }, []);

  const filteredData = useMemo(() => {
    if (filter === "all") return data;
    return data.filter((d: any) => d.zone?.toLowerCase() === filter);
  }, [data, filter]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Price Heatmap</h1>
        <p className="text-slate-400 text-sm mt-1">
          Bangalore property prices visualized geographically
        </p>
      </div>

      {/* Legend + Filter */}
      <div className="card">
        <div className="flex flex-wrap items-center justify-between gap-4">
          {/* Zone filter */}
          <div className="flex gap-2">
            {["all", "north", "south", "east", "west", "central"].map((z) => (
              <button
                key={z}
                onClick={() => setFilter(z)}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-colors ${
                  filter === z
                    ? "bg-blue-600 text-white"
                    : "bg-slate-700 text-slate-300 hover:bg-slate-600"
                }`}
              >
                {z === "all" ? "All" : z.charAt(0).toUpperCase() + z.slice(1)}
              </button>
            ))}
          </div>

          {/* Price legend */}
          <div className="flex items-center gap-4 text-xs text-slate-400">
            <span className="flex items-center gap-1">
              <span className="w-3 h-3 rounded-full bg-blue-500" /> &lt;₹5k/sqft
            </span>
            <span className="flex items-center gap-1">
              <span className="w-3 h-3 rounded-full bg-green-500" /> ₹5k–7k
            </span>
            <span className="flex items-center gap-1">
              <span className="w-3 h-3 rounded-full bg-yellow-500" /> ₹7k–10k
            </span>
            <span className="flex items-center gap-1">
              <span className="w-3 h-3 rounded-full bg-orange-500" /> ₹10k–15k
            </span>
            <span className="flex items-center gap-1">
              <span className="w-3 h-3 rounded-full bg-red-500" /> &gt;₹15k
            </span>
          </div>
        </div>
      </div>

      {/* Map */}
      {loading ? (
        <div className="flex justify-center py-20">
          <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-blue-500" />
        </div>
      ) : (
        <div className="card p-0 overflow-hidden" style={{ height: "600px" }}>
          <MapContainer
            center={BLR_CENTER}
            zoom={BLR_ZOOM}
            style={{ height: "100%", width: "100%" }}
            scrollWheelZoom
          >
            <TileLayer
              url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
              attribution='&copy; <a href="https://carto.com/">CARTO</a>'
            />
            {filteredData.map((point: any, i: number) => {
              if (!point.lat || !point.lng) return null;
              const color = priceColor(point.price_per_sqft || 0);
              const radius = priceRadius(point.listing_count || 1);

              return (
                <CircleMarker
                  key={i}
                  center={[point.lat, point.lng]}
                  radius={radius}
                  pathOptions={{
                    fillColor: color,
                    fillOpacity: 0.7,
                    color: color,
                    weight: 1,
                  }}
                >
                  <Popup>
                    <div className="text-sm min-w-[180px]">
                      <h4 className="font-semibold text-base mb-1">
                        {point.locality}
                      </h4>
                      <div className="space-y-1">
                        <div className="flex justify-between">
                          <span className="text-slate-400">Avg Rs/sqft</span>
                          <span className="font-medium">
                            Rs{Math.round(point.price_per_sqft || 0).toLocaleString()}
                          </span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-slate-400">Listings</span>
                          <span>{point.listing_count || 0}</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-slate-400">Zone</span>
                          <span className="capitalize">{point.zone || "—"}</span>
                        </div>
                      </div>
                    </div>
                  </Popup>
                </CircleMarker>
              );
            })}
          </MapContainer>
        </div>
      )}

      {/* Stats below map */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="stat-card">
          <span className="stat-label">Localities Mapped</span>
          <span className="stat-value">{filteredData.length}</span>
        </div>
        <div className="stat-card">
          <span className="stat-label">Highest Avg ₹/sqft</span>
          <span className="stat-value text-xl">
            {filteredData.length
              ? `₹${Math.max(
                  ...filteredData.map((d: any) => d.price_per_sqft || 0)
                ).toLocaleString()}`
              : "—"}
          </span>
        </div>
        <div className="stat-card">
          <span className="stat-label">Lowest Avg ₹/sqft</span>
          <span className="stat-value text-xl">
            {filteredData.length
              ? `₹${Math.min(
                  ...filteredData
                    .filter((d: any) => d.price_per_sqft > 0)
                    .map((d: any) => d.price_per_sqft)
                ).toLocaleString()}`
              : "—"}
          </span>
        </div>
        <div className="stat-card">
          <span className="stat-label">Total Listings</span>
          <span className="stat-value">
            {filteredData
              .reduce((s: number, d: any) => s + (d.listing_count || 0), 0)
              .toLocaleString()}
          </span>
        </div>
      </div>
    </div>
  );
}
