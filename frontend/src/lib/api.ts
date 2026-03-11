import axios from "axios";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

const api = axios.create({
  baseURL: `${API_BASE}/api/v1`,
  timeout: 30000,
  headers: { "Content-Type": "application/json" },
});

// ─── Dashboard ──────────────────────────────────────────────
export const fetchDashboardSummary = () => api.get("/dashboard/summary");
export const fetchPriceDistribution = (params?: Record<string, string>) =>
  api.get("/dashboard/price-distribution", { params });
export const fetchPriceTrends = (params?: Record<string, string>) =>
  api.get("/dashboard/price-trends", { params });
export const fetchHeatmapData = () => api.get("/dashboard/heatmap");
export const fetchPlatformComparison = () =>
  api.get("/dashboard/platform-comparison");
export const fetchReraCompliance = () => api.get("/dashboard/rera-compliance");
export const fetchDataFreshness = () => api.get("/dashboard/data-freshness");

// ─── Properties ─────────────────────────────────────────────
export const fetchProperties = (params: Record<string, any>) =>
  api.get("/properties", { params });
export const fetchProperty = (id: string) => api.get(`/properties/${id}`);
export const fetchPriceHistory = (id: string) =>
  api.get(`/properties/${id}/price-history`);
export const fetchCrossPlatform = (id: string) =>
  api.get(`/properties/${id}/cross-platform`);

// ─── Localities ─────────────────────────────────────────────
export const fetchLocalities = (zone?: string) =>
  api.get("/localities", { params: zone ? { zone } : {} });
export const searchLocalities = (q: string) =>
  api.get("/localities/search", { params: { q } });
export const fetchLocalityStats = (locality?: string) =>
  api.get("/localities/stats", { params: locality ? { locality_name: locality } : {} });
export const compareLocalities = (names: string[]) =>
  api.post("/localities/compare", { localities: names });
export const fetchLocalityInfrastructure = (name: string) =>
  api.get(`/localities/${encodeURIComponent(name)}/infrastructure`);

// ─── Predictions ────────────────────────────────────────────
export const fetchPredictions = (params?: Record<string, any>) =>
  api.get("/predictions", { params });
export const requestForecast = (data: Record<string, any>) =>
  api.post("/predictions/forecast", data);

// ─── Recommendations ────────────────────────────────────────
export const fetchTopDeals = (params?: Record<string, any>) =>
  api.get("/recommendations/top-deals", { params });
export const fetchUndervalued = (params?: Record<string, any>) =>
  api.get("/recommendations/undervalued", { params });
export const fetchOverpriced = (params?: Record<string, any>) =>
  api.get("/recommendations/overpriced", { params });
export const fetchEmergingLocalities = () =>
  api.get("/recommendations/emerging-localities");
export const fetchAlerts = () => api.get("/recommendations/alerts");

// ─── Scraping ───────────────────────────────────────────────
export const triggerScrape = (data: { platforms?: string[]; max_pages?: number }) =>
  api.post("/scraping/trigger", data);
export const fetchScrapeStatus = (params?: Record<string, string>) =>
  api.get("/scraping/status", { params });

// ─── Zones (Drill-Down) ────────────────────────────────────
export const fetchZones = () => api.get("/zones");
export const fetchZoneLocalities = (zone: string) =>
  api.get(`/zones/${zone}/localities`);
export const fetchZoneLocalityProperties = (
  zone: string,
  locality: string,
  params: Record<string, any>,
) => api.get(`/zones/${zone}/localities/${encodeURIComponent(locality)}/properties`, { params });
export const fetchZoneLocalityLeaderboard = (zone: string, locality: string) =>
  api.get(`/zones/${zone}/localities/${encodeURIComponent(locality)}/leaderboard`);

// ─── Social Feeds ───────────────────────────────────────────
export const fetchSocialListings = (params?: Record<string, any>) =>
  api.get("/social/listings", { params });
export const fetchSocialListing = (id: string) =>
  api.get(`/social/listings/${id}`);
export const fetchSocialStats = () => api.get("/social/stats");
export const fetchSocialChannels = (params?: Record<string, any>) =>
  api.get("/social/channels", { params });
export const addSocialChannel = (data: Record<string, any>) =>
  api.post("/social/channels", data);
export const updateSocialChannel = (id: string, data: Record<string, any>) =>
  api.patch(`/social/channels/${id}`, data);
export const deleteSocialChannel = (id: string) =>
  api.delete(`/social/channels/${id}`);
export const fetchSocialPlatforms = () => api.get("/social/platforms");
export const uploadChatExport = (formData: FormData) =>
  api.post("/social/upload-chat", formData, {
    headers: { "Content-Type": "multipart/form-data" },
  });

export default api;
