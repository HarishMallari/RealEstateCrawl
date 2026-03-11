"use client";

import { useEffect, useState } from "react";
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, Cell,
} from "recharts";
import {
  fetchLocalities,
  fetchLocalityStats,
  compareLocalities,
} from "@/lib/api";
import {
  formatPrice,
  formatPricePerSqft,
  formatChange,
  formatNumber,
  zoneColor,
} from "@/lib/format";

const ZONES = ["all", "north", "south", "east", "west", "central"];
const ZONE_COLORS: Record<string, string> = {
  north: "#0ea5e9",
  south: "#10b981",
  east: "#f59e0b",
  west: "#a855f7",
  central: "#ef4444",
};

export default function LocalitiesPage() {
  const [localities, setLocalities] = useState<any[]>([]);
  const [stats, setStats] = useState<any[]>([]);
  const [zone, setZone] = useState("all");
  const [compareNames, setCompareNames] = useState<string[]>([]);
  const [compareResult, setCompareResult] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function load() {
      setLoading(true);
      try {
        const [locRes, statRes] = await Promise.all([
          fetchLocalities(zone === "all" ? undefined : zone),
          fetchLocalityStats(),
        ]);
        setLocalities(locRes.data || []);
        setStats(statRes.data || []);
      } catch (err) {
        console.error(err);
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [zone]);

  const handleCompare = async () => {
    if (compareNames.length < 2) return;
    try {
      const res = await compareLocalities(compareNames);
      setCompareResult(res.data?.localities || []);
    } catch (err) {
      console.error(err);
    }
  };

  const toggleCompare = (name: string) => {
    setCompareNames((prev) =>
      prev.includes(name)
        ? prev.filter((n) => n !== name)
        : prev.length < 5
        ? [...prev, name]
        : prev
    );
  };

  // Chart data: top localities by avg price
  const chartData = stats
    .filter((s: any) => s.avg_price_per_sqft)
    .sort((a: any, b: any) => b.avg_price_per_sqft - a.avg_price_per_sqft)
    .slice(0, 15)
    .map((s: any) => ({
      name: s.locality_name,
      avg_price: Math.round(s.avg_price_per_sqft),
      zone: s.zone,
    }));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Localities</h1>
        <p className="text-slate-400 text-sm mt-1">
          Bangalore locality analysis & comparison
        </p>
      </div>

      {/* Zone Filter */}
      <div className="flex flex-wrap gap-2">
        {ZONES.map((z) => (
          <button
            key={z}
            onClick={() => setZone(z)}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
              zone === z
                ? "bg-blue-600 text-white"
                : "bg-slate-700 text-slate-300 hover:bg-slate-600"
            }`}
          >
            {z === "all" ? "All Zones" : z.charAt(0).toUpperCase() + z.slice(1)}
          </button>
        ))}
      </div>

      {/* Price Chart */}
      {chartData.length > 0 && (
        <div className="card">
          <h3 className="text-lg font-semibold mb-4">
            Top Localities by Avg Price/sqft
          </h3>
          <ResponsiveContainer width="100%" height={400}>
            <BarChart data={chartData} layout="vertical">
              <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
              <XAxis type="number" stroke="#94a3b8" fontSize={11} />
              <YAxis
                type="category"
                dataKey="name"
                stroke="#94a3b8"
                fontSize={11}
                width={120}
              />
              <Tooltip
                contentStyle={{
                  background: "#1e293b",
                  border: "1px solid #334155",
                  borderRadius: "0.5rem",
                }}
                formatter={(v: number) => [`₹${v.toLocaleString()}/sqft`, "Avg Price"]}
              />
              <Bar dataKey="avg_price" radius={[0, 4, 4, 0]}>
                {chartData.map((item, i) => (
                  <Cell
                    key={i}
                    fill={ZONE_COLORS[item.zone?.toLowerCase()] || "#3b82f6"}
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Compare section */}
      {compareNames.length >= 2 && (
        <div className="card">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-lg font-semibold">
              Compare ({compareNames.length} selected)
            </h3>
            <button
              onClick={handleCompare}
              className="px-4 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-sm"
            >
              Compare Now
            </button>
          </div>
          <div className="flex flex-wrap gap-2">
            {compareNames.map((name) => (
              <span
                key={name}
                className="badge-blue cursor-pointer"
                onClick={() => toggleCompare(name)}
              >
                {name} ✕
              </span>
            ))}
          </div>
          {compareResult.length > 0 && (
            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-slate-400 border-b border-slate-700">
                    <th className="text-left py-2 px-3">Locality</th>
                    <th className="text-right py-2 px-3">Avg ₹/sqft</th>
                    <th className="text-right py-2 px-3">Median ₹/sqft</th>
                    <th className="text-right py-2 px-3">1Y Growth</th>
                    <th className="text-right py-2 px-3">Listings</th>
                  </tr>
                </thead>
                <tbody>
                  {compareResult.map((c: any) => {
                    const change = formatChange(c.price_change_1y_pct);
                    return (
                      <tr key={c.locality_name} className="border-b border-slate-700/50">
                        <td className="py-2 px-3 font-medium text-white">
                          {c.locality_name}
                        </td>
                        <td className="py-2 px-3 text-right">
                          {formatPricePerSqft(c.avg_price_per_sqft)}
                        </td>
                        <td className="py-2 px-3 text-right">
                          {formatPricePerSqft(c.median_price_per_sqft)}
                        </td>
                        <td className={`py-2 px-3 text-right ${change.isPositive ? "text-emerald-400" : "text-red-400"}`}>
                          {change.text}
                        </td>
                        <td className="py-2 px-3 text-right">
                          {formatNumber(c.total_listings)}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Locality List */}
      {loading ? (
        <div className="flex justify-center py-12">
          <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-500" />
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {localities.map((loc: any) => {
            const stat = stats.find(
              (s: any) => s.locality_name === loc.canonical_name
            );
            const change = formatChange(stat?.price_change_1y_pct);
            const isSelected = compareNames.includes(loc.canonical_name);

            return (
              <div
                key={loc.canonical_name}
                className={`card cursor-pointer transition-colors ${
                  isSelected ? "border-blue-500" : "hover:border-slate-600"
                }`}
                onClick={() => toggleCompare(loc.canonical_name)}
              >
                <div className="flex items-center justify-between mb-3">
                  <h4 className="font-semibold text-white">
                    {loc.canonical_name}
                  </h4>
                  <span
                    className={`w-3 h-3 rounded-full ${zoneColor(loc.zone)}`}
                    title={loc.zone}
                  />
                </div>
                <div className="space-y-1 text-sm">
                  <div className="flex justify-between">
                    <span className="text-slate-400">Avg ₹/sqft</span>
                    <span className="text-white">
                      {stat ? formatPricePerSqft(stat.avg_price_per_sqft) : "—"}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-400">1Y Growth</span>
                    <span
                      className={
                        change.isPositive ? "text-emerald-400" : "text-red-400"
                      }
                    >
                      {change.text}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-400">Listings</span>
                    <span className="text-white">
                      {stat ? formatNumber(stat.total_listings) : "0"}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-400">Infra Score</span>
                    <span className="text-white">
                      {loc.infrastructure_score || "—"}/100
                    </span>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
