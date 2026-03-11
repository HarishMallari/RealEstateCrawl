"use client";

import { useEffect, useState } from "react";
import {
  BarChart, Bar, LineChart, Line, PieChart, Pie, Cell,
  XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend,
} from "recharts";
import {
  fetchDashboardSummary,
  fetchPriceDistribution,
  fetchPriceTrends,
  fetchPlatformComparison,
  fetchReraCompliance,
  fetchDataFreshness,
} from "@/lib/api";
import { formatPrice, formatNumber, formatChange, platformName } from "@/lib/format";

const CHART_COLORS = [
  "#3b82f6", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6",
  "#ec4899", "#06b6d4", "#84cc16", "#f97316", "#6366f1",
  "#14b8a6", "#e11d48", "#a855f7",
];

interface DashboardSummary {
  total_properties: number;
  total_localities: number;
  avg_price_per_sqft: number | null;
  median_price_per_sqft: number | null;
  platforms_active: number;
  last_scrape_time: string | null;
  price_by_zone: Record<string, number>;
  top_localities: Array<{ name: string; listing_count: number; avg_price_per_sqft: number | null }>;
  recent_alerts: Array<{ type: string; severity: string; title: string; created_at: string }>;
}

export default function DashboardPage() {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [priceDistribution, setPriceDistribution] = useState<any[]>([]);
  const [priceTrends, setPriceTrends] = useState<any[]>([]);
  const [platforms, setPlatforms] = useState<any[]>([]);
  const [reraData, setReraData] = useState<any>(null);
  const [freshness, setFreshness] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function load() {
      try {
        const [sumRes, distRes, trendRes, platRes, reraRes, freshRes] =
          await Promise.all([
            fetchDashboardSummary(),
            fetchPriceDistribution(),
            fetchPriceTrends(),
            fetchPlatformComparison(),
            fetchReraCompliance(),
            fetchDataFreshness(),
          ]);

        setSummary(sumRes.data);

        // Transform price distribution: bins + counts → [{range, count}]
        const dist = distRes.data;
        if (dist?.bins?.length && dist?.counts?.length) {
          const bars = dist.counts.map((count: number, i: number) => ({
            range: `${Math.round(dist.bins[i])}–${Math.round(dist.bins[i + 1] || dist.bins[i])}`,
            count,
          }));
          setPriceDistribution(bars);
        }

        // Transform price trends: dates + prices → [{date, avg_price_per_sqft}]
        const trend = trendRes.data;
        if (trend?.dates?.length && trend?.prices?.length) {
          const trendArr = trend.dates.map((date: string, i: number) => ({
            date,
            avg_price_per_sqft: trend.prices[i],
          }));
          setPriceTrends(trendArr);
        }

        // Transform platform comparison: {platforms: {key: {listing_count,...}}} → [{platform, listings}]
        const platObj = platRes.data?.platforms;
        if (platObj && typeof platObj === "object") {
          const platArr = Object.entries(platObj).map(([key, val]: [string, any]) => ({
            platform: key,
            listings: val.listing_count || 0,
            avg_ppsf: val.avg_price_per_sqft,
          }));
          platArr.sort((a, b) => b.listings - a.listings);
          setPlatforms(platArr);
        }

        // RERA compliance: {total_properties, rera_registered, compliance_pct, by_zone}
        setReraData(reraRes.data);

        // Transform data freshness: {platforms: {key: {...}}} → [{platform,...}]
        const freshObj = freshRes.data?.platforms;
        if (freshObj && typeof freshObj === "object") {
          const freshArr = Object.entries(freshObj).map(([key, val]: [string, any]) => {
            const lastScraped = val.last_scraped ? new Date(val.last_scraped) : null;
            const hoursAgo = lastScraped
              ? Math.round((Date.now() - lastScraped.getTime()) / 3600000)
              : null;
            return {
              platform: key,
              total_listings: val.last_listing_count || 0,
              last_scraped: val.last_scraped,
              hours_ago: hoursAgo,
            };
          });
          setFreshness(freshArr);
        }
      } catch (err) {
        console.error("Dashboard load error:", err);
      } finally {
        setLoading(false);
      }
    }
    load();
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-500" />
      </div>
    );
  }

  // Zone price data for chart
  const zonePriceData = summary?.price_by_zone
    ? Object.entries(summary.price_by_zone).map(([zone, avg]) => ({
        zone: zone.charAt(0).toUpperCase() + zone.slice(1),
        avg_price: Math.round(avg),
      }))
    : [];

  // RERA data for pie chart
  const reraChartData = reraData
    ? [
        { name: "RERA Registered", value: reraData.rera_registered || 0 },
        { name: "Not Registered", value: (reraData.total_properties || 0) - (reraData.rera_registered || 0) },
      ]
    : [];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-white">Dashboard</h1>
        <p className="text-slate-400 text-sm mt-1">
          Bangalore real estate market overview
        </p>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="stat-card">
          <span className="stat-label">Total Properties</span>
          <span className="stat-value">
            {formatNumber(summary?.total_properties)}
          </span>
          <span className="text-xs text-slate-500">
            Across {summary?.platforms_active || 0} platforms
          </span>
        </div>
        <div className="stat-card">
          <span className="stat-label">Avg Price / sqft</span>
          <span className="stat-value">
            ₹{formatNumber(summary?.avg_price_per_sqft)}
          </span>
          <span className="text-xs text-slate-500">
            {summary?.total_localities || 0} localities tracked
          </span>
        </div>
        <div className="stat-card">
          <span className="stat-label">Median ₹/sqft</span>
          <span className="stat-value">
            ₹{formatNumber(summary?.median_price_per_sqft)}
          </span>
        </div>
        <div className="stat-card">
          <span className="stat-label">RERA Registered</span>
          <span className="stat-value">
            {reraData?.compliance_pct?.toFixed(1) || "0"}%
          </span>
          <span className="text-xs text-slate-500">
            {reraData?.rera_registered || 0} of {reraData?.total_properties || 0} listings
          </span>
        </div>
      </div>

      {/* Charts Row 1 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Price Distribution */}
        <div className="card">
          <h3 className="text-lg font-semibold mb-4">Price Distribution</h3>
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={priceDistribution}>
              <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
              <XAxis dataKey="range" stroke="#94a3b8" fontSize={11} />
              <YAxis stroke="#94a3b8" fontSize={11} />
              <Tooltip
                contentStyle={{
                  background: "#1e293b",
                  border: "1px solid #334155",
                  borderRadius: "0.5rem",
                }}
              />
              <Bar dataKey="count" fill="#3b82f6" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        {/* Price Trends */}
        <div className="card">
          <h3 className="text-lg font-semibold mb-4">Price Trends (30 days)</h3>
          <ResponsiveContainer width="100%" height={300}>
            <LineChart data={priceTrends}>
              <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
              <XAxis dataKey="date" stroke="#94a3b8" fontSize={11} />
              <YAxis stroke="#94a3b8" fontSize={11} />
              <Tooltip
                contentStyle={{
                  background: "#1e293b",
                  border: "1px solid #334155",
                  borderRadius: "0.5rem",
                }}
              />
              <Line
                type="monotone"
                dataKey="avg_price_per_sqft"
                stroke="#10b981"
                strokeWidth={2}
                dot={false}
              />
              <Line
                type="monotone"
                dataKey="median_price_per_sqft"
                stroke="#3b82f6"
                strokeWidth={2}
                dot={false}
                strokeDasharray="5 5"
              />
              <Legend />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Charts Row 2 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Platform Comparison */}
        <div className="card">
          <h3 className="text-lg font-semibold mb-4">
            Listings by Platform
          </h3>
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={platforms} layout="vertical">
              <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
              <XAxis type="number" stroke="#94a3b8" fontSize={11} />
              <YAxis
                type="category"
                dataKey="platform"
                stroke="#94a3b8"
                fontSize={11}
                width={100}
                tickFormatter={(v: string) => platformName(v)}
              />
              <Tooltip
                contentStyle={{
                  background: "#1e293b",
                  border: "1px solid #334155",
                  borderRadius: "0.5rem",
                }}
              />
              <Bar dataKey="listings" radius={[0, 4, 4, 0]}>
                {platforms.map((_, i) => (
                  <Cell key={i} fill={CHART_COLORS[i % CHART_COLORS.length]} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>

        {/* RERA Compliance */}
        <div className="card">
          <h3 className="text-lg font-semibold mb-4">RERA Compliance</h3>
          <ResponsiveContainer width="100%" height={300}>
            <PieChart>
              <Pie
                data={reraChartData}
                dataKey="value"
                nameKey="name"
                cx="50%"
                cy="50%"
                outerRadius={100}
                label={(entry) => `${entry.name}: ${entry.value}`}
                labelLine={{ stroke: "#64748b" }}
              >
                {reraChartData.map((_, i) => (
                  <Cell key={i} fill={i === 0 ? "#10b981" : "#ef4444"} />
                ))}
              </Pie>
              <Tooltip
                contentStyle={{
                  background: "#1e293b",
                  border: "1px solid #334155",
                  borderRadius: "0.5rem",
                }}
              />
            </PieChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Data Freshness */}
      <div className="card">
        <h3 className="text-lg font-semibold mb-4">Data Freshness</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-slate-400 border-b border-slate-700">
                <th className="text-left py-3 px-4">Platform</th>
                <th className="text-right py-3 px-4">Total Listings</th>
                <th className="text-right py-3 px-4">Last Scraped</th>
                <th className="text-right py-3 px-4">Freshness</th>
              </tr>
            </thead>
            <tbody>
              {freshness.map((item: any, i: number) => (
                <tr
                  key={i}
                  className="border-b border-slate-700/50 hover:bg-slate-700/30"
                >
                  <td className="py-3 px-4 font-medium">
                    {platformName(item.platform)}
                  </td>
                  <td className="py-3 px-4 text-right">
                    {formatNumber(item.total_listings)}
                  </td>
                  <td className="py-3 px-4 text-right text-slate-400">
                    {item.last_scraped
                      ? new Date(item.last_scraped).toLocaleDateString()
                      : "Never"}
                  </td>
                  <td className="py-3 px-4 text-right">
                    <span
                      className={
                        item.hours_ago != null && item.hours_ago < 12
                          ? "text-emerald-400"
                          : item.hours_ago != null && item.hours_ago < 48
                          ? "text-yellow-400"
                          : "text-red-400"
                      }
                    >
                      {item.hours_ago != null
                        ? `${item.hours_ago}h ago`
                        : "N/A"}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Top Localities & Recent Alerts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Top Localities */}
        <div className="card">
          <h3 className="text-lg font-semibold mb-4">Top Localities</h3>
          <div className="space-y-3">
            {(summary?.top_localities || []).map((loc: any, i: number) => (
              <div
                key={i}
                className="flex items-center justify-between py-2 border-b border-slate-700/50 last:border-0"
              >
                <div className="flex items-center gap-3">
                  <span className="text-xs text-slate-500 w-5">#{i + 1}</span>
                  <span className="text-white font-medium">{loc.name}</span>
                </div>
                <div className="flex items-center gap-4 text-sm">
                  <span className="text-slate-400">
                    {loc.listing_count} listings
                  </span>
                  <span className="text-blue-400">
                    ₹{Math.round(loc.avg_price_per_sqft || 0).toLocaleString()}/sqft
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Recent Alerts */}
        <div className="card">
          <h3 className="text-lg font-semibold mb-4">Recent Alerts</h3>
          <div className="space-y-3">
            {(summary?.recent_alerts || []).map((alert: any, i: number) => (
              <div
                key={i}
                className={`p-3 rounded-lg border-l-4 bg-slate-800/50 ${
                  alert.severity === "high"
                    ? "border-l-red-500"
                    : alert.severity === "medium"
                    ? "border-l-yellow-500"
                    : "border-l-blue-500"
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="text-white text-sm font-medium">
                    {alert.title}
                  </span>
                  <span
                    className={`text-xs uppercase ${
                      alert.severity === "high"
                        ? "text-red-400"
                        : alert.severity === "medium"
                        ? "text-yellow-400"
                        : "text-blue-400"
                    }`}
                  >
                    {alert.severity}
                  </span>
                </div>
              </div>
            ))}
            {(summary?.recent_alerts || []).length === 0 && (
              <p className="text-slate-500 text-sm">No recent alerts</p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
