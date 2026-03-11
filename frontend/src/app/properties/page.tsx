"use client";

import { useEffect, useState, useCallback } from "react";
import Link from "next/link";
import { fetchProperties } from "@/lib/api";
import {
  formatPrice,
  formatArea,
  formatPricePerSqft,
  platformName,
  zoneColor,
} from "@/lib/format";

interface PropertyItem {
  id: string;
  price: number;
  price_per_sqft: number;
  super_buildup_area_sqft: number;
  carpet_area_sqft: number;
  bhk_type: string;
  locality_name: string;
  zone: string;
  primary_source: string;
  property_type: string;
  furnishing: string;
  rera_registered: boolean;
  source_url: string;
  listing_date: string;
}

const ZONES = ["all", "north", "south", "east", "west", "central"];
const BHK_OPTIONS = [1, 2, 3, 4, 5];
const SORT_OPTIONS = [
  { value: "price_asc", label: "Price: Low → High" },
  { value: "price_desc", label: "Price: High → Low" },
  { value: "price_per_sqft_asc", label: "₹/sqft: Low → High" },
  { value: "recent", label: "Newest First" },
  { value: "area_desc", label: "Largest First" },
];

export default function PropertiesPage() {
  const [properties, setProperties] = useState<PropertyItem[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [page, setPage] = useState(1);
  const pageSize = 20;

  // Filters
  const [zone, setZone] = useState("all");
  const [minPrice, setMinPrice] = useState("");
  const [maxPrice, setMaxPrice] = useState("");
  const [bhk, setBhk] = useState<number | null>(null);
  const [sortBy, setSortBy] = useState("recent");
  const [searchLocality, setSearchLocality] = useState("");

  const loadProperties = useCallback(async () => {
    setLoading(true);
    try {
      const params: Record<string, any> = {
        page,
        page_size: pageSize,
        sort_by: sortBy,
      };
      if (zone !== "all") params.zone = zone;
      if (minPrice) params.min_price = parseFloat(minPrice);
      if (maxPrice) params.max_price = parseFloat(maxPrice);
      if (bhk) params.bhk = bhk;
      if (searchLocality) params.locality = searchLocality;

      const res = await fetchProperties(params);
      setProperties(res.data?.properties || []);
      setTotal(res.data?.total || 0);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  }, [page, zone, minPrice, maxPrice, bhk, sortBy, searchLocality]);

  useEffect(() => {
    loadProperties();
  }, [loadProperties]);

  const totalPages = Math.ceil(total / pageSize);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Properties</h1>
        <p className="text-slate-400 text-sm mt-1">
          {total.toLocaleString()} listings across 13 platforms
        </p>
      </div>

      {/* Filters */}
      <div className="card">
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">
          {/* Zone */}
          <div>
            <label className="block text-xs text-slate-400 mb-1">Zone</label>
            <select
              value={zone}
              onChange={(e) => { setZone(e.target.value); setPage(1); }}
              className="w-full bg-slate-700 border border-slate-600 rounded-lg px-3 py-2 text-sm text-white"
            >
              {ZONES.map((z) => (
                <option key={z} value={z}>
                  {z === "all" ? "All Zones" : z.charAt(0).toUpperCase() + z.slice(1)}
                </option>
              ))}
            </select>
          </div>
          {/* BHK */}
          <div>
            <label className="block text-xs text-slate-400 mb-1">BHK</label>
            <select
              value={bhk || ""}
              onChange={(e) => {
                setBhk(e.target.value ? parseInt(e.target.value) : null);
                setPage(1);
              }}
              className="w-full bg-slate-700 border border-slate-600 rounded-lg px-3 py-2 text-sm text-white"
            >
              <option value="">Any</option>
              {BHK_OPTIONS.map((b) => (
                <option key={b} value={b}>{b} BHK</option>
              ))}
            </select>
          </div>
          {/* Min Price */}
          <div>
            <label className="block text-xs text-slate-400 mb-1">Min Price</label>
            <input
              type="number"
              placeholder="e.g. 5000000"
              value={minPrice}
              onChange={(e) => { setMinPrice(e.target.value); setPage(1); }}
              className="w-full bg-slate-700 border border-slate-600 rounded-lg px-3 py-2 text-sm text-white"
            />
          </div>
          {/* Max Price */}
          <div>
            <label className="block text-xs text-slate-400 mb-1">Max Price</label>
            <input
              type="number"
              placeholder="e.g. 20000000"
              value={maxPrice}
              onChange={(e) => { setMaxPrice(e.target.value); setPage(1); }}
              className="w-full bg-slate-700 border border-slate-600 rounded-lg px-3 py-2 text-sm text-white"
            />
          </div>
          {/* Locality */}
          <div>
            <label className="block text-xs text-slate-400 mb-1">Locality</label>
            <input
              type="text"
              placeholder="Search locality..."
              value={searchLocality}
              onChange={(e) => { setSearchLocality(e.target.value); setPage(1); }}
              className="w-full bg-slate-700 border border-slate-600 rounded-lg px-3 py-2 text-sm text-white"
            />
          </div>
          {/* Sort */}
          <div>
            <label className="block text-xs text-slate-400 mb-1">Sort By</label>
            <select
              value={sortBy}
              onChange={(e) => { setSortBy(e.target.value); setPage(1); }}
              className="w-full bg-slate-700 border border-slate-600 rounded-lg px-3 py-2 text-sm text-white"
            >
              {SORT_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>{opt.label}</option>
              ))}
            </select>
          </div>
        </div>
      </div>

      {/* Property List */}
      {loading ? (
        <div className="flex justify-center py-12">
          <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-500" />
        </div>
      ) : (
        <div className="space-y-4">
          {properties.map((p) => (
            <Link key={p.id} href={`/properties/${p.id}`}>
              <div className="card hover:border-blue-500/50 transition-colors cursor-pointer">
                <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-1">
                      <h3 className="text-white font-semibold truncate">
                        {p.bhk_type || "Property"} in {p.locality_name || "Bangalore"}
                      </h3>
                      {p.rera_registered && (
                        <span className="badge-green">RERA</span>
                      )}
                    </div>
                    <div className="flex flex-wrap items-center gap-3 text-sm text-slate-400">
                      <span>{p.bhk_type}</span>
                      <span>•</span>
                      <span>{formatArea(p.super_buildup_area_sqft)}</span>
                      <span>•</span>
                      <span>{p.locality_name}</span>
                      <span>•</span>
                      <span className="flex items-center gap-1">
                        <span className={`w-2 h-2 rounded-full ${zoneColor(p.zone)}`} />
                        {p.zone}
                      </span>
                    </div>
                    <div className="flex items-center gap-2 mt-2">
                      <span className="badge-blue">{platformName(p.primary_source)}</span>
                      {p.furnishing && (
                        <span className="badge-yellow">
                          {p.furnishing.replace(/_/g, " ")}
                        </span>
                      )}
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="text-xl font-bold text-white">
                      {formatPrice(p.price)}
                    </div>
                    <div className="text-sm text-slate-400">
                      {formatPricePerSqft(p.price_per_sqft)}
                    </div>
                  </div>
                </div>
              </div>
            </Link>
          ))}

          {properties.length === 0 && (
            <div className="text-center py-12 text-slate-400">
              No properties found matching your filters.
            </div>
          )}
        </div>
      )}

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex justify-center items-center gap-2">
          <button
            onClick={() => setPage(Math.max(1, page - 1))}
            disabled={page === 1}
            className="px-4 py-2 rounded-lg bg-slate-700 text-sm disabled:opacity-40 hover:bg-slate-600"
          >
            Previous
          </button>
          <span className="text-sm text-slate-400">
            Page {page} of {totalPages}
          </span>
          <button
            onClick={() => setPage(Math.min(totalPages, page + 1))}
            disabled={page === totalPages}
            className="px-4 py-2 rounded-lg bg-slate-700 text-sm disabled:opacity-40 hover:bg-slate-600"
          >
            Next
          </button>
        </div>
      )}
    </div>
  );
}
