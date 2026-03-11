"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  fetchTopDeals,
  fetchUndervalued,
  fetchEmergingLocalities,
  fetchAlerts,
} from "@/lib/api";
import {
  formatPrice,
  formatPricePerSqft,
  formatArea,
  scoreColor,
  scoreBgColor,
  platformName,
} from "@/lib/format";

export default function RecommendationsPage() {
  const [topDeals, setTopDeals] = useState<any[]>([]);
  const [undervalued, setUndervalued] = useState<any[]>([]);
  const [emerging, setEmerging] = useState<any[]>([]);
  const [alerts, setAlerts] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState("deals");

  useEffect(() => {
    async function load() {
      try {
        const [dealsRes, underRes, emergRes, alertRes] = await Promise.all([
          fetchTopDeals({ limit: 10 }),
          fetchUndervalued({ limit: 10 }),
          fetchEmergingLocalities(),
          fetchAlerts(),
        ]);
        setTopDeals(dealsRes.data?.recommendations || []);
        setUndervalued(underRes.data?.properties || []);
        setEmerging(emergRes.data?.emerging_localities || []);
        setAlerts(alertRes.data?.alerts || []);
      } catch (err) {
        console.error(err);
      } finally {
        setLoading(false);
      }
    }
    load();
  }, []);

  const tabs = [
    { key: "deals", label: "Top Deals", count: topDeals.length },
    { key: "undervalued", label: "Undervalued", count: undervalued.length },
    { key: "emerging", label: "Emerging Areas", count: emerging.length },
    { key: "alerts", label: "Alerts", count: alerts.length },
  ];

  if (loading)
    return (
      <div className="flex justify-center py-20">
        <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-blue-500" />
      </div>
    );

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Recommendations</h1>
        <p className="text-slate-400 text-sm mt-1">
          AI-powered buy recommendations and market alerts
        </p>
      </div>

      {/* Tabs */}
      <div className="flex gap-2 border-b border-slate-700 pb-1">
        {tabs.map((tab) => (
          <button
            key={tab.key}
            onClick={() => setActiveTab(tab.key)}
            className={`px-4 py-2 text-sm font-medium rounded-t-lg transition-colors ${
              activeTab === tab.key
                ? "bg-slate-800 text-blue-400 border-b-2 border-blue-400"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            {tab.label}
            {tab.count > 0 && (
              <span className="ml-2 bg-slate-600 text-xs rounded-full px-2 py-0.5">
                {tab.count}
              </span>
            )}
          </button>
        ))}
      </div>

      {/* Top Deals */}
      {activeTab === "deals" && (
        <div className="space-y-4">
          {topDeals.map((deal: any) => (
            <PropertyScoreCard key={deal.property_id || deal.id} item={deal} />
          ))}
          {topDeals.length === 0 && (
            <EmptyState message="No top deals found yet. Check back after more data is collected." />
          )}
        </div>
      )}

      {/* Undervalued */}
      {activeTab === "undervalued" && (
        <div className="space-y-4">
          {undervalued.map((item: any) => (
            <PropertyScoreCard key={item.property_id || item.id} item={item} />
          ))}
          {undervalued.length === 0 && (
            <EmptyState message="No undervalued properties detected yet." />
          )}
        </div>
      )}

      {/* Emerging Localities */}
      {activeTab === "emerging" && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {emerging.map((loc: any, i: number) => (
            <div key={i} className="card">
              <div className="flex items-center justify-between mb-3">
                <h4 className="text-lg font-semibold text-white">
                  {loc.locality || loc.locality_name}
                </h4>
                <span className="badge-green">Emerging</span>
              </div>
              <div className="space-y-2 text-sm">
                {loc.growth_6m_pct && (
                  <div className="flex justify-between">
                    <span className="text-slate-400">6M Growth</span>
                    <span className="text-emerald-400">
                      +{loc.growth_6m_pct.toFixed(1)}%
                    </span>
                  </div>
                )}
                {(loc.current_infrastructure_score || loc.infrastructure_score) && (
                  <div className="flex justify-between">
                    <span className="text-slate-400">Infra Score</span>
                    <span className="text-white">
                      {loc.current_infrastructure_score || loc.infrastructure_score}/100
                    </span>
                  </div>
                )}
                {(loc.upcoming_infrastructure || loc.upcoming_infra) && (
                  <div className="mt-3 pt-3 border-t border-slate-700">
                    <span className="text-xs text-slate-400 uppercase tracking-wide">
                      Upcoming Infrastructure
                    </span>
                    <div className="flex flex-wrap gap-2 mt-2">
                      {Object.entries(loc.upcoming_infrastructure || loc.upcoming_infra || {}).map(
                        ([key, val]: [string, any]) =>
                          val && (
                            <span key={key} className="badge-blue">
                              {key.replace(/_/g, " ")}
                            </span>
                          )
                      )}
                    </div>
                  </div>
                )}
                {loc.reason && (
                  <p className="text-slate-400 mt-2 text-xs">{loc.reason}</p>
                )}
              </div>
            </div>
          ))}
          {emerging.length === 0 && (
            <EmptyState message="No emerging localities identified yet." />
          )}
        </div>
      )}

      {/* Alerts */}
      {activeTab === "alerts" && (
        <div className="space-y-3">
          {alerts.map((alert: any, i: number) => (
            <div
              key={i}
              className={`card border-l-4 ${
                alert.severity === "high"
                  ? "border-l-red-500"
                  : alert.severity === "medium"
                  ? "border-l-yellow-500"
                  : "border-l-blue-500"
              }`}
            >
              <div className="flex items-start justify-between">
                <div>
                  <h4 className="font-semibold text-white">{alert.title}</h4>
                  <p className="text-sm text-slate-400 mt-1">
                    {alert.description}
                  </p>
                </div>
                <span
                  className={`text-xs font-medium uppercase ${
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
          {alerts.length === 0 && (
            <EmptyState message="No market alerts at this time." />
          )}
        </div>
      )}
    </div>
  );
}

function PropertyScoreCard({ item }: { item: any }) {
  const score = item.total_score || item.buy_score || 0;
  return (
    <Link href={`/properties/${item.property_id || item.id}`}>
      <div className="card hover:border-blue-500/50 transition-colors cursor-pointer">
        <div className="flex items-center gap-6">
          {/* Score circle */}
          <div
            className={`flex-shrink-0 w-16 h-16 rounded-full bg-gradient-to-br ${scoreBgColor(score)} flex items-center justify-center`}
          >
            <span className={`text-xl font-bold ${scoreColor(score)}`}>
              {Math.round(score)}
            </span>
          </div>

          {/* Details */}
          <div className="flex-1 min-w-0">
            <h4 className="text-white font-semibold truncate">
              {item.title ||
                `${item.bhk || "?"} BHK in ${item.locality_name || "Bangalore"}`}
            </h4>
            <div className="flex flex-wrap items-center gap-3 text-sm text-slate-400 mt-1">
              {item.locality_name && <span>{item.locality_name}</span>}
              {item.platform && (
                <>
                  <span>•</span>
                  <span className="badge-blue">
                    {platformName(item.platform)}
                  </span>
                </>
              )}
              {item.timing_recommendation && (
                <span className="text-xs text-slate-500">
                  {item.timing_recommendation}
                </span>
              )}
            </div>
          </div>

          {/* Price */}
          <div className="text-right flex-shrink-0">
            <div className="text-lg font-bold text-white">
              {formatPrice(item.price)}
            </div>
            {item.price_per_sqft && (
              <div className="text-sm text-slate-400">
                {formatPricePerSqft(item.price_per_sqft)}
              </div>
            )}
          </div>
        </div>
      </div>
    </Link>
  );
}

function EmptyState({ message }: { message: string }) {
  return (
    <div className="text-center py-12 text-slate-400">
      <svg
        className="w-12 h-12 mx-auto mb-4 text-slate-600"
        fill="none"
        viewBox="0 0 24 24"
        stroke="currentColor"
      >
        <path
          strokeLinecap="round"
          strokeLinejoin="round"
          strokeWidth={1.5}
          d="M20 13V6a2 2 0 00-2-2H6a2 2 0 00-2 2v7m16 0v5a2 2 0 01-2 2H6a2 2 0 01-2-2v-5m16 0h-2.586a1 1 0 00-.707.293l-2.414 2.414a1 1 0 01-.707.293h-3.172a1 1 0 01-.707-.293l-2.414-2.414A1 1 0 006.586 13H4"
        />
      </svg>
      <p>{message}</p>
    </div>
  );
}
