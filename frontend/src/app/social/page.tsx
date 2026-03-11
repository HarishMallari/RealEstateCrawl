"use client";

import { useState, useEffect, useCallback, useRef } from "react";
import {
  fetchSocialListings,
  fetchSocialStats,
  fetchSocialChannels,
  uploadChatExport,
} from "@/lib/api";

/* ───── helpers ───── */
const fmt = (n: number | null | undefined) =>
  n != null ? n.toLocaleString("en-IN") : "—";
const fmtCr = (n: number | null | undefined) =>
  n != null
    ? n >= 10_000_000
      ? `₹${(n / 10_000_000).toFixed(2)} Cr`
      : n >= 100_000
      ? `₹${(n / 100_000).toFixed(2)} L`
      : `₹${n.toLocaleString("en-IN")}`
    : "—";

const PLATFORM_META: Record<string, { label: string; color: string; bg: string }> = {
  telegram: { label: "Telegram", color: "text-sky-400", bg: "bg-sky-400/10" },
  whatsapp: { label: "WhatsApp", color: "text-green-400", bg: "bg-green-400/10" },
  facebook_group: { label: "FB Group", color: "text-blue-400", bg: "bg-blue-400/10" },
  facebook_marketplace: { label: "FB Market", color: "text-blue-400", bg: "bg-blue-400/10" },
  instagram: { label: "Instagram", color: "text-pink-400", bg: "bg-pink-400/10" },
  twitter: { label: "Twitter/X", color: "text-sky-300", bg: "bg-sky-300/10" },
  reddit: { label: "Reddit", color: "text-orange-400", bg: "bg-orange-400/10" },
  youtube: { label: "YouTube", color: "text-red-400", bg: "bg-red-400/10" },
  olx: { label: "OLX", color: "text-teal-400", bg: "bg-teal-400/10" },
  quikr_classifieds: { label: "Quikr", color: "text-cyan-400", bg: "bg-cyan-400/10" },
  chat_export: { label: "Chat Export", color: "text-slate-400", bg: "bg-slate-400/10" },
  other: { label: "Other", color: "text-slate-400", bg: "bg-slate-400/10" },
};

const CONFIDENCE_BADGE: Record<string, { label: string; cls: string }> = {
  high: { label: "High", cls: "bg-emerald-500/20 text-emerald-400 border-emerald-500/30" },
  medium: { label: "Medium", cls: "bg-amber-500/20 text-amber-400 border-amber-500/30" },
  low: { label: "Low", cls: "bg-red-500/20 text-red-400 border-red-500/30" },
};

const PLATFORMS = [
  { value: "", label: "All Platforms" },
  { value: "telegram", label: "Telegram" },
  { value: "whatsapp", label: "WhatsApp" },
  { value: "facebook_group", label: "FB Groups" },
  { value: "facebook_marketplace", label: "FB Marketplace" },
  { value: "instagram", label: "Instagram" },
  { value: "twitter", label: "Twitter/X" },
  { value: "reddit", label: "Reddit" },
  { value: "youtube", label: "YouTube" },
  { value: "olx", label: "OLX" },
  { value: "quikr_classifieds", label: "Quikr" },
  { value: "chat_export", label: "Chat Export" },
];

/* ───── Main Page ───── */
export default function SocialFeedsPage() {
  const [activeTab, setActiveTab] = useState<"feed" | "upload" | "channels" | "stats">("feed");
  const [listings, setListings] = useState<any[]>([]);
  const [stats, setStats] = useState<any>(null);
  const [channels, setChannels] = useState<any[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [statsLoading, setStatsLoading] = useState(true);

  // Filters
  const [platform, setPlatform] = useState("");
  const [confidence, setConfidence] = useState("");
  const [locality, setLocality] = useState("");
  const [bhk, setBhk] = useState("");
  const [search, setSearch] = useState("");
  const [sortBy, setSortBy] = useState("posted_at");
  const [sortOrder, setSortOrder] = useState("desc");

  // Upload state
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploadPlatform, setUploadPlatform] = useState("whatsapp");
  const [uploadGroupName, setUploadGroupName] = useState("");
  const [uploading, setUploading] = useState(false);
  const [uploadResult, setUploadResult] = useState<any>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Selected listing for detail modal
  const [selectedListing, setSelectedListing] = useState<any>(null);

  const loadListings = useCallback(async () => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page, page_size: 20, sort_by: sortBy, sort_order: sortOrder };
      if (platform) params.platform = platform;
      if (confidence) params.confidence = confidence;
      if (locality) params.locality = locality;
      if (bhk) params.bhk = bhk;
      if (search) params.search = search;

      const { data } = await fetchSocialListings(params);
      setListings(data.listings || []);
      setTotal(data.total || 0);
      setTotalPages(data.total_pages || 1);
    } catch (e) {
      console.error("Failed to load social listings:", e);
      setListings([]);
    }
    setLoading(false);
  }, [page, platform, confidence, locality, bhk, search, sortBy, sortOrder]);

  const loadStats = useCallback(async () => {
    setStatsLoading(true);
    try {
      const { data } = await fetchSocialStats();
      setStats(data);
    } catch (e) {
      console.error("Failed to load social stats:", e);
    }
    setStatsLoading(false);
  }, []);

  const loadChannels = useCallback(async () => {
    try {
      const { data } = await fetchSocialChannels();
      setChannels(data.channels || []);
    } catch (e) {
      console.error("Failed to load channels:", e);
    }
  }, []);

  useEffect(() => {
    loadListings();
  }, [loadListings]);

  useEffect(() => {
    loadStats();
    loadChannels();
  }, [loadStats, loadChannels]);

  const handleUpload = async () => {
    if (!uploadFile) return;
    setUploading(true);
    setUploadResult(null);
    try {
      const formData = new FormData();
      formData.append("file", uploadFile);
      formData.append("platform", uploadPlatform);
      formData.append("group_name", uploadGroupName || "Chat Export");
      const { data } = await uploadChatExport(formData);
      setUploadResult(data);
      loadListings();
      loadStats();
    } catch (e: any) {
      setUploadResult({ error: e?.response?.data?.detail || "Upload failed" });
    }
    setUploading(false);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    const file = e.dataTransfer.files[0];
    if (file && file.name.endsWith(".txt")) {
      setUploadFile(file);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-white">Social Feeds</h1>
        <p className="text-sm text-slate-400 mt-1">
          Property listings from social media &amp; messaging channels with NLP extraction &amp; confidence scoring
        </p>
      </div>

      {/* Stats Summary Cards */}
      {stats && (
        <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-3">
          <StatCard label="Total Listings" value={fmt(stats.total_listings)} />
          <StatCard label="Last 24h" value={fmt(stats.last_24h)} accent="text-emerald-400" />
          <StatCard label="Last 7d" value={fmt(stats.last_7d)} accent="text-blue-400" />
          <StatCard label="High Confidence" value={fmt(stats.by_confidence?.high || 0)} accent="text-emerald-400" />
          <StatCard label="Medium" value={fmt(stats.by_confidence?.medium || 0)} accent="text-amber-400" />
          <StatCard label="Spam Filtered" value={fmt(stats.spam_filtered)} accent="text-red-400" />
        </div>
      )}

      {/* Tab Navigation */}
      <div className="flex items-center gap-1 border-b border-slate-800 pb-0">
        {(["feed", "upload", "channels", "stats"] as const).map((tab) => (
          <button
            key={tab}
            onClick={() => setActiveTab(tab)}
            className={`px-4 py-2.5 text-sm font-medium border-b-2 transition-colors ${
              activeTab === tab
                ? "border-blue-500 text-blue-400"
                : "border-transparent text-slate-400 hover:text-slate-200"
            }`}
          >
            {tab === "feed" ? "Live Feed" : tab === "upload" ? "Upload Chat" : tab === "channels" ? "Channels" : "Analytics"}
          </button>
        ))}
      </div>

      {/* Tab Content */}
      {activeTab === "feed" && (
        <FeedTab
          listings={listings}
          loading={loading}
          total={total}
          page={page}
          totalPages={totalPages}
          setPage={setPage}
          platform={platform}
          setPlatform={setPlatform}
          confidence={confidence}
          setConfidence={setConfidence}
          locality={locality}
          setLocality={setLocality}
          bhk={bhk}
          setBhk={setBhk}
          search={search}
          setSearch={setSearch}
          sortBy={sortBy}
          setSortBy={setSortBy}
          sortOrder={sortOrder}
          setSortOrder={setSortOrder}
          onSelect={setSelectedListing}
        />
      )}

      {activeTab === "upload" && (
        <UploadTab
          uploadFile={uploadFile}
          setUploadFile={setUploadFile}
          uploadPlatform={uploadPlatform}
          setUploadPlatform={setUploadPlatform}
          uploadGroupName={uploadGroupName}
          setUploadGroupName={setUploadGroupName}
          uploading={uploading}
          uploadResult={uploadResult}
          handleUpload={handleUpload}
          handleDrop={handleDrop}
          fileInputRef={fileInputRef}
        />
      )}

      {activeTab === "channels" && <ChannelsTab channels={channels} reload={loadChannels} />}

      {activeTab === "stats" && <StatsTab stats={stats} loading={statsLoading} />}

      {/* Detail Modal */}
      {selectedListing && (
        <ListingDetailModal
          listing={selectedListing}
          onClose={() => setSelectedListing(null)}
        />
      )}
    </div>
  );
}

/* ═══════════ Stat Card ═══════════ */
function StatCard({ label, value, accent }: { label: string; value: string; accent?: string }) {
  return (
    <div className="bg-slate-800/50 rounded-xl border border-slate-700/50 p-3">
      <p className="text-xs text-slate-400">{label}</p>
      <p className={`text-lg font-bold mt-0.5 ${accent || "text-white"}`}>{value}</p>
    </div>
  );
}

/* ═══════════ Feed Tab ═══════════ */
function FeedTab({
  listings, loading, total, page, totalPages, setPage,
  platform, setPlatform, confidence, setConfidence,
  locality, setLocality, bhk, setBhk,
  search, setSearch, sortBy, setSortBy, sortOrder, setSortOrder,
  onSelect,
}: any) {
  return (
    <div className="space-y-4">
      {/* Filters */}
      <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-7 gap-3">
        <select
          value={platform}
          onChange={(e) => { setPlatform(e.target.value); setPage(1); }}
          className="bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
        >
          {PLATFORMS.map((p) => (
            <option key={p.value} value={p.value}>{p.label}</option>
          ))}
        </select>

        <select
          value={confidence}
          onChange={(e) => { setConfidence(e.target.value); setPage(1); }}
          className="bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
        >
          <option value="">All Confidence</option>
          <option value="high">High</option>
          <option value="medium">Medium</option>
          <option value="low">Low</option>
        </select>

        <input
          type="text"
          placeholder="Locality..."
          value={locality}
          onChange={(e) => { setLocality(e.target.value); setPage(1); }}
          className="bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white placeholder-slate-500"
        />

        <select
          value={bhk}
          onChange={(e) => { setBhk(e.target.value); setPage(1); }}
          className="bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
        >
          <option value="">All BHK</option>
          <option value="1 BHK">1 BHK</option>
          <option value="2 BHK">2 BHK</option>
          <option value="3 BHK">3 BHK</option>
          <option value="4 BHK">4 BHK</option>
          <option value="5 BHK">5 BHK</option>
        </select>

        <select
          value={sortBy}
          onChange={(e) => setSortBy(e.target.value)}
          className="bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
        >
          <option value="posted_at">Date Posted</option>
          <option value="price">Price</option>
          <option value="area_sqft">Area</option>
          <option value="confidence">Confidence</option>
          <option value="created_at">Date Added</option>
        </select>

        <select
          value={sortOrder}
          onChange={(e) => setSortOrder(e.target.value)}
          className="bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
        >
          <option value="desc">Newest First</option>
          <option value="asc">Oldest First</option>
        </select>

        <input
          type="text"
          placeholder="Search text..."
          value={search}
          onChange={(e) => { setSearch(e.target.value); setPage(1); }}
          className="bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white placeholder-slate-500"
        />
      </div>

      {/* Results count */}
      <p className="text-xs text-slate-500">
        {total} listing{total !== 1 ? "s" : ""} found
      </p>

      {/* Listing Cards */}
      {loading ? (
        <div className="flex justify-center py-12">
          <div className="w-8 h-8 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
        </div>
      ) : listings.length === 0 ? (
        <div className="text-center py-12">
          <p className="text-slate-400">No social listings found.</p>
          <p className="text-sm text-slate-500 mt-1">Upload a chat export or adjust your filters.</p>
        </div>
      ) : (
        <div className="space-y-3">
          {listings.map((l: any) => (
            <SocialListingCard key={l.id} listing={l} onClick={() => onSelect(l)} />
          ))}
        </div>
      )}

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex justify-center gap-2 pt-4">
          <button
            disabled={page <= 1}
            onClick={() => setPage(page - 1)}
            className="px-3 py-1.5 bg-slate-800 text-sm rounded-lg disabled:opacity-40 text-slate-300 hover:bg-slate-700"
          >
            ← Prev
          </button>
          <span className="px-3 py-1.5 text-sm text-slate-400">
            Page {page} of {totalPages}
          </span>
          <button
            disabled={page >= totalPages}
            onClick={() => setPage(page + 1)}
            className="px-3 py-1.5 bg-slate-800 text-sm rounded-lg disabled:opacity-40 text-slate-300 hover:bg-slate-700"
          >
            Next →
          </button>
        </div>
      )}
    </div>
  );
}

/* ═══════════ Social Listing Card ═══════════ */
function SocialListingCard({ listing, onClick }: { listing: any; onClick: () => void }) {
  const pm = PLATFORM_META[listing.source_platform] || PLATFORM_META.other;
  const cb = CONFIDENCE_BADGE[listing.confidence] || CONFIDENCE_BADGE.low;

  return (
    <div
      onClick={onClick}
      className="bg-slate-800/50 rounded-xl border border-slate-700/50 p-4 hover:border-blue-500/30 transition-colors cursor-pointer"
    >
      <div className="flex items-start justify-between gap-4">
        {/* Left: Main info */}
        <div className="flex-1 min-w-0">
          {/* Badges row */}
          <div className="flex items-center gap-2 flex-wrap mb-2">
            <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium ${pm.bg} ${pm.color}`}>
              {pm.label}
            </span>
            <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium border ${cb.cls}`}>
              {cb.label}
            </span>
            {listing.bhk_type && (
              <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium bg-purple-500/10 text-purple-400">
                {listing.bhk_type}
              </span>
            )}
            {listing.property_type && (
              <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium bg-slate-700 text-slate-300">
                {listing.property_type}
              </span>
            )}
            {listing.listed_by && listing.listed_by !== "unknown" && (
              <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium ${
                listing.listed_by === "owner"
                  ? "bg-emerald-500/10 text-emerald-400"
                  : "bg-orange-500/10 text-orange-400"
              }`}>
                {listing.listed_by}
              </span>
            )}
          </div>

          {/* Title */}
          <h3 className="text-white font-medium text-sm truncate">
            {listing.locality || "Location not extracted"}{" "}
            {listing.bhk_type && `• ${listing.bhk_type}`}{" "}
            {listing.property_type && `• ${listing.property_type}`}
          </h3>

          {/* Details row */}
          <div className="flex items-center gap-4 mt-1.5 text-xs text-slate-400">
            {listing.price && <span className="text-emerald-400 font-medium">{fmtCr(listing.price)}</span>}
            {listing.area_sqft && <span>{fmt(listing.area_sqft)} sqft</span>}
            {listing.price_per_sqft && <span>₹{fmt(Math.round(listing.price_per_sqft))}/sqft</span>}
            {listing.possession_status && <span>{listing.possession_status}</span>}
          </div>

          {/* Source info */}
          <div className="flex items-center gap-3 mt-1.5 text-xs text-slate-500">
            {listing.source_group && <span>📌 {listing.source_group}</span>}
            {listing.posted_by && <span>👤 {listing.posted_by}</span>}
            {listing.posted_at && (
              <span>{new Date(listing.posted_at).toLocaleDateString("en-IN")}</span>
            )}
          </div>

          {/* Raw text preview */}
          {listing.raw_text && (
            <p className="text-xs text-slate-500 mt-2 line-clamp-2 italic">
              &quot;{listing.raw_text.slice(0, 200)}&quot;
            </p>
          )}
        </div>

        {/* Right: Contact */}
        <div className="flex flex-col items-end gap-1 text-right shrink-0">
          {listing.contact_phone && (
            <span className="text-xs text-blue-400 font-mono">{listing.contact_phone}</span>
          )}
          {listing.contact_name && (
            <span className="text-xs text-slate-400">{listing.contact_name}</span>
          )}
        </div>
      </div>
    </div>
  );
}

/* ═══════════ Upload Tab ═══════════ */
function UploadTab({
  uploadFile, setUploadFile, uploadPlatform, setUploadPlatform,
  uploadGroupName, setUploadGroupName, uploading, uploadResult,
  handleUpload, handleDrop, fileInputRef,
}: any) {
  return (
    <div className="max-w-2xl space-y-6">
      <div className="bg-slate-800/50 rounded-xl border border-slate-700/50 p-6">
        <h3 className="text-white font-semibold mb-4">Upload Chat Export</h3>
        <p className="text-sm text-slate-400 mb-4">
          Upload a WhatsApp or Telegram chat export (.txt file). The NLP pipeline will extract
          property listings with price, area, BHK, locality, and confidence scoring.
        </p>

        {/* Drop Zone */}
        <div
          onDragOver={(e) => e.preventDefault()}
          onDrop={handleDrop}
          onClick={() => fileInputRef.current?.click()}
          className="border-2 border-dashed border-slate-600 rounded-xl p-8 text-center cursor-pointer hover:border-blue-500/50 transition-colors"
        >
          <input
            ref={fileInputRef}
            type="file"
            accept=".txt"
            className="hidden"
            onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
          />
          {uploadFile ? (
            <div>
              <p className="text-white font-medium">{uploadFile.name}</p>
              <p className="text-sm text-slate-400 mt-1">
                {(uploadFile.size / 1024).toFixed(1)} KB — Click to change
              </p>
            </div>
          ) : (
            <div>
              <svg className="w-10 h-10 text-slate-500 mx-auto mb-3" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5}
                  d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" />
              </svg>
              <p className="text-slate-300">Drag &amp; drop a .txt chat export</p>
              <p className="text-sm text-slate-500 mt-1">or click to browse</p>
            </div>
          )}
        </div>

        {/* Options */}
        <div className="grid grid-cols-2 gap-4 mt-4">
          <div>
            <label className="text-xs text-slate-400 mb-1 block">Platform</label>
            <select
              value={uploadPlatform}
              onChange={(e) => setUploadPlatform(e.target.value)}
              className="w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
            >
              <option value="whatsapp">WhatsApp</option>
              <option value="telegram">Telegram</option>
              <option value="chat_export">Other</option>
            </select>
          </div>
          <div>
            <label className="text-xs text-slate-400 mb-1 block">Group Name</label>
            <input
              type="text"
              value={uploadGroupName}
              onChange={(e) => setUploadGroupName(e.target.value)}
              placeholder="e.g., Bangalore Property Deals"
              className="w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white placeholder-slate-500"
            />
          </div>
        </div>

        {/* Upload Button */}
        <button
          onClick={handleUpload}
          disabled={!uploadFile || uploading}
          className="mt-4 w-full bg-blue-600 hover:bg-blue-500 disabled:bg-slate-700 disabled:text-slate-500 text-white py-2.5 rounded-lg text-sm font-medium transition-colors"
        >
          {uploading ? "Processing..." : "Upload & Extract Listings"}
        </button>

        {/* Upload Result */}
        {uploadResult && (
          <div className={`mt-4 p-4 rounded-lg border ${
            uploadResult.error
              ? "bg-red-900/20 border-red-500/30 text-red-400"
              : "bg-emerald-900/20 border-emerald-500/30 text-emerald-400"
          }`}>
            {uploadResult.error ? (
              <p className="text-sm">{uploadResult.error}</p>
            ) : (
              <div className="space-y-1 text-sm">
                <p className="font-medium">✓ Chat export processed successfully!</p>
                <p>Property listings found: {uploadResult.stats?.property_messages_found || 0}</p>
                <p>New listings saved: {uploadResult.stats?.saved || 0}</p>
                <p>Duplicates skipped: {uploadResult.stats?.duplicates_skipped || 0}</p>
                {uploadResult.stats?.by_confidence && (
                  <p>
                    Confidence: High {uploadResult.stats.by_confidence.high || 0} •
                    Medium {uploadResult.stats.by_confidence.medium || 0} •
                    Low {uploadResult.stats.by_confidence.low || 0}
                  </p>
                )}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Compliance Note */}
      <div className="bg-amber-900/10 border border-amber-500/20 rounded-xl p-4">
        <p className="text-sm text-amber-400 font-medium">📋 Compliance Note</p>
        <p className="text-xs text-amber-400/70 mt-1">
          The chat export approach is the most WhatsApp ToS-compliant method.
          Export your WhatsApp group chat as a .txt file (without media) and upload it here.
        </p>
      </div>
    </div>
  );
}

/* ═══════════ Channels Tab ═══════════ */
function ChannelsTab({ channels, reload }: { channels: any[]; reload: () => void }) {
  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-white font-semibold">Monitored Channels</h3>
        <button
          onClick={reload}
          className="px-3 py-1.5 bg-slate-800 rounded-lg text-sm text-slate-300 hover:bg-slate-700"
        >
          Refresh
        </button>
      </div>

      {channels.length === 0 ? (
        <div className="bg-slate-800/50 rounded-xl border border-slate-700/50 p-8 text-center">
          <p className="text-slate-400">No channels configured yet.</p>
          <p className="text-sm text-slate-500 mt-1">
            Channels are added when crawlers are started or configured via the API.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {channels.map((ch: any) => {
            const pm = PLATFORM_META[ch.platform] || PLATFORM_META.other;
            return (
              <div key={ch.id} className="bg-slate-800/50 rounded-xl border border-slate-700/50 p-4">
                <div className="flex items-center gap-2 mb-2">
                  <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium ${pm.bg} ${pm.color}`}>
                    {pm.label}
                  </span>
                  <span className={`w-2 h-2 rounded-full ${ch.is_active ? "bg-emerald-400" : "bg-slate-600"}`} />
                </div>
                <h4 className="text-white font-medium text-sm">{ch.channel_name}</h4>
                <div className="flex items-center gap-4 mt-2 text-xs text-slate-400">
                  <span>{ch.total_messages_processed} msgs</span>
                  <span>{ch.total_listings_extracted} listings</span>
                  {ch.last_checked_at && (
                    <span>Last: {new Date(ch.last_checked_at).toLocaleDateString("en-IN")}</span>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

/* ═══════════ Stats Tab ═══════════ */
function StatsTab({ stats, loading }: { stats: any; loading: boolean }) {
  if (loading) {
    return (
      <div className="flex justify-center py-12">
        <div className="w-8 h-8 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }
  if (!stats) {
    return <p className="text-slate-400 text-center py-8">No analytics data available yet.</p>;
  }

  return (
    <div className="space-y-6">
      {/* Platform Breakdown */}
      <div className="bg-slate-800/50 rounded-xl border border-slate-700/50 p-6">
        <h3 className="text-white font-semibold mb-4">Listings by Platform</h3>
        <div className="space-y-2">
          {Object.entries(stats.by_platform || {}).map(([platform, count]: [string, any]) => {
            const pm = PLATFORM_META[platform] || PLATFORM_META.other;
            const pct = stats.total_listings ? Math.round((count / stats.total_listings) * 100) : 0;
            return (
              <div key={platform} className="flex items-center gap-3">
                <span className={`text-xs font-medium w-28 ${pm.color}`}>{pm.label}</span>
                <div className="flex-1 bg-slate-700/50 rounded-full h-2.5">
                  <div
                    className={`h-full rounded-full ${pm.bg.replace("/10", "/50")}`}
                    style={{ width: `${pct}%` }}
                  />
                </div>
                <span className="text-xs text-slate-400 w-16 text-right">{count} ({pct}%)</span>
              </div>
            );
          })}
        </div>
      </div>

      {/* Confidence Distribution */}
      <div className="bg-slate-800/50 rounded-xl border border-slate-700/50 p-6">
        <h3 className="text-white font-semibold mb-4">Confidence Distribution</h3>
        <div className="grid grid-cols-3 gap-4">
          {(["high", "medium", "low"] as const).map((level) => {
            const cb = CONFIDENCE_BADGE[level];
            const count = stats.by_confidence?.[level] || 0;
            const pct = stats.total_listings ? Math.round((count / stats.total_listings) * 100) : 0;
            return (
              <div key={level} className="bg-slate-900/50 rounded-xl p-4 text-center">
                <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${cb.cls}`}>
                  {cb.label}
                </span>
                <p className="text-2xl font-bold text-white mt-2">{count}</p>
                <p className="text-xs text-slate-400">{pct}% of total</p>
              </div>
            );
          })}
        </div>
      </div>

      {/* Top Localities */}
      {stats.top_localities && stats.top_localities.length > 0 && (
        <div className="bg-slate-800/50 rounded-xl border border-slate-700/50 p-6">
          <h3 className="text-white font-semibold mb-4">Top Localities (Social)</h3>
          <div className="space-y-2">
            {stats.top_localities.map((loc: any, i: number) => (
              <div key={loc.locality} className="flex items-center justify-between">
                <span className="text-sm text-slate-300">
                  <span className="text-slate-500 mr-2">{i + 1}.</span>
                  {loc.locality}
                </span>
                <span className="text-sm text-slate-400">{loc.count} listings</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Avg Prices by Platform */}
      {stats.avg_prices_by_platform && Object.keys(stats.avg_prices_by_platform).length > 0 && (
        <div className="bg-slate-800/50 rounded-xl border border-slate-700/50 p-6">
          <h3 className="text-white font-semibold mb-4">Average Prices by Platform</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-slate-400 text-xs border-b border-slate-700">
                  <th className="text-left py-2 px-3">Platform</th>
                  <th className="text-right py-2 px-3">Avg Price</th>
                  <th className="text-right py-2 px-3">Avg ₹/sqft</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(stats.avg_prices_by_platform).map(([plat, data]: [string, any]) => {
                  const pm = PLATFORM_META[plat] || PLATFORM_META.other;
                  return (
                    <tr key={plat} className="border-b border-slate-700/50">
                      <td className={`py-2 px-3 ${pm.color}`}>{pm.label}</td>
                      <td className="py-2 px-3 text-right text-white">{fmtCr(data.avg_price)}</td>
                      <td className="py-2 px-3 text-right text-slate-300">{data.avg_price_per_sqft ? `₹${fmt(data.avg_price_per_sqft)}` : "—"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

/* ═══════════ Detail Modal ═══════════ */
function ListingDetailModal({ listing, onClose }: { listing: any; onClose: () => void }) {
  const pm = PLATFORM_META[listing.source_platform] || PLATFORM_META.other;
  const cb = CONFIDENCE_BADGE[listing.confidence] || CONFIDENCE_BADGE.low;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm" onClick={onClose}>
      <div
        className="bg-slate-900 border border-slate-700 rounded-2xl max-w-2xl w-full mx-4 max-h-[80vh] overflow-y-auto"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="sticky top-0 bg-slate-900 border-b border-slate-800 px-6 py-4 flex items-center justify-between">
          <h2 className="text-white font-semibold">Listing Detail</h2>
          <button onClick={onClose} className="text-slate-400 hover:text-white">✕</button>
        </div>

        <div className="px-6 py-4 space-y-4">
          {/* Badges */}
          <div className="flex items-center gap-2 flex-wrap">
            <span className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-medium ${pm.bg} ${pm.color}`}>
              {pm.label}
            </span>
            <span className={`inline-flex items-center px-2.5 py-1 rounded-full text-xs font-medium border ${cb.cls}`}>
              Confidence: {cb.label}
            </span>
          </div>

          {/* Property Details */}
          <div className="grid grid-cols-2 gap-3">
            <DetailRow label="Locality" value={listing.locality} />
            <DetailRow label="Zone" value={listing.zone} />
            <DetailRow label="Price" value={fmtCr(listing.price)} />
            <DetailRow label="Area" value={listing.area_sqft ? `${fmt(listing.area_sqft)} sqft` : "—"} />
            <DetailRow label="Price/sqft" value={listing.price_per_sqft ? `₹${fmt(Math.round(listing.price_per_sqft))}` : "—"} />
            <DetailRow label="BHK" value={listing.bhk_type} />
            <DetailRow label="Type" value={listing.property_type} />
            <DetailRow label="Possession" value={listing.possession_status} />
            <DetailRow label="Listed By" value={listing.listed_by} />
            <DetailRow label="Contact" value={listing.contact_phone || listing.contact_name} />
          </div>

          {/* Source */}
          <div className="bg-slate-800/50 rounded-lg p-3 space-y-1">
            <p className="text-xs text-slate-400">Source: {listing.source_group || "—"}</p>
            <p className="text-xs text-slate-400">Posted by: {listing.posted_by || "—"}</p>
            {listing.posted_at && (
              <p className="text-xs text-slate-400">
                Posted: {new Date(listing.posted_at).toLocaleString("en-IN")}
              </p>
            )}
            {listing.source_url && (
              <a href={listing.source_url} target="_blank" rel="noopener noreferrer"
                className="text-xs text-blue-400 hover:underline">
                View Original →
              </a>
            )}
          </div>

          {/* Raw Text */}
          {listing.raw_text && (
            <div>
              <p className="text-xs text-slate-400 mb-1">Raw Message</p>
              <div className="bg-slate-800/50 rounded-lg p-3 max-h-40 overflow-y-auto">
                <p className="text-xs text-slate-300 whitespace-pre-wrap font-mono">{listing.raw_text}</p>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function DetailRow({ label, value }: { label: string; value: any }) {
  return (
    <div>
      <p className="text-xs text-slate-500">{label}</p>
      <p className="text-sm text-white">{value || "—"}</p>
    </div>
  );
}
