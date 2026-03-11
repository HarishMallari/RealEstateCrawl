"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer,
} from "recharts";
import {
  fetchProperty,
  fetchPriceHistory,
  fetchCrossPlatform,
} from "@/lib/api";
import {
  formatPrice, formatArea, formatPricePerSqft, platformName,
  scoreColor, zoneColor,
} from "@/lib/format";

export default function PropertyDetailPage() {
  const { id } = useParams();
  const [property, setProperty] = useState<any>(null);
  const [history, setHistory] = useState<any[]>([]);
  const [crossPlatform, setCrossPlatform] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function load() {
      try {
        const [propRes, histRes, crossRes] = await Promise.all([
          fetchProperty(id as string),
          fetchPriceHistory(id as string),
          fetchCrossPlatform(id as string),
        ]);
        setProperty(propRes.data);

        // Price history: API returns {property_id, history: [{price, price_per_sqft, source, recorded_at}]}
        const histData = histRes.data?.history || [];
        setHistory(histData.map((h: any) => ({
          date: h.recorded_at ? new Date(h.recorded_at).toLocaleDateString() : "",
          price: h.price,
          price_per_sqft: h.price_per_sqft,
        })));

        // Cross-platform: API returns {property_id, locality, bhk_type, platforms: {key: {price, price_per_sqft, url, last_seen}}}
        const cpData = crossRes.data?.platforms || {};
        setCrossPlatform(Object.entries(cpData).map(([plat, val]: [string, any]) => ({
          platform: plat,
          price: val.price,
          price_per_sqft: val.price_per_sqft,
          url: val.url,
        })));
      } catch (err) {
        console.error(err);
      } finally {
        setLoading(false);
      }
    }
    if (id) load();
  }, [id]);

  if (loading)
    return (
      <div className="flex justify-center py-20">
        <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-blue-500" />
      </div>
    );

  if (!property)
    return <div className="text-center py-20 text-slate-400">Property not found</div>;

  const p = property;

  return (
    <div className="space-y-6 max-w-5xl">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-white">
          {p.bhk_type || "Property"} in {p.locality_name || "Bangalore"}
        </h1>
        <div className="flex flex-wrap items-center gap-3 mt-2 text-sm text-slate-400">
          <span className="flex items-center gap-1">
            <span className={`w-2 h-2 rounded-full ${zoneColor(p.zone)}`} />
            {p.zone} Bangalore
          </span>
          <span>•</span>
          <span>{p.locality_name}</span>
          <span>•</span>
          <span className="badge-blue">{platformName(p.primary_source)}</span>
          {p.rera_registered && <span className="badge-green">RERA ✓</span>}
        </div>
      </div>

      {/* Price & Key Stats */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <div className="stat-card">
          <span className="stat-label">Price</span>
          <span className="stat-value text-2xl">{formatPrice(p.price)}</span>
        </div>
        <div className="stat-card">
          <span className="stat-label">Price / sqft</span>
          <span className="stat-value text-2xl">
            {formatPricePerSqft(p.price_per_sqft)}
          </span>
        </div>
        <div className="stat-card">
          <span className="stat-label">Area</span>
          <span className="stat-value text-2xl">
            {formatArea(p.super_buildup_area_sqft)}
          </span>
        </div>
        <div className="stat-card">
          <span className="stat-label">Config</span>
          <span className="stat-value text-2xl">
            {p.bhk_type || "–"}
          </span>
        </div>
      </div>

      {/* Details Grid */}
      <div className="card">
        <h3 className="text-lg font-semibold mb-4">Property Details</h3>
        <div className="grid grid-cols-2 md:grid-cols-3 gap-y-4 gap-x-8 text-sm">
          {[
            ["Property Type", p.property_type?.replace(/_/g, " ")],
            ["Furnishing", p.furnishing?.replace(/_/g, " ")],
            ["Possession", p.possession_status?.replace(/_/g, " ")],
            ["Floor", p.floor_number != null ? `${p.floor_number} / ${p.total_floors || "–"}` : "–"],
            ["Facing", p.facing],
            ["Builder", p.builder_name],
            ["Project", p.project_name],
            ["Carpet Area", formatArea(p.carpet_area_sqft)],
            ["Built-up Area", formatArea(p.super_buildup_area_sqft)],
            ["RERA ID", p.rera_id],
            ["Pincode", p.pincode],
          ].map(([label, value]) => (
            <div key={String(label)}>
              <span className="text-slate-400">{label}</span>
              <p className="text-white font-medium mt-0.5">
                {value || "—"}
              </p>
            </div>
          ))}
        </div>
      </div>

      {/* Price History */}
      {history.length > 0 && (
        <div className="card">
          <h3 className="text-lg font-semibold mb-4">Price History</h3>
          <ResponsiveContainer width="100%" height={250}>
            <LineChart data={history}>
              <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
              <XAxis dataKey="date" stroke="#94a3b8" fontSize={11} />
              <YAxis stroke="#94a3b8" fontSize={11} />
              <Tooltip
                contentStyle={{
                  background: "#1e293b",
                  border: "1px solid #334155",
                  borderRadius: "0.5rem",
                }}
                formatter={(val: number) => formatPrice(val)}
              />
              <Line
                type="monotone"
                dataKey="price"
                stroke="#10b981"
                strokeWidth={2}
                dot
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Cross-Platform Comparison */}
      {crossPlatform.length > 0 && (
        <div className="card">
          <h3 className="text-lg font-semibold mb-4">
            Same Property on Other Platforms
          </h3>
          <div className="space-y-3">
            {crossPlatform.map((cp: any, i: number) => (
              <div
                key={i}
                className="flex items-center justify-between bg-slate-700/50 rounded-lg px-4 py-3"
              >
                <div>
                  <span className="badge-blue">{platformName(cp.platform)}</span>
                  <span className="ml-3 text-sm text-slate-300">
                    {cp.title}
                  </span>
                </div>
                <div className="text-right">
                  <span className="text-white font-semibold">
                    {formatPrice(cp.price)}
                  </span>
                  <span className="ml-2 text-sm text-slate-400">
                    {formatPricePerSqft(cp.price_per_sqft)}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* External Link */}
      {p.source_url && (
        <a
          href={p.source_url}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-2 px-4 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-sm font-medium transition-colors"
        >
          View on {platformName(p.primary_source)}
          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
              d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14" />
          </svg>
        </a>
      )}
    </div>
  );
}
