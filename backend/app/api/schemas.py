"""
Pydantic schemas for API request/response validation.
"""
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime


# ---- Property Schemas ----

class PropertyBase(BaseModel):
    price: Optional[float] = None
    price_per_sqft: Optional[float] = None
    listing_type: Optional[str] = "sale"
    plot_size_sqft: Optional[float] = None
    carpet_area_sqft: Optional[float] = None
    super_buildup_area_sqft: Optional[float] = None
    bhk_type: Optional[str] = None
    property_type: Optional[str] = None
    furnishing: Optional[str] = "unknown"
    possession_status: Optional[str] = "unknown"
    facing: Optional[str] = None
    floor_number: Optional[int] = None
    total_floors: Optional[int] = None
    builder_name: Optional[str] = None
    project_name: Optional[str] = None
    rera_id: Optional[str] = None
    rera_registered: bool = False
    amenities: List[str] = []
    address: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class PropertyResponse(PropertyBase):
    id: str
    locality_name: Optional[str] = None
    zone: Optional[str] = None
    primary_source: str
    source_url: Optional[str] = None
    listing_date: Optional[datetime] = None
    last_seen_date: Optional[datetime] = None
    is_active: bool = True
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class PropertyListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    properties: List[PropertyResponse]


class PropertyFilter(BaseModel):
    zone: Optional[str] = None
    locality: Optional[str] = None
    bhk_type: Optional[str] = None
    property_type: Optional[str] = None
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    min_area: Optional[float] = None
    max_area: Optional[float] = None
    possession_status: Optional[str] = None
    builder_name: Optional[str] = None
    rera_registered: Optional[bool] = None
    source: Optional[str] = None
    listing_type: Optional[str] = "sale"
    sort_by: str = "listing_date"
    sort_order: str = "desc"


# ---- Locality Schemas ----

class LocalityResponse(BaseModel):
    id: str
    canonical_name: str
    zone: str
    pincode: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    nearest_metro_station: Optional[str] = None
    metro_distance_km: Optional[float] = None
    nearest_it_park: Optional[str] = None
    it_park_distance_km: Optional[float] = None
    infrastructure_score: Optional[float] = None
    upcoming_infra: Dict = {}
    aliases: List[str] = []

    class Config:
        from_attributes = True


class LocalityStatResponse(BaseModel):
    locality_name: str
    zone: str
    avg_price_per_sqft: Optional[float] = None
    median_price_per_sqft: Optional[float] = None
    min_price_per_sqft: Optional[float] = None
    max_price_per_sqft: Optional[float] = None
    total_listings: int = 0
    price_change_1m_pct: Optional[float] = None
    price_change_3m_pct: Optional[float] = None
    price_change_6m_pct: Optional[float] = None
    price_change_1y_pct: Optional[float] = None
    stats_by_bhk: Dict = {}
    computed_at: Optional[datetime] = None


class LocalityCompareRequest(BaseModel):
    localities: List[str] = Field(..., min_length=2, max_length=5)


class LocalityCompareResponse(BaseModel):
    localities: List[LocalityStatResponse]


# ---- Prediction Schemas ----

class PredictionRequest(BaseModel):
    locality: str
    property_type: Optional[str] = None
    bhk_type: Optional[str] = None
    horizon_months: int = Field(default=6, ge=3, le=12)


class PredictionResponse(BaseModel):
    locality: str
    property_type: Optional[str] = None
    bhk_type: Optional[str] = None
    horizon_months: int
    current_price_per_sqft: float
    predicted_price_per_sqft: float
    appreciation_pct: float
    confidence_lower: float
    confidence_upper: float
    confidence_level: float = 0.95
    metro_impact_score: Optional[float] = None
    it_corridor_score: Optional[float] = None
    infra_pipeline_score: Optional[float] = None
    prediction_date: datetime
    model_name: Optional[str] = None


class PredictionListResponse(BaseModel):
    predictions: List[PredictionResponse]


# ---- Recommendation Schemas ----

class BuyScoreResponse(BaseModel):
    property_id: str
    total_score: float
    price_vs_market_score: Optional[float] = None
    appreciation_score: Optional[float] = None
    plot_value_score: Optional[float] = None
    amenity_score: Optional[float] = None
    platform_price_diff_score: Optional[float] = None
    rera_compliance_score: Optional[float] = None
    builder_reputation_score: Optional[float] = None
    transit_proximity_score: Optional[float] = None
    infrastructure_score: Optional[float] = None
    is_undervalued: bool = False
    is_overpriced: bool = False
    is_best_value: bool = False
    is_emerging_locality: bool = False
    buy_timing: Optional[str] = None
    timing_reason: Optional[str] = None
    lowest_price_platform: Optional[str] = None
    price_difference_pct: Optional[float] = None
    computed_at: datetime

    class Config:
        from_attributes = True


class RecommendationListResponse(BaseModel):
    total: int
    recommendations: List[Dict[str, Any]]


# ---- Dashboard Schemas ----

class DashboardSummary(BaseModel):
    total_properties: int
    total_localities: int
    avg_price_per_sqft: Optional[float] = None
    median_price_per_sqft: Optional[float] = None
    platforms_active: int
    last_scrape_time: Optional[datetime] = None
    price_by_zone: Dict[str, float] = {}
    top_localities: List[Dict[str, Any]] = []
    recent_alerts: List[Dict[str, Any]] = []


class PriceDistribution(BaseModel):
    locality: str
    bins: List[float]
    counts: List[int]
    mean: float
    median: float
    std: float


class PriceTrend(BaseModel):
    locality: str
    dates: List[str]
    prices: List[float]
    period: str = "monthly"


class HeatmapData(BaseModel):
    points: List[Dict[str, Any]]  # [{lat, lng, price_per_sqft, locality}]


class CrossPlatformComparison(BaseModel):
    property_id: Optional[str] = None
    locality: str
    bhk_type: Optional[str] = None
    platforms: Dict[str, Dict[str, Any]]  # platform -> {price, url, last_seen}


# ---- Scraping Schemas ----

class ScrapeRequest(BaseModel):
    platforms: Optional[List[str]] = None  # None = all platforms
    max_pages: int = Field(default=10, ge=1, le=100)


class ScrapeStatusResponse(BaseModel):
    platform: str
    status: str
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    total_listings_found: int = 0
    new_listings: int = 0
    updated_listings: int = 0
    errors_count: int = 0
    duration_seconds: Optional[float] = None
