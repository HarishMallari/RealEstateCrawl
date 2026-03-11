# Software Design Document

## Real Estate Price Intelligence Platform — Bangalore

| Field | Value |
|-------|-------|
| **Version** | 1.0.0 |
| **Last Updated** | 2025 |
| **Status** | Active Development |
| **Tech Stack** | FastAPI · Next.js 14 · SQLite · SQLAlchemy 2 · scikit-learn |

---

## Table of Contents

1. [Introduction](#1-introduction)
2. [System Overview](#2-system-overview)
3. [Architecture](#3-architecture)
4. [Data Flow](#4-data-flow)
5. [Backend Design](#5-backend-design)
6. [Frontend Design](#6-frontend-design)
7. [Database Schema](#7-database-schema)
8. [API Design](#8-api-design)
9. [Scraping Engine](#9-scraping-engine)
10. [Social Media Crawling & NLP Pipeline](#10-social-media-crawling--nlp-pipeline)
11. [Machine Learning Module](#11-machine-learning-module)
12. [Data Processing Pipeline](#12-data-processing-pipeline)
13. [Security Considerations](#13-security-considerations)
14. [Deployment](#14-deployment)
15. [Future Enhancements](#15-future-enhancements)

---

## 1. Introduction

### 1.1 Purpose

This document describes the software architecture and design of the **Real Estate Price Intelligence Platform**, a full-stack application for aggregating, analyzing, and predicting residential property prices in Bangalore across 13 real estate portals and 8 social media channels.

### 1.2 Scope

The system covers:

- **Data Acquisition** — Web scraping from 13 platforms + social media crawling from 8 channels.
- **Data Processing** — Cleaning, deduplication, normalization, and NLP extraction.
- **Analytics** — Price statistics, zone analysis, locality comparison, and trend detection.
- **Machine Learning** — Price prediction (3/6/12 month horizons) and buy-score recommendations.
- **Visualization** — Interactive dashboard with 8 pages, heatmaps, charts, and drill-down navigation.

### 1.3 Key Design Decisions

| Decision | Rationale |
|----------|-----------|
| **SQLite** over PostgreSQL | Zero-configuration local dev; single-file DB; async support via aiosqlite |
| **FastAPI** over Django/Flask | Native async, auto-generated OpenAPI docs, Pydantic validation |
| **Next.js 14 App Router** | Server/client component model, file-based routing, built-in optimizations |
| **Fingerprint deduplication** | SHA-256 hash of (locality + bhk + area + price) to detect cross-platform duplicates |
| **Confidence scoring** for social data | Social posts are noisy; 3-tier scoring (high/medium/low) lets users filter quality |

---

## 2. System Overview

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           USER (Browser)                                │
│                       http://localhost:3000                              │
└───────────────────────────┬─────────────────────────────────────────────┘
                            │ HTTP (Axios)
                            ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                     FRONTEND (Next.js 14)                               │
│  ┌──────────┐ ┌───────────┐ ┌──────────┐ ┌───────────┐ ┌───────────┐  │
│  │Dashboard │ │Properties │ │  Zones   │ │Localities │ │Predictions│  │
│  └──────────┘ └───────────┘ └──────────┘ └───────────┘ └───────────┘  │
│  ┌──────────────┐ ┌──────────┐ ┌──────────────┐                       │
│  │Recommendations│ │ Heatmap  │ │ Social Feeds │                       │
│  └──────────────┘ └──────────┘ └──────────────┘                       │
│                                                                         │
│  Components: Sidebar.tsx     Libraries: api.ts, format.ts               │
└───────────────────────────┬─────────────────────────────────────────────┘
                            │ REST API (JSON)
                            │ http://localhost:8000/api/v1/*
                            ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                     BACKEND (FastAPI)                                    │
│                                                                         │
│  ┌─────────────────────── API Layer ──────────────────────────────┐     │
│  │ properties │ localities │ predictions │ recommendations        │     │
│  │ dashboard  │ scraping   │ zones       │ social                 │     │
│  └────────────────────────┬──────────────────────────────────────┘     │
│                           │                                             │
│  ┌────────────────────────┼──────────────────────────────────────┐     │
│  │              Business Logic / Services                        │     │
│  │  ┌──────────┐  ┌────────────┐  ┌──────────────┐              │     │
│  │  │ Scrapers │  │  Pipeline  │  │  ML Engine   │              │     │
│  │  │ (13+8)   │  │ (NLP/Clean)│  │ (Predict/    │              │     │
│  │  │          │  │            │  │  Recommend)  │              │     │
│  │  └──────────┘  └────────────┘  └──────────────┘              │     │
│  └───────────────────────────────────────────────────────────────┘     │
│                           │                                             │
│  ┌───────────────────────────────────────────────────────────────┐     │
│  │              SQLAlchemy ORM (async + sync)                    │     │
│  └───────────────────────┬───────────────────────────────────────┘     │
└──────────────────────────┼──────────────────────────────────────────────┘
                           │
                           ▼
                ┌─────────────────────┐
                │   SQLite Database   │
                │  realestate.db      │
                │  (13 tables)        │
                └─────────────────────┘
```

---

## 3. Architecture

### 3.1 Architectural Style

The system uses a **layered client-server architecture**:

1. **Presentation Layer** — Next.js SPA with client-side rendering (`"use client"` pages).
2. **API Layer** — FastAPI REST endpoints with Pydantic validation and OpenAPI documentation.
3. **Business Logic Layer** — Scrapers, pipeline processing, NLP extraction, ML models.
4. **Data Access Layer** — SQLAlchemy 2.0 async ORM with repository pattern.
5. **Storage Layer** — SQLite file-based database.

### 3.2 Key Architectural Patterns

| Pattern | Application |
|---------|-------------|
| **Repository / Data Mapper** | SQLAlchemy models map to DB tables; API routes query via session |
| **Pipeline** | Raw scraping → clean → normalize → deduplicate → store |
| **Strategy** | Each scraper/crawler is an independent module implementing platform-specific logic |
| **Observer (implicit)** | Market alerts generated when price changes exceed thresholds |
| **Composite Score** | Buy Score aggregates 10 sub-scores into a single recommendation metric |

### 3.3 Component Interaction

```
Frontend ──(Axios)──▶ FastAPI ──(SQLAlchemy)──▶ SQLite
                         │
                    ┌────┴────┐
                    ▼         ▼
               Scrapers    ML Engine
               (httpx)     (sklearn/xgboost)
                    │         │
                    ▼         │
               Pipeline ◄────┘
               (clean/dedup/normalize)
                    │
                    ▼
                 SQLite
```

---

## 4. Data Flow

### 4.1 Property Data Flow (Web Scraping)

```
Real Estate Portal (e.g., 99acres.com)
       │
       ▼
  ┌──────────────┐
  │  Scraper      │  HTTP request via httpx + BeautifulSoup/lxml parsing
  │  (per platform)│
  └──────┬───────┘
         │ raw HTML/JSON → structured dict
         ▼
  ┌──────────────┐
  │  Data Cleaner │  Normalize types, fix units, parse dates
  └──────┬───────┘
         ▼
  ┌──────────────────┐
  │  Locality         │  Fuzzy match raw locality names → canonical names
  │  Normalizer       │  (uses rapidfuzz for approximate matching)
  └──────┬───────────┘
         ▼
  ┌──────────────────┐
  │  Area Parser      │  Convert sqft/sqyd/acres, handle carpet vs super built-up
  └──────┬───────────┘
         ▼
  ┌──────────────────┐
  │  Deduplicator     │  SHA-256 fingerprint from (locality + bhk + area + price)
  └──────┬───────────┘    Match? → Update existing | New → Insert
         ▼
  ┌──────────────────┐
  │  RawListing       │  Store original data for audit trail
  │  Property         │  Store cleaned, canonical property record
  │  PriceHistory     │  Append price snapshots for trend analysis
  └──────────────────┘
```

### 4.2 Social Data Flow (Social Media Crawling)

```
Social Channel (Telegram/WhatsApp/Facebook/etc.)
       │
       ▼
  ┌────────────────┐
  │  Social Crawler │  Platform-specific extraction
  │  (per channel)  │  (Telethon / chat parser / Playwright / API)
  └──────┬─────────┘
         │ raw text + metadata
         ▼
  ┌──────────────────────┐
  │  NLP Extractor        │  social_extractor.py
  │  (Regex Pipeline)     │
  │                       │
  │  Extract:             │
  │   • Price (₹ formats) │
  │   • BHK type          │
  │   • Area (sqft)       │
  │   • Locality names    │
  │   • Contact info      │
  │   • Property type     │
  │   • Listed by         │
  │                       │
  │  Compute:             │
  │   • Confidence score  │  (high / medium / low based on fields extracted)
  │   • Fingerprint       │  (for dedup within social)
  │   • Spam detection    │  (keyword heuristics)
  └──────┬───────────────┘
         ▼
  ┌──────────────────┐
  │  SocialListing    │  Store parsed social listing
  │  (social_listings)│  Optionally link to existing Property via fingerprint
  └──────────────────┘
```

### 4.3 Prediction Data Flow

```
  LocalityStat (aggregated prices)
       │
       ▼
  ┌──────────────────┐
  │  Feature           │  Price trends, infrastructure scores,
  │  Engineering       │  metro proximity, IT corridor, BHK mix
  └──────┬───────────┘
         ▼
  ┌──────────────────┐
  │  XGBoost Model    │  Trained on historical locality-level price data
  │  (predictor.py)   │  Outputs: predicted_price, confidence_lower, confidence_upper
  └──────┬───────────┘
         ▼
  ┌──────────────────┐
  │  PricePrediction  │  Store per-locality × horizon (3/6/12 months)
  │  ModelMetadata    │  Track MAE, RMSE, MAPE, R² per model version
  └──────────────────┘
```

### 4.4 Recommendation Data Flow

```
  Property + LocalityStat + PricePrediction
       │
       ▼
  ┌──────────────────────────┐
  │  Buy Score Calculator     │  buy_score.py
  │                           │
  │  Sub-scores (0–100):      │
  │   • Price vs market       │
  │   • Appreciation forecast │
  │   • Plot value             │
  │   • Amenity quality       │
  │   • Cross-platform delta  │
  │   • RERA compliance       │
  │   • Builder reputation    │
  │   • Transit proximity     │
  │   • Infrastructure        │
  │                           │
  │  Weighted average ──────▶ │  total_score (0–100)
  │                           │
  │  Thresholds:              │
  │   • Undervalued: price < 0.85 × locality avg │
  │   • Overpriced:  price > 1.20 × locality avg │
  │   • Best Value:  top 10% by total_score       │
  └──────┬───────────────────┘
         ▼
  ┌──────────────────────┐
  │  BuyScore             │  Per-property composite score
  │  MarketAlert          │  Triggered on significant events
  └──────────────────────┘
```

---

## 5. Backend Design

### 5.1 Application Structure

```
backend/app/
├── main.py           # FastAPI app factory + lifespan manager
├── config.py         # Pydantic BaseSettings (env-aware)
├── database.py       # Async + sync SQLAlchemy engines
├── models/           # 13 ORM models across 6 files
├── api/              # 8 routers + shared schemas
├── scrapers/         # 18 scraper modules (13 web + 5 social)
├── pipeline/         # 6 pipeline modules (NLP, clean, dedup, normalize)
├── ml/               # 2 ML modules (predictor + buy score)
└── tasks/            # Background task definitions
```

### 5.2 Startup Lifecycle (`main.py`)

```
Application Start
       │
       ▼
  ┌──────────────────────┐
  │ Create database tables│  Base.metadata.create_all()
  │ (if not exist)        │  Includes all 13 model tables
  └──────┬───────────────┘
         ▼
  ┌──────────────────────┐
  │ Seed locality data    │  Load from data/bangalore_localities.json
  │ (if empty)            │  Insert 30 localities + aliases
  └──────┬───────────────┘
         ▼
  ┌──────────────────────┐
  │ Register middleware   │  CORS: allow localhost:3000
  └──────┬───────────────┘
         ▼
  ┌──────────────────────┐
  │ Mount 8 API routers   │  All under /api/v1 prefix
  └──────┬───────────────┘
         ▼
  Ready to serve requests (port 8000)
```

### 5.3 Configuration

Settings are managed via `pydantic-settings` with the following hierarchy:

1. **Default values** in `config.py` (SQLite paths, localhost CORS, etc.)
2. **`.env` file** overrides (loaded automatically)
3. **Environment variables** override both

Key defaults ensure the app runs without any configuration:
- `DATABASE_URL` → `sqlite+aiosqlite:///backend/realestate.db`
- `CORS_ORIGINS` → `["http://localhost:3000"]`
- `API_V1_PREFIX` → `/api/v1`

### 5.4 Database Layer

```python
# Async engine (for FastAPI request handlers)
async_engine = create_async_engine("sqlite+aiosqlite:///realestate.db")
AsyncSessionLocal = async_sessionmaker(bind=async_engine)

# Sync engine (for seed scripts, Alembic migrations)
sync_engine = create_engine("sqlite:///realestate.db")
SyncSessionLocal = sessionmaker(bind=sync_engine)
```

SQLite-specific optimizations:
- **WAL mode** enabled for concurrent read/write
- **Foreign keys** enforced via PRAGMA
- No connection pooling needed (single-file)

### 5.5 Error Handling

- FastAPI's built-in exception handlers for HTTP errors
- Pydantic validation for request/response schemas
- SQLAlchemy session rollback on exceptions
- Loguru for structured logging throughout the stack

---

## 6. Frontend Design

### 6.1 Architecture

The frontend is a **single-page application** built with Next.js 14 using the App Router. All pages use the `"use client"` directive for client-side rendering with React hooks.

### 6.2 Component Hierarchy

```
RootLayout (layout.tsx)
├── Sidebar (components/Sidebar.tsx)
│   ├── Nav: Dashboard
│   ├── Nav: Properties
│   ├── Nav: Zones
│   ├── Nav: Localities
│   ├── Nav: Predictions
│   ├── Nav: Recommendations
│   ├── Nav: Heatmap
│   └── Nav: Social Feeds
│
└── Page Content (app/*/page.tsx)
    ├── Dashboard       → Summary cards, zone stats, charts, alerts
    ├── Properties      → Filterable table with pagination
    ├── Zones           → 3-step drill-down (zones → localities → properties)
    ├── Localities      → Search + stats + comparison + infrastructure
    ├── Predictions     → ML forecasts with confidence intervals
    ├── Recommendations → Tabs: Top Deals, Undervalued, Overpriced, Emerging, Alerts
    ├── Heatmap         → Leaflet interactive map
    └── Social Feeds    → 4 tabs: Live Feed, Upload Chat, Channels, Analytics
```

### 6.3 API Client Layer (`lib/api.ts`)

All API communication is centralized in a single Axios client:

```typescript
const api = axios.create({
  baseURL: 'http://localhost:8000/api/v1',
  timeout: 30000,
});
```

Functions are grouped by domain:
- `fetchDashboardSummary()`, `fetchPriceTrends()`, `fetchHeatmapData()` — Dashboard
- `fetchProperties()`, `fetchPropertyDetail()` — Properties
- `fetchZones()`, `fetchZoneLocalities()`, `fetchZoneLocalityProperties()` — Zones
- `fetchLocalities()`, `fetchLocalityStats()`, `compareLocalities()` — Localities
- `fetchPredictions()`, `generateForecast()` — Predictions
- `fetchTopDeals()`, `fetchUndervalued()`, `fetchAlerts()` — Recommendations
- `fetchSocialListings()`, `uploadChatExport()`, `fetchSocialStats()` — Social
- Channel CRUD: `fetchChannels()`, `addChannel()`, `updateChannel()`, `deleteChannel()`

### 6.4 Styling

- **Tailwind CSS** with a custom dark slate theme (`bg-slate-900`, `bg-slate-800`, etc.)
- **Responsive design** with `grid` / `flex` layouts
- **Color coding** for zones (North=blue, South=green, East=yellow, West=purple)
- **Confidence badges** for social data (high=green, medium=yellow, low=red)

### 6.5 Third-Party Libraries

| Library | Purpose |
|---------|---------|
| `recharts` | Bar charts, line charts, area charts |
| `leaflet` + `react-leaflet` | Interactive geographic maps |
| `@headlessui/react` | Accessible dropdown menus, tabs, modals |
| `@heroicons/react` | Icon set for navigation and UI elements |
| `numeral` | Number formatting (₹ currency, abbreviations) |
| `date-fns` | Date formatting and manipulation |
| `clsx` | Conditional CSS class merging |

---

## 7. Database Schema

### 7.1 Entity-Relationship Overview

```
┌──────────────┐   1:N   ┌──────────────┐   1:N   ┌───────────────┐
│   Locality   │◄────────│   Property   │────────▶│ PriceHistory  │
│              │         │              │         │               │
│ canonical_   │         │ price        │         │ price         │
│ name         │         │ bhk_type     │         │ recorded_at   │
│ zone         │         │ zone         │         └───────────────┘
│ latitude     │         │ locality_id  │
│ longitude    │         │ fingerprint  │   1:N   ┌───────────────┐
│ infra_score  │         │ primary_     │────────▶│  RawListing   │
└──────┬───────┘         │ source       │         │               │
       │                 └──────┬───────┘         │ raw_data      │
       │                        │                 │ platform      │
       │ 1:N                    │ 1:N             └───────────────┘
       ▼                        ▼
┌──────────────┐    ┌──────────────────┐
│LocalityAlias │    │    BuyScore      │
│              │    │                  │
│ alias_name   │    │ total_score      │
└──────────────┘    │ is_undervalued   │
                    │ is_overpriced    │
       │ 1:N        └──────────────────┘
       ▼
┌──────────────┐
│ LocalityStat │
│              │
│ avg_price    │
│ total_       │
│ listings     │
└──────────────┘

┌──────────────┐   N:1   ┌──────────────┐
│PricePrediction│────────▶│ModelMetadata │
│              │         │              │
│ horizon_     │         │ model_type   │
│ months       │         │ mae, rmse    │
│ appreciation │         │ r2_score     │
└──────────────┘         └──────────────┘

┌──────────────────┐        ┌───────────────────┐
│  SocialListing   │        │SocialChannelConfig│
│                  │        │                   │
│ source_platform  │        │ platform          │
│ price            │        │ channel_name      │
│ confidence       │        │ is_active         │
│ raw_text         │        │ total_listings_   │
│ linked_property  │───?──▶ │ extracted         │
│ _id             │        └───────────────────┘
└──────────────────┘

┌──────────────┐        ┌──────────────┐
│  ScrapeLog   │        │ MarketAlert  │
│              │        │              │
│ platform     │        │ alert_type   │
│ status       │        │ severity     │
│ new_listings │        │ title        │
└──────────────┘        └──────────────┘
```

### 7.2 Table Details

#### Core Tables

**`properties`** — Central listing table (551 seeded records)

| Column | Type | Key |
|--------|------|-----|
| id | UUID (String 36) | PK |
| price | Float | |
| price_per_sqft | Float | |
| listing_type | Enum (sale/rent/resale) | Indexed |
| carpet_area_sqft | Float | |
| super_buildup_area_sqft | Float | |
| locality_id | UUID | FK → localities |
| zone | Enum (north/south/east/west/central) | Indexed |
| bhk_type | String (e.g., "2 BHK") | Indexed |
| property_type | Enum (apartment/villa/plot/...) | Indexed |
| furnishing | Enum | |
| possession_status | Enum | |
| rera_id | String | Indexed |
| rera_registered | Boolean | |
| listed_by | Enum (owner/broker/builder) | |
| primary_source | Enum (Platform) | Indexed |
| fingerprint | String (SHA-256) | Unique |
| is_active | Boolean | Indexed |
| created_at / updated_at | DateTime | |

**`localities`** — 30 canonical Bangalore localities

| Column | Type | Key |
|--------|------|-----|
| id | UUID | PK |
| canonical_name | String | Unique |
| zone | Enum | Not null |
| latitude / longitude | Float | |
| nearest_metro_station | String | |
| metro_distance_km | Float | |
| nearest_it_park | String | |
| infrastructure_score | Float (0-100) | |

**`locality_stats`** — Aggregated price analytics per locality

| Column | Type | Notes |
|--------|------|-------|
| avg_price_per_sqft | Float | |
| median_price_per_sqft | Float | |
| total_listings | Integer | |
| price_change_1m/3m/6m/1y_pct | Float | Trend indicators |
| stats_by_bhk | JSON | BHK-wise breakdown |

#### Social Tables

**`social_listings`** — 120 seeded social media posts

| Column | Type | Notes |
|--------|------|-------|
| source_platform | Enum (SocialSource) | telegram, whatsapp, facebook, etc. |
| raw_text | Text | Original post content |
| extracted_data | JSON | NLP-parsed structured data |
| confidence | Enum (high/medium/low) | Extraction quality score |
| is_spam | Boolean | Spam classifier flag |
| is_duplicate | Boolean | Intra-social dedup |
| linked_property_id | UUID | Optional FK to properties |

**`social_channel_configs`** — 20 monitored channel configs

| Column | Type | Notes |
|--------|------|-------|
| platform | Enum | Platform type |
| channel_name | String | Display name |
| is_active | Boolean | Whether actively monitored |
| total_messages_processed | Integer | Running count |
| config_data | JSON | Platform-specific config |

#### ML / Recommendation Tables

**`price_predictions`** — ML forecasts per locality

| Column | Type | Notes |
|--------|------|-------|
| locality_id | UUID | FK |
| horizon_months | Integer | 3, 6, or 12 |
| predicted_price_per_sqft | Float | Model output |
| confidence_lower / upper | Float | 95% CI bounds |
| metro_impact_score | Float | Feature importance |

**`buy_scores`** — Composite recommendation scores

| Column | Type | Notes |
|--------|------|-------|
| property_id | UUID | FK |
| total_score | Float (0-100) | Weighted composite |
| is_undervalued / is_overpriced | Boolean | Threshold flags |
| buy_timing | String | "buy_now", "wait_3m", etc. |
| score_breakdown | JSON | All sub-score details |

**`market_alerts`** — Event-driven notifications

| Column | Type | Notes |
|--------|------|-------|
| alert_type | String | price_drop, new_listing, trend_change |
| severity | String | info, warning, critical |
| title | String | Human-readable alert |

---

## 8. API Design

### 8.1 Design Principles

- **RESTful conventions** — Resources as nouns, HTTP methods as verbs.
- **Consistent response shapes** — All list endpoints return `{ items: [], total: N, page: N }`.
- **Pydantic validation** — Request/response schemas for type safety and auto-docs.
- **Prefix versioning** — All routes under `/api/v1/` for future backward compatibility.
- **CORS** — Configured for `localhost:3000` (frontend dev server).

### 8.2 Router Summary

| Router | Prefix | Endpoints | Responsibility |
|--------|--------|-----------|---------------|
| `properties` | `/properties` | 4 | CRUD, filtering, cross-platform comparison |
| `localities` | `/localities` | 6 | Search, stats, comparison, infrastructure |
| `predictions` | `/predictions` | 3 | ML forecasts, model management |
| `recommendations` | `/recommendations` | 5 | Buy scores, undervalued, alerts |
| `dashboard` | `/dashboard` | 7 | Summary, charts, heatmap, RERA |
| `scraping` | `/scraping` | 3 | Trigger, status, platform list |
| `zones` | `/zones` | 4 | Zone drill-down (zone → locality → property) |
| `social` | `/social` | 9 | Listings, upload, channels CRUD, analytics |

### 8.3 Pagination Pattern

All list endpoints follow a consistent pagination contract:

```
GET /api/v1/properties?page=1&page_size=20&sort_by=price&sort_order=desc

Response:
{
  "items": [...],
  "total": 551,
  "page": 1,
  "page_size": 20,
  "total_pages": 28
}
```

### 8.4 Filtering Pattern

Query parameters are used for filtering (example: properties):

```
GET /api/v1/properties?zone=south&bhk_type=2+BHK&min_price=5000000&max_price=15000000&rera_only=true&source=99acres
```

### 8.5 Zone Drill-Down Navigation (Key Feature)

The zone drill-down provides a 3-level navigation hierarchy:

```
Level 1: GET /api/v1/zones
         → Returns: 4 zone cards (N/S/E/W) with aggregate stats

Level 2: GET /api/v1/zones/{zone}/localities
         → Returns: Localities within zone + price stats + trend indicator

Level 3: GET /api/v1/zones/{zone}/localities/{name}/properties
         → Returns: Paginated property listings for that locality
         
Bonus:   GET /api/v1/zones/{zone}/localities/{name}/leaderboard
         → Returns: Top brokers/owners ranked by listing count
```

---

## 9. Scraping Engine

### 9.1 Architecture

```
┌─────────────────┐
│  BaseScraper     │  Abstract base class
│  (base_scraper)  │  - HTTP session management (httpx)
│                  │  - Rate limiting (configurable delay)
│                  │  - User-agent rotation (fake-useragent)
│                  │  - Retry with exponential backoff (tenacity)
│                  │  - Robots.txt compliance (optional)
└───────┬─────────┘
        │ Extends
        ▼
┌───────────────────────────────────────────────────────────┐
│  Platform Scrapers (13 modules)                           │
│                                                           │
│  Each implements:                                         │
│    • search(locality, bhk, price_range) → RawListing[]    │
│    • parse_listing(html/json) → dict                      │
│    • get_listing_detail(url) → dict                       │
│                                                           │
│  Platform-specific logic:                                 │
│    • CSS selectors / JSON paths for data extraction       │
│    • Pagination handling                                  │
│    • Anti-scraping countermeasures (delays, proxies)      │
└───────────────────────────────────────────────────────────┘
```

### 9.2 Supported Platforms

| Platform | Parser Type | Auth Required | Notes |
|----------|------------|---------------|-------|
| 99acres | HTML (BS4) | No | India's largest portal |
| Housing.com | JSON API | No | Modern API-friendly |
| NoBroker | JSON API | No | Direct owner listings |
| MagicBricks | HTML (BS4) | No | Extensive listing data |
| CommonFloor | HTML (BS4) | No | Merged with Housing |
| SquareYards | HTML (BS4) | No | International platform |
| PropTiger | JSON API | No | Part of Housing Group |
| Roofandfloor | HTML (BS4) | No | The Hindu Group |
| Sulekha | HTML (BS4) | No | Service marketplace |
| Quikr Homes | HTML (BS4) | No | Classifieds platform |
| Makaan | HTML (BS4) | No | Part of PropTiger Group |
| Nestaway | JSON API | No | Rental focused |
| RERA Karnataka | HTML (BS4) | No | Government regulatory portal |

### 9.3 Anti-Detection Strategy

- **Randomized delays** between requests (configurable min/max)
- **User-Agent rotation** via `fake-useragent`
- **Proxy support** (comma-separated list in config)
- **Robots.txt respect** (configurable flag)
- **Session reuse** with cookie persistence
- **Exponential backoff** on failures (via `tenacity`)

---

## 10. Social Media Crawling & NLP Pipeline

### 10.1 Social Crawler Architecture

Each social platform has a dedicated crawler module:

| Crawler | Technology | Approach |
|---------|-----------|----------|
| `telegram_crawler.py` | Telethon (MTProto) | Monitor groups/channels, extract messages in real-time |
| `whatsapp_crawler.py` | Chat export parser | Parse `.txt` exports; optional web automation |
| `facebook_crawler.py` | Playwright (headless) | Scroll-based extraction from Groups + Marketplace |
| `social_crawlers.py` | httpx + BS4 | Instagram, Twitter/X, Reddit, YouTube, OLX — unified module |

### 10.2 NLP Extraction Pipeline (`social_extractor.py`)

The NLP engine uses a **multi-pass regex pipeline** to extract structured data from unstructured social media text:

```
Raw Text: "3BHK flat in Whitefield for 85L, 1450 sqft, contact 98765xxxxx"
       │
       ▼
  Pass 1: Price Extraction
    • Patterns: ₹XX Cr, XX Lakh, XX L, XX lakhs, ₹XX,XX,XXX
    • Normalize to absolute value (1 Cr → 10000000)
    • Result: price = 8500000
       │
       ▼
  Pass 2: BHK Extraction
    • Patterns: 3BHK, 3 BHK, 3bhk, three bedroom
    • Result: bhk_type = "3 BHK"
       │
       ▼
  Pass 3: Area Extraction
    • Patterns: 1450 sqft, 1450 sq ft, 1,450 sft, 135 sq.m
    • Unit conversion (sqm → sqft, sqyd → sqft)
    • Result: area_sqft = 1450
       │
       ▼
  Pass 4: Locality Extraction
    • Fuzzy match against 30 canonical localities + aliases
    • Uses rapidfuzz for approximate string matching
    • Handles abbreviations (BTM → BTM Layout, HSR → HSR Layout)
    • Result: locality = "Whitefield", zone = "east"
       │
       ▼
  Pass 5: Contact Extraction
    • Indian phone: +91 XXXXX XXXXX, 98765XXXXX
    • Result: contact_phone = "98765XXXXX"
       │
       ▼
  Pass 6: Property Type Detection
    • Keywords: flat/apartment → apartment, villa → villa, plot → plot
    • Result: property_type = "apartment"
       │
       ▼
  Pass 7: Listed By Detection
    • Keywords: owner, dealer, broker, builder, direct
    • Result: listed_by = "owner" | "broker" | "builder"
       │
       ▼
  Confidence Scoring
    • Count extracted fields
    • High: price + BHK + locality + (area OR contact)
    • Medium: price + (BHK OR locality)
    • Low: anything else
    • Result: confidence = "high"
       │
       ▼
  Spam Detection
    • Check for spam keywords (loan, investment scheme, etc.)
    • Check for excessive caps, repeated characters
    • Result: is_spam = false
       │
       ▼
  Fingerprint Generation
    • SHA-256 of (locality + bhk + price + source)
    • Result: fingerprint = "a3f8c2..."
```

### 10.3 Chat Upload Flow

```
User uploads .txt file via POST /api/v1/social/upload-chat
       │
       ▼
  ┌────────────────────┐
  │ Detect Format       │  WhatsApp: "[DD/MM/YY, HH:MM] Name: message"
  │                     │  Telegram: exported chat format
  └──────┬─────────────┘
         ▼
  ┌────────────────────┐
  │ Split Messages      │  Parse individual messages from export
  └──────┬─────────────┘
         ▼
  ┌────────────────────┐
  │ Filter Property     │  Skip non-property messages (greetings, media, etc.)
  │ Messages            │  Use keyword heuristics (BHK, price, sqft, rent, sale)
  └──────┬─────────────┘
         ▼
  ┌────────────────────┐
  │ NLP Extract (each)  │  Run full extraction pipeline on each message
  └──────┬─────────────┘
         ▼
  ┌────────────────────┐
  │ Store Results       │  Insert as SocialListing records
  │                     │  source_platform = "chat_export"
  └────────────────────┘
         ▼
  Response: { total_messages: N, listings_extracted: M, ... }
```

---

## 11. Machine Learning Module

### 11.1 Price Prediction (`ml/predictor.py`)

**Algorithm:** XGBoost Regressor (with optional ensemble)

**Features:**
- Historical price per sqft (rolling averages)
- Price change momentum (1m, 3m, 6m)
- Infrastructure score
- Metro proximity
- IT park proximity
- Total active listings (supply indicator)
- BHK mix distribution
- Zone-level factors

**Output:**
- Predicted price per sqft at 3, 6, 12 month horizons
- 95% confidence interval (lower, upper bounds)
- Feature importance scores (metro_impact, it_corridor, infra_pipeline)

**Model Tracking:**
- Each trained model is stored in `model_metadata` with performance metrics (MAE, RMSE, MAPE, R²)
- Active model flag for serving predictions
- Hyperparameter storage for reproducibility

### 11.2 Buy Score (`ml/buy_score.py`)

**Composite Score Algorithm:**

```
total_score = Σ(weight_i × sub_score_i) / Σ(weight_i)

Sub-scores (each 0–100):
┌──────────────────────────────┬────────┐
│ Sub-Score                    │ Weight │
├──────────────────────────────┼────────┤
│ Price vs Market Average      │  0.20  │
│ Appreciation Forecast        │  0.15  │
│ Plot/Area Value              │  0.10  │
│ Amenity Quality              │  0.08  │
│ Cross-Platform Price Delta   │  0.12  │
│ RERA Compliance              │  0.10  │
│ Builder Reputation           │  0.08  │
│ Transit Proximity (Metro)    │  0.07  │
│ Infrastructure Score         │  0.10  │
└──────────────────────────────┴────────┘
```

**Classification Thresholds:**
- **Undervalued:** price < 85% of locality average price/sqft
- **Overpriced:** price > 120% of locality average price/sqft
- **Best Value:** Top 10% by total_score within zone
- **Emerging Locality:** Low current price + high predicted appreciation + upcoming metro/infra

---

## 12. Data Processing Pipeline

### 12.1 Pipeline Modules

| Module | File | Responsibility |
|--------|------|---------------|
| **Data Cleaner** | `data_cleaner.py` | Normalize types, fix units, handle missing values, parse dates |
| **Locality Normalizer** | `locality_normalizer.py` | Map raw locality strings → canonical names using fuzzy matching (rapidfuzz) |
| **Area Parser** | `area_parser.py` | Convert between sqft, sqyd, sqm, acres; differentiate carpet vs super built-up |
| **Deduplicator** | `deduplicator.py` | SHA-256 fingerprint from (locality + bhk + area + price); merge vs insert decisions |
| **Social Extractor** | `social_extractor.py` | Regex-based NLP for social media text (detailed in Section 10) |
| **Locality Seeder** | `seed.py` | Load `bangalore_localities.json` → insert Locality + LocalityAlias records |

### 12.2 Deduplication Strategy

```
Input: new listing from platform X

1. Compute fingerprint = SHA-256(normalize(locality) + bhk + round(area, -1) + round(price, -3))
2. Query: SELECT * FROM properties WHERE fingerprint = ?

   ├── Match found:
   │   ├── Same platform? → Update listing (price, date, etc.)
   │   └── Different platform? → Link as cross-platform duplicate
   │       └── Insert into raw_listings (preserve source data)
   │       └── Update property.last_seen_date
   │       └── Append to price_history (track price difference)
   │
   └── No match:
       └── Insert new Property + RawListing + PriceHistory records
```

---

## 13. Security Considerations

### 13.1 Current Implementation

| Aspect | Status | Notes |
|--------|--------|-------|
| **Authentication** | Not implemented | Single-user local dev tool |
| **CORS** | Restricted | Only `localhost:3000` allowed |
| **SQL Injection** | Protected | SQLAlchemy parameterized queries |
| **Input Validation** | Implemented | Pydantic schemas on all API inputs |
| **Rate Limiting** | Scraper-side only | Configurable delays for target sites |
| **Data Privacy** | Minimal PII | Contact phones stored from public posts |
| **File Upload** | Restricted | `.txt` files only, size limits |
| **HTTPS** | Not configured | Local dev uses HTTP |

### 13.2 Production Recommendations

For production deployment, add:

1. **Authentication** — JWT tokens or OAuth2 for API access
2. **HTTPS** — TLS termination via reverse proxy (Nginx/Caddy)
3. **Rate Limiting** — `slowapi` or nginx-level rate limiting
4. **Database** — Migrate to PostgreSQL for concurrency and scaling
5. **Secrets Management** — Use vault or environment injection (not `.env` files)
6. **RBAC** — Role-based access for admin vs read-only users
7. **Audit Logging** — Track who accessed what data and when
8. **PII Handling** — Encrypt or hash contact phone numbers

---

## 14. Deployment

### 14.1 Local Development (Current)

```bash
# Terminal 1 — Backend
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1   # Windows
pip install -r requirements.txt
python seed_demo_data.py       # Optional: load demo data
python seed_social_data.py     # Optional: load social demo data
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# Terminal 2 — Frontend
cd frontend
npm install
npm run dev
```

### 14.2 Production Deployment (Future)

```
                    ┌─────────────┐
                    │   Nginx     │  HTTPS termination + static files
                    │  (Reverse   │  
                    │   Proxy)    │
                    └──────┬──────┘
                           │
              ┌────────────┼────────────┐
              ▼                         ▼
     ┌────────────────┐      ┌──────────────────┐
     │  Next.js        │      │  FastAPI          │
     │  (Port 3000)    │      │  (Gunicorn +      │
     │  npm run start  │      │   Uvicorn workers) │
     └────────────────┘      │  Port 8000         │
                             └────────┬───────────┘
                                      │
                             ┌────────┴───────────┐
                             │  PostgreSQL         │
                             │  (replaces SQLite)  │
                             └────────────────────┘
```

**Recommended production stack:**
- **Gunicorn** with Uvicorn workers: `gunicorn app.main:app -w 4 -k uvicorn.workers.UvicornWorker`
- **PostgreSQL** for concurrent access and full-text search
- **Redis** + **Celery** for background scraping jobs
- **Docker Compose** for containerized deployment
- **Nginx** for TLS, static file serving, load balancing

---

## 15. Future Enhancements

| Priority | Enhancement | Description |
|----------|-------------|-------------|
| High | **User Authentication** | JWT-based auth with user profiles and saved searches |
| High | **PostgreSQL Migration** | Replace SQLite for production scalability |
| High | **Automated Scraping** | Celery periodic tasks for scheduled scraping |
| Medium | **Real-time Alerts** | WebSocket push notifications for price drops |
| Medium | **Advanced ML** | Prophet time-series, ensemble models, locality clustering |
| Medium | **Mobile App** | React Native companion app |
| Medium | **Image Analysis** | Extract property info from listing images (OCR) |
| Low | **Multi-City** | Extend beyond Bangalore (Mumbai, Delhi, Hyderabad) |
| Low | **Price Negotiation Tool** | Suggest negotiation range based on market data |
| Low | **Mortgage Calculator** | EMI calculation integrated with property pages |

---

## Appendix A: Enum Reference

### Property Enums

| Enum | Values |
|------|--------|
| `PropertyType` | apartment, villa, independent_house, plot, penthouse, row_house, studio, other |
| `FurnishingStatus` | unfurnished, semi_furnished, fully_furnished, unknown |
| `PossessionStatus` | ready_to_move, under_construction, upcoming, unknown |
| `ListingType` | sale, rent, resale |
| `ListedBy` | owner, broker, builder |
| `BangaloreZone` | north, south, east, west, central |
| `Platform` | 99acres, housing, nobroker, magicbricks, commonfloor, squareyards, proptiger, roofandfloor, sulekha, quikr, makaan, nestaway, rera_karnataka |

### Social Enums

| Enum | Values |
|------|--------|
| `SocialSource` | telegram, whatsapp, facebook_group, facebook_marketplace, instagram, twitter, reddit, youtube, olx, quikr_classifieds, chat_export, other |
| `DataConfidence` | high, medium, low |

---

## Appendix B: File Manifest

| File | Lines | Purpose |
|------|-------|---------|
| `backend/app/main.py` | ~75 | FastAPI app factory, lifespan, router registration |
| `backend/app/config.py` | ~50 | Pydantic settings with env support |
| `backend/app/database.py` | ~60 | SQLAlchemy async/sync engines, WAL mode |
| `backend/app/models/*.py` | ~350 | 13 ORM models, 9 enums |
| `backend/app/api/*.py` | ~800 | 8 routers, 41 endpoints, shared schemas |
| `backend/app/scrapers/*.py` | ~600 | 13 web scrapers + 5 social crawlers |
| `backend/app/pipeline/*.py` | ~400 | NLP extractor, cleaner, dedup, normalizer, seeder |
| `backend/app/ml/*.py` | ~200 | Predictor + buy score calculator |
| `backend/seed_demo_data.py` | ~300 | Demo property data seeder |
| `backend/seed_social_data.py` | ~200 | Demo social data seeder |
| `frontend/src/app/*/page.tsx` | ~2000 | 8 page components |
| `frontend/src/lib/api.ts` | ~250 | Axios API client |
| `frontend/src/components/Sidebar.tsx` | ~100 | Navigation sidebar |
