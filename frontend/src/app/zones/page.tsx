"use client";

import { useEffect, useState, useCallback } from "react";
import {
  fetchZones,
  fetchZoneLocalities,
  fetchZoneLocalityProperties,
  fetchZoneLocalityLeaderboard,
} from "@/lib/api";
import { formatPrice, formatPricePerSqft, formatArea } from "@/lib/format";

/* ─── Types ─────────────────────────────────────────────────── */

interface ZoneSummary {
  zone: string;
  zone_label: string;
  corridors: string[];
  total_listings: number;
  avg_price_per_sqft: number;
  min_price_per_sqft: number;
  max_price_per_sqft: number;
  min_price: number;
  max_price: number;
  new_listings_7d: number;
}

interface LocalitySummary {
  locality_id: string;
  locality_name: string;
  total_listings: number;
  avg_price_per_sqft: number;
  min_price_per_sqft: number;
  max_price_per_sqft: number;
  trend: "rising" | "falling" | "stable";
  trend_pct: number;
  infrastructure_score: number | null;
  nearest_metro: string | null;
}

interface PropertyItem {
  id: string;
  price: number;
  price_per_sqft: number;
  listing_type: string;
  plot_size_sqft: number | null;
  carpet_area_sqft: number | null;
  super_buildup_area_sqft: number | null;
  bhk_type: string;
  property_type: string;
  furnishing: string;
  possession_status: string;
  floor_number: number | null;
  total_floors: number | null;
  facing: string | null;
  builder_name: string;
  project_name: string;
  rera_id: string | null;
  rera_registered: boolean;
  amenities: string[];
  description: string;
  address: string;
  listed_by: string;
  broker_name: string | null;
  agency_name: string | null;
  contact_phone: string | null;
  primary_source: string;
  source_url: string;
  listing_date: string;
  last_seen_date: string;
  locality_name: string;
  zone: string;
}

interface BrokerEntry {
  rank: number;
  name: string;
  agency: string | null;
  listing_count: number;
  min_price: number;
  max_price: number;
  avg_price: number;
}

interface OwnerEntry {
  rank: number;
  name: string;
  listing_count: number;
  min_price: number;
  max_price: number;
  avg_price: number;
}

/* ─── Constants ─────────────────────────────────────────────── */

const ZONE_COLORS: Record<string, string> = {
  north: "from-emerald-500/20 to-emerald-600/5 border-emerald-500/30",
  south: "from-blue-500/20 to-blue-600/5 border-blue-500/30",
  east: "from-amber-500/20 to-amber-600/5 border-amber-500/30",
  west: "from-purple-500/20 to-purple-600/5 border-purple-500/30",
};

const ZONE_ACCENT: Record<string, string> = {
  north: "text-emerald-400",
  south: "text-blue-400",
  east: "text-amber-400",
  west: "text-purple-400",
};

const TREND_ICON: Record<string, { symbol: string; color: string }> = {
  rising: { symbol: "↑", color: "text-green-400" },
  falling: { symbol: "↓", color: "text-red-400" },
  stable: { symbol: "→", color: "text-slate-400" },
};

const SORT_OPTIONS = [
  { value: "listing_date|desc", label: "Date Listed (Newest First)" },
  { value: "listing_date|asc", label: "Date Listed (Oldest First)" },
  { value: "price|asc", label: "Price (Low to High)" },
  { value: "price|desc", label: "Price (High to Low)" },
  { value: "price_per_sqft|asc", label: "Price/Sqft (Low to High)" },
  { value: "price_per_sqft|desc", label: "Price/Sqft (High to Low)" },
  { value: "super_buildup_area_sqft|desc", label: "Plot Size (Largest First)" },
  { value: "super_buildup_area_sqft|asc", label: "Plot Size (Smallest First)" },
];

const PRICE_PRESETS = [
  { label: "All", min: undefined, max: undefined },
  { label: "Under 50L", min: undefined, max: 5000000 },
  { label: "50L–1Cr", min: 5000000, max: 10000000 },
  { label: "1–2Cr", min: 10000000, max: 20000000 },
  { label: "2–5Cr", min: 20000000, max: 50000000 },
  { label: "5Cr+", min: 50000000, max: undefined },
];

const BHK_OPTIONS = ["1 BHK", "2 BHK", "3 BHK", "4 BHK", "5 BHK"];
const PROPERTY_TYPES = [
  { value: "apartment", label: "Apartment" },
  { value: "villa", label: "Villa" },
  { value: "independent_house", label: "Independent House" },
  { value: "plot", label: "Plot" },
  { value: "penthouse", label: "Penthouse" },
  { value: "row_house", label: "Row House" },
];
const POSSESSION_OPTIONS = [
  { value: "ready_to_move", label: "Ready to Move" },
  { value: "under_construction", label: "Under Construction" },
  { value: "upcoming", label: "Upcoming" },
];
const FURNISHING_OPTIONS = [
  { value: "unfurnished", label: "Unfurnished" },
  { value: "semi_furnished", label: "Semi-furnished" },
  { value: "fully_furnished", label: "Fully Furnished" },
];
const LISTING_AGE_OPTIONS = [
  { value: 7, label: "Last 7 days" },
  { value: 30, label: "Last 30 days" },
  { value: 90, label: "Last 90 days" },
  { value: 0, label: "All" },
];
const SOURCE_PLATFORMS = [
  "99acres", "housing", "nobroker", "magicbricks", "commonfloor",
  "squareyards", "proptiger", "roofandfloor", "sulekha", "quikr",
  "makaan", "nestaway", "rera_karnataka",
];

/* ─── Helpers ───────────────────────────────────────────────── */
function possessionLabel(v: string | null): string {
  if (!v) return "—";
  return v.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

function furnishingLabel(v: string | null): string {
  if (!v || v === "unknown") return "—";
  return v.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

function daysAgo(dateStr: string | null): string {
  if (!dateStr) return "—";
  const ms = Date.now() - new Date(dateStr).getTime();
  const d = Math.floor(ms / 86400000);
  if (d === 0) return "Today";
  if (d === 1) return "1 day ago";
  return `${d} days ago`;
}

/* ═══ Main Page Component ═══════════════════════════════════ */

export default function ZoneDrillDownPage() {
  /* --- State --- */
  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [loading, setLoading] = useState(false);

  // Step 1
  const [zones, setZones] = useState<ZoneSummary[]>([]);

  // Step 2
  const [selectedZone, setSelectedZone] = useState<string | null>(null);
  const [localities, setLocalities] = useState<LocalitySummary[]>([]);

  // Step 3
  const [selectedLocality, setSelectedLocality] = useState<string | null>(null);
  const [properties, setProperties] = useState<PropertyItem[]>([]);
  const [totalProps, setTotalProps] = useState(0);
  const [page, setPage] = useState(1);
  const [pageSize] = useState(25);
  const [topBrokers, setTopBrokers] = useState<BrokerEntry[]>([]);
  const [topOwners, setTopOwners] = useState<OwnerEntry[]>([]);

  // Filters
  const [sort, setSort] = useState("listing_date|desc");
  const [pricePreset, setPricePreset] = useState(0);
  const [listedByFilter, setListedByFilter] = useState<string>("all");
  const [bhkFilter, setBhkFilter] = useState<string[]>([]);
  const [propTypeFilter, setPropTypeFilter] = useState<string[]>([]);
  const [possessionFilter, setPossessionFilter] = useState<string[]>([]);
  const [furnishingFilter, setFurnishingFilter] = useState<string[]>([]);
  const [listingAgeFilter, setListingAgeFilter] = useState<number>(0);
  const [sourceFilter, setSourceFilter] = useState<string[]>([]);
  const [reraFilter, setReraFilter] = useState<string>("all");
  const [showFilters, setShowFilters] = useState(false);

  /* --- Step 1: Load zones --- */
  useEffect(() => {
    setLoading(true);
    fetchZones()
      .then((r) => setZones(r.data?.zones || []))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  /* --- Step 2: Load localities when zone selected --- */
  const onSelectZone = useCallback((zone: string) => {
    setSelectedZone(zone);
    setSelectedLocality(null);
    setStep(2);
    setLoading(true);
    fetchZoneLocalities(zone)
      .then((r) => setLocalities(r.data?.localities || []))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  /* --- Step 3: Load properties + leaderboard --- */
  const loadProperties = useCallback(
    async (pg: number) => {
      if (!selectedZone || !selectedLocality) return;
      setLoading(true);
      const [sortBy, sortOrder] = sort.split("|");
      const preset = PRICE_PRESETS[pricePreset];
      const params: Record<string, any> = {
        page: pg,
        page_size: pageSize,
        sort_by: sortBy,
        sort_order: sortOrder,
      };
      if (preset.min !== undefined) params.min_price = preset.min;
      if (preset.max !== undefined) params.max_price = preset.max;
      if (listedByFilter !== "all") params.listed_by = listedByFilter;
      if (bhkFilter.length) params.bhk_type = bhkFilter.join(",");
      if (propTypeFilter.length) params.property_type = propTypeFilter.join(",");
      if (possessionFilter.length) params.possession_status = possessionFilter.join(",");
      if (furnishingFilter.length) params.furnishing = furnishingFilter.join(",");
      if (listingAgeFilter) params.listing_age = listingAgeFilter;
      if (sourceFilter.length) params.source = sourceFilter.join(",");
      if (reraFilter === "yes") params.rera_registered = true;
      else if (reraFilter === "no") params.rera_registered = false;

      try {
        const res = await fetchZoneLocalityProperties(selectedZone, selectedLocality, params);
        setProperties(res.data?.properties || []);
        setTotalProps(res.data?.total || 0);
      } catch {
        setProperties([]);
        setTotalProps(0);
      }
      setLoading(false);
    },
    [selectedZone, selectedLocality, sort, pricePreset, listedByFilter, bhkFilter, propTypeFilter, possessionFilter, furnishingFilter, listingAgeFilter, sourceFilter, reraFilter, pageSize],
  );

  const onSelectLocality = useCallback(
    (name: string) => {
      setSelectedLocality(name);
      setStep(3);
      setPage(1);
      // Reset filters
      setSort("listing_date|desc");
      setPricePreset(0);
      setListedByFilter("all");
      setBhkFilter([]);
      setPropTypeFilter([]);
      setPossessionFilter([]);
      setFurnishingFilter([]);
      setListingAgeFilter(0);
      setSourceFilter([]);
      setReraFilter("all");
      // Load leaderboard
      if (selectedZone) {
        fetchZoneLocalityLeaderboard(selectedZone, name)
          .then((r) => {
            setTopBrokers(r.data?.top_brokers || []);
            setTopOwners(r.data?.top_owners || []);
          })
          .catch(() => {
            setTopBrokers([]);
            setTopOwners([]);
          });
      }
    },
    [selectedZone],
  );

  // Load properties when filters / page / locality change
  useEffect(() => {
    if (step === 3 && selectedLocality) {
      loadProperties(page);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [step, selectedLocality, page, sort, pricePreset, listedByFilter, bhkFilter, propTypeFilter, possessionFilter, furnishingFilter, listingAgeFilter, sourceFilter, reraFilter]);

  const totalPages = Math.ceil(totalProps / pageSize);

  /* --- Toggle helpers for multi-select filters --- */
  const toggle = (arr: string[], val: string, setter: (v: string[]) => void) => {
    setter(arr.includes(val) ? arr.filter((x) => x !== val) : [...arr, val]);
  };

  /* ═══ RENDER ═══════════════════════════════════════════════ */

  return (
    <div className="space-y-6">
      {/* ── Breadcrumb ──────────────────────────────────────── */}
      <nav className="flex items-center gap-2 text-sm text-slate-400">
        <button
          onClick={() => { setStep(1); setSelectedZone(null); setSelectedLocality(null); }}
          className={step >= 1 ? "text-blue-400 hover:underline" : ""}
        >
          All Zones
        </button>
        {selectedZone && (
          <>
            <span>/</span>
            <button
              onClick={() => { setStep(2); setSelectedLocality(null); }}
              className={step >= 2 ? "text-blue-400 hover:underline" : ""}
            >
              {selectedZone.charAt(0).toUpperCase() + selectedZone.slice(1)} Bangalore
            </button>
          </>
        )}
        {selectedLocality && (
          <>
            <span>/</span>
            <span className="text-white font-medium">{selectedLocality}</span>
          </>
        )}
      </nav>

      <h1 className="text-2xl font-bold text-white">
        {step === 1 && "Bangalore Zone Explorer"}
        {step === 2 && `${selectedZone?.charAt(0).toUpperCase()}${selectedZone?.slice(1)} Bangalore — Localities`}
        {step === 3 && `Properties in ${selectedLocality}`}
      </h1>

      {loading && (
        <div className="flex justify-center py-12">
          <div className="w-8 h-8 border-2 border-blue-400 border-t-transparent rounded-full animate-spin" />
        </div>
      )}

      {/* ═══ STEP 1 — Zone Selection ═══════════════════════════ */}
      {step === 1 && !loading && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {zones.map((z) => (
            <button
              key={z.zone}
              onClick={() => onSelectZone(z.zone)}
              className={`text-left rounded-xl border bg-gradient-to-br p-6 transition-all hover:scale-[1.02] hover:shadow-lg ${ZONE_COLORS[z.zone] || "border-slate-700"}`}
            >
              <div className="flex items-center justify-between mb-4">
                <h2 className={`text-xl font-bold ${ZONE_ACCENT[z.zone] || "text-white"}`}>
                  {z.zone_label}
                </h2>
                <span className="text-xs bg-white/10 px-2.5 py-1 rounded-full text-white">
                  {z.total_listings} listings
                </span>
              </div>

              <div className="grid grid-cols-2 gap-4 mb-4">
                <div>
                  <p className="text-xs text-slate-400 mb-1">Avg Price/sqft</p>
                  <p className="text-lg font-semibold text-white">
                    {formatPricePerSqft(z.avg_price_per_sqft)}
                  </p>
                </div>
                <div>
                  <p className="text-xs text-slate-400 mb-1">Price Range</p>
                  <p className="text-sm text-slate-200">
                    {formatPricePerSqft(z.min_price_per_sqft)} — {formatPricePerSqft(z.max_price_per_sqft)}
                  </p>
                </div>
                <div>
                  <p className="text-xs text-slate-400 mb-1">Listing Range</p>
                  <p className="text-sm text-slate-200">
                    {formatPrice(z.min_price)} — {formatPrice(z.max_price)}
                  </p>
                </div>
                <div>
                  <p className="text-xs text-slate-400 mb-1">New (7d)</p>
                  <p className="text-lg font-semibold text-green-400">+{z.new_listings_7d}</p>
                </div>
              </div>

              <div className="flex flex-wrap gap-1.5">
                {z.corridors.map((c) => (
                  <span key={c} className="text-xs bg-white/10 rounded-md px-2 py-0.5 text-slate-300">
                    {c}
                  </span>
                ))}
              </div>
            </button>
          ))}
        </div>
      )}

      {/* ═══ STEP 2 — Locality Selection ═══════════════════════ */}
      {step === 2 && !loading && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {localities.map((loc) => {
            const ti = TREND_ICON[loc.trend] || TREND_ICON.stable;
            return (
              <button
                key={loc.locality_id}
                onClick={() => onSelectLocality(loc.locality_name)}
                className="text-left rounded-xl border border-slate-700 bg-slate-800/60 p-5 transition-all hover:border-blue-500/50 hover:bg-slate-800"
              >
                <div className="flex items-center justify-between mb-3">
                  <h3 className="text-base font-semibold text-white">{loc.locality_name}</h3>
                  <span className={`text-lg font-bold ${ti.color}`} title={`${loc.trend_pct > 0 ? "+" : ""}${loc.trend_pct}% (30d)`}>
                    {ti.symbol}
                  </span>
                </div>
                <div className="grid grid-cols-2 gap-3 text-sm">
                  <div>
                    <p className="text-xs text-slate-400">Listings</p>
                    <p className="text-white font-medium">{loc.total_listings}</p>
                  </div>
                  <div>
                    <p className="text-xs text-slate-400">Avg Price/sqft</p>
                    <p className="text-white font-medium">{formatPricePerSqft(loc.avg_price_per_sqft)}</p>
                  </div>
                  <div>
                    <p className="text-xs text-slate-400">30d Trend</p>
                    <p className={`font-medium ${ti.color}`}>
                      {loc.trend_pct > 0 ? "+" : ""}{loc.trend_pct}%
                    </p>
                  </div>
                  <div>
                    <p className="text-xs text-slate-400">Infra Score</p>
                    <p className="text-white font-medium">{loc.infrastructure_score ?? "—"}/100</p>
                  </div>
                </div>
                {loc.nearest_metro && (
                  <p className="mt-3 text-xs text-slate-400 truncate">
                    🚇 {loc.nearest_metro}
                  </p>
                )}
              </button>
            );
          })}
          {localities.length === 0 && (
            <p className="text-slate-400 col-span-full text-center py-8">No localities found in this zone.</p>
          )}
        </div>
      )}

      {/* ═══ STEP 3 — Property Listings ═══════════════════════ */}
      {step === 3 && !loading && (
        <div className="flex flex-col xl:flex-row gap-6">
          {/* ── Main listing area ── */}
          <div className="flex-1 min-w-0 space-y-4">

            {/* ─ Sort bar + filter toggle ─ */}
            <div className="flex flex-wrap items-center gap-3">
              <select
                value={sort}
                onChange={(e) => { setSort(e.target.value); setPage(1); }}
                className="bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white focus:border-blue-500 outline-none"
              >
                {SORT_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>{o.label}</option>
                ))}
              </select>

              <button
                onClick={() => setShowFilters((p) => !p)}
                className={`px-3 py-2 rounded-lg text-sm font-medium transition ${
                  showFilters ? "bg-blue-600 text-white" : "bg-slate-800 text-slate-300 border border-slate-700 hover:bg-slate-700"
                }`}
              >
                {showFilters ? "Hide Filters" : "Show Filters"}
              </button>

              <span className="ml-auto text-sm text-slate-400">{totalProps} properties found</span>
            </div>

            {/* ─ Filter panel ─ */}
            {showFilters && (
              <div className="rounded-xl border border-slate-700 bg-slate-800/60 p-5 space-y-5">

                {/* Price Presets */}
                <div>
                  <p className="text-xs font-medium text-slate-400 mb-2">Price Range</p>
                  <div className="flex flex-wrap gap-2">
                    {PRICE_PRESETS.map((pp, i) => (
                      <button
                        key={i}
                        onClick={() => { setPricePreset(i); setPage(1); }}
                        className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                          pricePreset === i ? "bg-blue-600 text-white" : "bg-slate-700 text-slate-300 hover:bg-slate-600"
                        }`}
                      >
                        {pp.label}
                      </button>
                    ))}
                  </div>
                </div>

                {/* Listed By */}
                <div>
                  <p className="text-xs font-medium text-slate-400 mb-2">Listed By</p>
                  <div className="flex gap-2">
                    {["all", "owner", "broker", "builder"].map((v) => (
                      <button
                        key={v}
                        onClick={() => { setListedByFilter(v); setPage(1); }}
                        className={`px-3 py-1.5 rounded-lg text-xs font-medium transition capitalize ${
                          listedByFilter === v ? "bg-blue-600 text-white" : "bg-slate-700 text-slate-300 hover:bg-slate-600"
                        }`}
                      >
                        {v === "all" ? "Both" : v}
                      </button>
                    ))}
                  </div>
                </div>

                {/* BHK Type */}
                <div>
                  <p className="text-xs font-medium text-slate-400 mb-2">BHK Type</p>
                  <div className="flex flex-wrap gap-2">
                    {BHK_OPTIONS.map((b) => (
                      <button
                        key={b}
                        onClick={() => { toggle(bhkFilter, b, setBhkFilter); setPage(1); }}
                        className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                          bhkFilter.includes(b) ? "bg-blue-600 text-white" : "bg-slate-700 text-slate-300 hover:bg-slate-600"
                        }`}
                      >
                        {b}
                      </button>
                    ))}
                  </div>
                </div>

                {/* Property Type */}
                <div>
                  <p className="text-xs font-medium text-slate-400 mb-2">Property Type</p>
                  <div className="flex flex-wrap gap-2">
                    {PROPERTY_TYPES.map((pt) => (
                      <button
                        key={pt.value}
                        onClick={() => { toggle(propTypeFilter, pt.value, setPropTypeFilter); setPage(1); }}
                        className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                          propTypeFilter.includes(pt.value) ? "bg-blue-600 text-white" : "bg-slate-700 text-slate-300 hover:bg-slate-600"
                        }`}
                      >
                        {pt.label}
                      </button>
                    ))}
                  </div>
                </div>

                {/* Possession */}
                <div>
                  <p className="text-xs font-medium text-slate-400 mb-2">Possession Status</p>
                  <div className="flex flex-wrap gap-2">
                    {POSSESSION_OPTIONS.map((ps) => (
                      <button
                        key={ps.value}
                        onClick={() => { toggle(possessionFilter, ps.value, setPossessionFilter); setPage(1); }}
                        className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                          possessionFilter.includes(ps.value) ? "bg-blue-600 text-white" : "bg-slate-700 text-slate-300 hover:bg-slate-600"
                        }`}
                      >
                        {ps.label}
                      </button>
                    ))}
                  </div>
                </div>

                {/* Furnishing */}
                <div>
                  <p className="text-xs font-medium text-slate-400 mb-2">Furnishing</p>
                  <div className="flex flex-wrap gap-2">
                    {FURNISHING_OPTIONS.map((f) => (
                      <button
                        key={f.value}
                        onClick={() => { toggle(furnishingFilter, f.value, setFurnishingFilter); setPage(1); }}
                        className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                          furnishingFilter.includes(f.value) ? "bg-blue-600 text-white" : "bg-slate-700 text-slate-300 hover:bg-slate-600"
                        }`}
                      >
                        {f.label}
                      </button>
                    ))}
                  </div>
                </div>

                {/* Listing Age */}
                <div>
                  <p className="text-xs font-medium text-slate-400 mb-2">Listing Age</p>
                  <div className="flex flex-wrap gap-2">
                    {LISTING_AGE_OPTIONS.map((la) => (
                      <button
                        key={la.value}
                        onClick={() => { setListingAgeFilter(la.value); setPage(1); }}
                        className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                          listingAgeFilter === la.value ? "bg-blue-600 text-white" : "bg-slate-700 text-slate-300 hover:bg-slate-600"
                        }`}
                      >
                        {la.label}
                      </button>
                    ))}
                  </div>
                </div>

                {/* Source Platform */}
                <div>
                  <p className="text-xs font-medium text-slate-400 mb-2">Source Platform</p>
                  <div className="flex flex-wrap gap-2">
                    {SOURCE_PLATFORMS.map((s) => (
                      <button
                        key={s}
                        onClick={() => { toggle(sourceFilter, s, setSourceFilter); setPage(1); }}
                        className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                          sourceFilter.includes(s) ? "bg-blue-600 text-white" : "bg-slate-700 text-slate-300 hover:bg-slate-600"
                        }`}
                      >
                        {s}
                      </button>
                    ))}
                  </div>
                </div>

                {/* RERA */}
                <div>
                  <p className="text-xs font-medium text-slate-400 mb-2">RERA Registered</p>
                  <div className="flex gap-2">
                    {[
                      { v: "all", l: "All" },
                      { v: "yes", l: "Yes" },
                      { v: "no", l: "No" },
                    ].map((o) => (
                      <button
                        key={o.v}
                        onClick={() => { setReraFilter(o.v); setPage(1); }}
                        className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                          reraFilter === o.v ? "bg-blue-600 text-white" : "bg-slate-700 text-slate-300 hover:bg-slate-600"
                        }`}
                      >
                        {o.l}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            )}

            {/* ─ Property cards ─ */}
            <div className="space-y-4">
              {properties.map((p) => (
                <div
                  key={p.id}
                  className="rounded-xl border border-slate-700 bg-slate-800/60 p-5 hover:border-slate-600 transition"
                >
                  {/* Top Row */}
                  <div className="flex flex-wrap items-start justify-between gap-3 mb-3">
                    <div className="min-w-0 flex-1">
                      <h3 className="text-base font-semibold text-white truncate">
                        {p.bhk_type} {possessionLabel(p.property_type)} in {p.project_name || p.locality_name}
                      </h3>
                      <p className="text-xs text-slate-400 mt-0.5 truncate">{p.address}</p>
                    </div>
                    <div className="text-right shrink-0">
                      <p className="text-xl font-bold text-white">{formatPrice(p.price)}</p>
                      <p className="text-xs text-slate-400">{formatPricePerSqft(p.price_per_sqft)}</p>
                    </div>
                  </div>

                  {/* Detail Grid */}
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm mb-3">
                    <div>
                      <span className="text-xs text-slate-400 block">Area</span>
                      <span className="text-white">
                        {formatArea(p.super_buildup_area_sqft || p.carpet_area_sqft || p.plot_size_sqft)}
                        {p.carpet_area_sqft && p.super_buildup_area_sqft ? (
                          <span className="text-xs text-slate-400 ml-1">(carpet: {formatArea(p.carpet_area_sqft)})</span>
                        ) : null}
                      </span>
                    </div>
                    <div>
                      <span className="text-xs text-slate-400 block">Type</span>
                      <span className="text-white">{p.bhk_type} · {possessionLabel(p.property_type)}</span>
                    </div>
                    <div>
                      <span className="text-xs text-slate-400 block">Possession</span>
                      <span className="text-white">{possessionLabel(p.possession_status)}</span>
                    </div>
                    <div>
                      <span className="text-xs text-slate-400 block">Furnishing</span>
                      <span className="text-white">{furnishingLabel(p.furnishing)}</span>
                    </div>
                  </div>

                  {/* Amenity tags */}
                  {p.amenities && p.amenities.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 mb-3">
                      {p.amenities.slice(0, 8).map((a) => (
                        <span key={a} className="text-[10px] bg-slate-700/80 rounded-md px-2 py-0.5 text-slate-300">
                          {a}
                        </span>
                      ))}
                      {p.amenities.length > 8 && (
                        <span className="text-[10px] text-slate-400">+{p.amenities.length - 8} more</span>
                      )}
                    </div>
                  )}

                  {/* Footer */}
                  <div className="flex flex-wrap items-center gap-4 text-xs text-slate-400 pt-3 border-t border-slate-700/50">
                    <span className="flex items-center gap-1">
                      <span className={p.listed_by === "owner" ? "text-green-400" : p.listed_by === "builder" ? "text-purple-400" : "text-amber-400"}>●</span>
                      {p.listed_by === "owner" ? "Owner" : p.listed_by === "builder" ? "Builder" : "Agent"}
                      {p.broker_name && `: ${p.broker_name}`}
                      {p.agency_name && p.listed_by === "broker" && <span className="text-slate-500"> ({p.agency_name})</span>}
                    </span>
                    <span>📅 {daysAgo(p.listing_date)}</span>
                    <span className="uppercase tracking-wide">{p.primary_source}</span>
                    {p.rera_registered && (
                      <span className="text-green-400 font-medium">✓ RERA</span>
                    )}
                    {p.source_url && (
                      <a
                        href={p.source_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-blue-400 hover:underline ml-auto"
                      >
                        View on {p.primary_source} →
                      </a>
                    )}
                  </div>
                </div>
              ))}

              {properties.length === 0 && (
                <p className="text-center text-slate-400 py-12">No properties match your filters.</p>
              )}
            </div>

            {/* ─ Pagination ─ */}
            {totalPages > 1 && (
              <div className="flex items-center justify-center gap-2 pt-4">
                <button
                  disabled={page <= 1}
                  onClick={() => setPage((p) => p - 1)}
                  className="px-3 py-1.5 rounded-lg text-sm bg-slate-800 border border-slate-700 text-slate-300 disabled:opacity-40"
                >
                  ← Prev
                </button>
                <span className="text-sm text-slate-400">
                  Page {page} of {totalPages}
                </span>
                <button
                  disabled={page >= totalPages}
                  onClick={() => setPage((p) => p + 1)}
                  className="px-3 py-1.5 rounded-lg text-sm bg-slate-800 border border-slate-700 text-slate-300 disabled:opacity-40"
                >
                  Next →
                </button>
              </div>
            )}
          </div>

          {/* ── Sidebar: Leaderboard ── */}
          <aside className="w-full xl:w-80 shrink-0 space-y-6">
            {/* Top Brokers */}
            <div className="rounded-xl border border-slate-700 bg-slate-800/60 p-5">
              <h3 className="text-sm font-semibold text-white mb-4">
                🏆 Top Broker Agents in {selectedLocality}
              </h3>
              {topBrokers.length === 0 ? (
                <p className="text-xs text-slate-400">No broker data available.</p>
              ) : (
                <div className="space-y-3">
                  {topBrokers.map((b) => (
                    <div key={b.rank} className="flex items-start gap-3">
                      <span className={`flex-shrink-0 w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold ${
                        b.rank === 1 ? "bg-amber-500/20 text-amber-400" :
                        b.rank === 2 ? "bg-slate-400/20 text-slate-300" :
                        b.rank === 3 ? "bg-orange-500/20 text-orange-400" :
                        "bg-slate-700 text-slate-400"
                      }`}>
                        {b.rank}
                      </span>
                      <div className="min-w-0 flex-1">
                        <p className="text-sm font-medium text-white truncate">{b.name}</p>
                        {b.agency && <p className="text-xs text-slate-400 truncate">{b.agency}</p>}
                        <div className="flex items-center gap-3 mt-1 text-xs text-slate-400">
                          <span>{b.listing_count} listings</span>
                          <span>{formatPrice(b.min_price)} – {formatPrice(b.max_price)}</span>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Top Owners */}
            <div className="rounded-xl border border-slate-700 bg-slate-800/60 p-5">
              <h3 className="text-sm font-semibold text-white mb-4">
                🏠 Top Direct Owners in {selectedLocality}
              </h3>
              {topOwners.length === 0 ? (
                <p className="text-xs text-slate-400">No direct owner data available.</p>
              ) : (
                <div className="space-y-3">
                  {topOwners.map((o) => (
                    <div key={o.rank} className="flex items-start gap-3">
                      <span className={`flex-shrink-0 w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold ${
                        o.rank === 1 ? "bg-emerald-500/20 text-emerald-400" :
                        "bg-slate-700 text-slate-400"
                      }`}>
                        {o.rank}
                      </span>
                      <div className="min-w-0 flex-1">
                        <p className="text-sm font-medium text-white truncate">{o.name}</p>
                        <div className="flex items-center gap-3 mt-1 text-xs text-slate-400">
                          <span>{o.listing_count} listings</span>
                          <span>{formatPrice(o.min_price)} – {formatPrice(o.max_price)}</span>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </aside>
        </div>
      )}
    </div>
  );
}
