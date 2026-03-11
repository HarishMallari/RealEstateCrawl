 # Real Estate Price Intelligence Platform — Bangalore

A full-stack web application that **scrapes, aggregates, analyzes, and predicts** residential property prices across 13 major real estate platforms and 8 social media channels, with a primary focus on **Bangalore (Bengaluru)** listings.

Built with **FastAPI** (Python) on the backend and **Next.js 14** on the frontend, using **SQLite** for zero-configuration local development.

---

## Table of Contents

- [Features](#features)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Getting Started (New Machine Setup)](#getting-started-new-machine-setup)
- [Running the Application](#running-the-application)
- [Seeding Demo Data](#seeding-demo-data)
- [Frontend Pages](#frontend-pages)
- [API Reference](#api-reference)
- [Platforms Scraped](#platforms-scraped)
- [Social Media Channels](#social-media-channels)
- [Environment Variables](#environment-variables)
- [Database](#database)
- [License](#license)

---

## Features

### Core Platform
- **Multi-Platform Aggregation** — Crawls 13 real estate portals and deduplicates listings by fingerprint.
- **Zone Drill-Down Navigation** — Browse properties by Bangalore zone (North / South / East / West) → Locality → Individual listings with leaderboard.
- **Price Predictions** — ML-powered forecasts (3 / 6 / 12 months) using XGBoost, with confidence intervals.
- **Buy Recommendations** — Composite Buy Score ranking, undervalued/overpriced detection, emerging locality suggestions, and real-time market alerts.
- **Interactive Heatmap** — Leaflet-based geographic price density map.
- **Dashboard Analytics** — Summary stats, price distribution, price trends, platform comparison, RERA compliance, and data freshness.
- **Locality Intelligence** — Fuzzy search, head-to-head comparison (up to 5 localities), infrastructure scoring (metro, IT parks, upcoming projects).

### Social Media Crawling (Feature 2)
- **NLP Extraction Pipeline** — Regex-based extraction of price, BHK, area, locality, contact info with confidence scoring (high / medium / low).
- **8 Social Crawlers** — Telegram, WhatsApp (chat export parser), Facebook (Groups + Marketplace), Instagram, Twitter/X, Reddit, YouTube, OLX/Quikr.
- **Chat Upload** — Upload `.txt` WhatsApp/Telegram chat exports for automatic property extraction.
- **Channel Management** — CRUD for monitored social channels, per-platform configs.
- **Social Analytics** — Breakdown by platform, confidence level, top localities, spam/duplicate detection.

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| **Frontend** | Next.js 14 (App Router) · React 18 · TypeScript · Tailwind CSS |
| **Charts** | Recharts |
| **Maps** | Leaflet + React-Leaflet |
| **UI Components** | Headless UI · Heroicons |
| **Backend API** | Python 3.11+ · FastAPI · Pydantic v2 |
| **Database** | SQLite (aiosqlite) — zero config, file-based |
| **ORM** | SQLAlchemy 2.0 (async) |
| **ML / Data** | scikit-learn · XGBoost · pandas · NumPy · SciPy |
| **Scraping** | BeautifulSoup4 · httpx · lxml · fake-useragent |
| **NLP Pipeline** | Regex extraction · rapidfuzz (fuzzy matching) |
| **Logging** | Loguru |
| **HTTP Client** | Axios (frontend) · httpx (backend) |

---

## Project Structure

```
RealEstateCrawl/
├── README.md
├── SOFTWARE_DESIGN.md            # Software Design Document
├── .env.example                  # Environment variable template
├── .gitignore
├── data/
│   └── bangalore_localities.json # Seed data for 30 Bangalore localities
│
├── backend/
│   ├── requirements.txt          # Python dependencies
│   ├── realestate.db             # SQLite database (auto-created)
│   ├── seed_demo_data.py         # Seed 551 properties + analytics data
│   ├── seed_social_data.py       # Seed 120 social listings + 20 channels
│   └── app/
│       ├── main.py               # FastAPI entry point + lifespan
│       ├── config.py             # Pydantic settings (env-aware)
│       ├── database.py           # SQLAlchemy async + sync engines
│       ├── models/               # 13 SQLAlchemy ORM models
│       │   ├── property.py       # Property, RawListing, PriceHistory + enums
│       │   ├── locality.py       # Locality, LocalityAlias, LocalityStat
│       │   ├── social.py         # SocialListing, SocialChannelConfig + enums
│       │   ├── recommendation.py # BuyScore, MarketAlert
│       │   ├── prediction.py     # PricePrediction, ModelMetadata
│       │   └── scrape_log.py     # ScrapeLog
│       ├── api/                  # 8 FastAPI routers (38 endpoints total)
│       │   ├── properties.py     # CRUD + cross-platform comparison
│       │   ├── localities.py     # Search, compare, infrastructure
│       │   ├── predictions.py    # ML forecasts + model listing
│       │   ├── recommendations.py# Top deals, undervalued, alerts
│       │   ├── dashboard.py      # Summary, trends, heatmap, RERA
│       │   ├── scraping.py       # Trigger + status + platforms
│       │   ├── zones.py          # Zone drill-down navigation
│       │   ├── social.py         # Social listings, upload, channels
│       │   └── schemas.py        # Shared Pydantic schemas
│       ├── scrapers/             # 13 platform scrapers + 5 social crawlers
│       │   ├── base_scraper.py
│       │   ├── ninetynine_acres.py
│       │   ├── housing.py
│       │   ├── nobroker.py
│       │   ├── magicbricks.py
│       │   ├── commonfloor.py
│       │   ├── squareyards.py
│       │   ├── proptiger.py
│       │   ├── roofandfloor.py
│       │   ├── sulekha.py
│       │   ├── quikr.py
│       │   ├── makaan.py
│       │   ├── nestaway.py
│       │   ├── rera_karnataka.py
│       │   ├── telegram_crawler.py
│       │   ├── whatsapp_crawler.py
│       │   ├── facebook_crawler.py
│       │   └── social_crawlers.py  # Instagram, Twitter, Reddit, YouTube, OLX
│       ├── pipeline/             # Data processing pipeline
│       │   ├── social_extractor.py  # NLP extraction engine
│       │   ├── data_cleaner.py
│       │   ├── deduplicator.py
│       │   ├── locality_normalizer.py
│       │   ├── area_parser.py
│       │   └── seed.py           # Locality seeding
│       ├── ml/                   # Machine Learning
│       │   ├── predictor.py
│       │   └── buy_score.py
│       └── tasks/                # Background task definitions
│           ├── celery_app.py
│           ├── scrape_tasks.py
│           └── analytics_tasks.py
│
└── frontend/
    ├── package.json
    ├── next.config.js
    ├── tailwind.config.js
    ├── postcss.config.js
    ├── tsconfig.json
    └── src/
        ├── lib/
        │   ├── api.ts            # Axios API client (all endpoints)
        │   └── format.ts         # Formatting utilities
        ├── components/
        │   └── Sidebar.tsx       # Navigation sidebar (8 items)
        └── app/
            ├── layout.tsx        # Root layout with sidebar
            ├── globals.css       # Tailwind + dark theme styles
            ├── page.tsx          # Dashboard (home)
            ├── properties/page.tsx
            ├── zones/page.tsx
            ├── localities/page.tsx
            ├── predictions/page.tsx
            ├── recommendations/page.tsx
            ├── heatmap/page.tsx
            └── social/page.tsx   # 4-tab: Live Feed, Upload, Channels, Analytics
```

---

## Prerequisites

Before running the project, ensure you have the following installed:

| Software | Version | Download |
|----------|---------|----------|
| **Python** | 3.11 or higher | https://www.python.org/downloads/ |
| **Node.js** | 18.x or higher | https://nodejs.org/ |
| **Git** | any recent version | https://git-scm.com/ |

> **Note:** No Docker, PostgreSQL, Redis, or any external services are required. The application uses SQLite which is built into Python.

---

## Getting Started (New Machine Setup)

### 1. Clone the Repository

```bash
git clone <your-repo-url> RealEstateCrawl
cd RealEstateCrawl
```

### 2. Backend Setup

```bash
# Navigate to backend
cd backend

# Create a virtual environment
python -m venv venv

# Activate the virtual environment
# On Windows (PowerShell):
.\venv\Scripts\Activate.ps1
# On Windows (CMD):
.\venv\Scripts\activate.bat
# On macOS/Linux:
source venv/bin/activate

# Install Python dependencies
pip install -r requirements.txt
```

### 3. Frontend Setup

```bash
# Open a new terminal, navigate to frontend
cd frontend

# Install Node.js dependencies
npm install
```

### 4. Environment Variables (Optional)

Copy the example env file if you want to customize settings:

```bash
# From the project root
cp .env.example .env
```

The application works out of the box with default settings (SQLite database, localhost CORS). Edit `.env` only if you need to change ports, enable proxies, etc.

---

## Seeding Demo Data

The project includes seed scripts to populate the database with realistic demo data for testing and development.

```bash
# From the backend/ directory (with venv activated)

# Seed 551 properties + locality stats + buy scores + market alerts + scrape logs
python seed_demo_data.py

# Seed 120 social listings + 20 channel configs
python seed_social_data.py
```

**What gets seeded:**

| Data | Count |
|------|-------|
| Properties | 551 (307 broker, 154 owner, 90 builder) |
| Localities | 30 (across North, South, East, West zones) |
| Locality Stats | 30 |
| Buy Scores | Per property |
| Market Alerts | Multiple (price drops, trend changes, new listings) |
| Scrape Logs | Per platform |
| Social Listings | 120 (Telegram 35, WhatsApp 25, Facebook 20, Reddit 10, Twitter 8, Instagram 8, YouTube 7, OLX 7) |
| Social Channel Configs | 20 |

> **Note:** The database file (`backend/realestate.db`) is auto-created on first backend startup. Tables are created automatically via SQLAlchemy. Locality data is also auto-seeded from `data/bangalore_localities.json` on startup.

---

## Running the Application

You need **two terminal windows** — one for the backend and one for the frontend.

### Terminal 1 — Backend (FastAPI)

```bash
cd backend

# Activate virtual environment
# Windows PowerShell:
.\venv\Scripts\Activate.ps1
# macOS/Linux:
source venv/bin/activate

# Start the server
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

The backend will be available at:
- **API:** http://localhost:8000/api/v1
- **Swagger UI:** http://localhost:8000/docs
- **Health Check:** http://localhost:8000/health

### Terminal 2 — Frontend (Next.js)

```bash
cd frontend
npm run dev
```

The frontend will be available at:
- **Dashboard:** http://localhost:3000

---

## Frontend Pages

| # | Page | URL | Description |
|---|------|-----|-------------|
| 1 | **Dashboard** | `/` | Summary cards, zone stats, top localities, recent alerts, price trends |
| 2 | **Properties** | `/properties` | Filterable/sortable table — zone, locality, BHK, price, RERA, source |
| 3 | **Zones** | `/zones` | 4-zone cards → locality list → property drill-down with leaderboard |
| 4 | **Localities** | `/localities` | Locality search, stats, comparison, infrastructure details |
| 5 | **Predictions** | `/predictions` | ML forecasts with confidence intervals, model performance |
| 6 | **Recommendations** | `/recommendations` | Top deals, undervalued, overpriced, emerging localities, alerts |
| 7 | **Heatmap** | `/heatmap` | Interactive Leaflet map with price-density markers |
| 8 | **Social Feeds** | `/social` | 4 tabs: Live Feed, Upload Chat, Channels, Analytics |

---

## API Reference

**Base URL:** `http://localhost:8000/api/v1`

### Properties (`/properties`) — 4 endpoints
| Method | Path | Description |
|--------|------|-------------|
| GET | `/properties` | List/filter properties (pagination, sort, zone, locality, BHK, price, RERA) |
| GET | `/properties/{id}` | Get property detail |
| GET | `/properties/{id}/price-history` | Price history over time |
| GET | `/properties/{id}/cross-platform` | Cross-platform price comparison |

### Localities (`/localities`) — 6 endpoints
| Method | Path | Description |
|--------|------|-------------|
| GET | `/localities` | List all localities (optional zone/search filter) |
| GET | `/localities/search` | Fuzzy locality search |
| GET | `/localities/normalize` | Normalize name to canonical form |
| GET | `/localities/stats` | Aggregated price statistics |
| POST | `/localities/compare` | Compare up to 5 localities side-by-side |
| GET | `/localities/{name}/infrastructure` | Metro, IT parks, upcoming projects |

### Predictions (`/predictions`) — 3 endpoints
| Method | Path | Description |
|--------|------|-------------|
| GET | `/predictions` | List predictions (locality/horizon filter) |
| POST | `/predictions/forecast` | Generate on-demand price forecast |
| GET | `/predictions/models` | List trained ML models + metrics |

### Recommendations (`/recommendations`) — 5 endpoints
| Method | Path | Description |
|--------|------|-------------|
| GET | `/recommendations/top-deals` | Properties ranked by Buy Score |
| GET | `/recommendations/undervalued` | Below-market properties |
| GET | `/recommendations/overpriced` | Above-market properties |
| GET | `/recommendations/emerging-localities` | High-appreciation potential localities |
| GET | `/recommendations/alerts` | Market alerts (price drops, trends) |

### Dashboard (`/dashboard`) — 7 endpoints
| Method | Path | Description |
|--------|------|-------------|
| GET | `/dashboard/summary` | High-level stats, zone breakdown, top localities |
| GET | `/dashboard/price-distribution` | Price histogram (per locality or zone) |
| GET | `/dashboard/price-trends` | Price trend over time (weekly/monthly) |
| GET | `/dashboard/heatmap` | Geographic heatmap data (lat/lng + prices) |
| GET | `/dashboard/platform-comparison` | Average prices across platforms |
| GET | `/dashboard/rera-compliance` | RERA compliance stats by zone |
| GET | `/dashboard/data-freshness` | Last scraped time per platform |

### Scraping (`/scraping`) — 3 endpoints
| Method | Path | Description |
|--------|------|-------------|
| POST | `/scraping/trigger` | Trigger scraping run (specify platforms or all) |
| GET | `/scraping/status` | Recent scraping run statuses |
| GET | `/scraping/platforms` | List all supported platforms |

### Zones (`/zones`) — 4 endpoints
| Method | Path | Description |
|--------|------|-------------|
| GET | `/zones` | All 4 zones with summary stats |
| GET | `/zones/{zone}/localities` | Localities within a zone |
| GET | `/zones/{zone}/localities/{name}/properties` | Properties in a zone → locality |
| GET | `/zones/{zone}/localities/{name}/leaderboard` | Top brokers/owners in locality |

### Social Feeds (`/social`) — 9 endpoints
| Method | Path | Description |
|--------|------|-------------|
| GET | `/social/listings` | List/filter social listings |
| GET | `/social/listings/{id}` | Social listing detail |
| POST | `/social/upload-chat` | Upload chat export (.txt) for extraction |
| GET | `/social/stats` | Social feed analytics |
| GET | `/social/channels` | List monitored channels |
| POST | `/social/channels` | Add new channel |
| PATCH | `/social/channels/{id}` | Update channel config |
| DELETE | `/social/channels/{id}` | Remove channel |
| GET | `/social/platforms` | List supported social platforms |

> **Total: 41 endpoints.** Full interactive documentation at http://localhost:8000/docs (Swagger UI).

---

## Platforms Scraped

### Real Estate Portals (13)

| # | Platform | Scraper File |
|---|----------|-------------|
| 1 | 99acres.com | `ninetynine_acres.py` |
| 2 | housing.com | `housing.py` |
| 3 | nobroker.com | `nobroker.py` |
| 4 | magicbricks.com | `magicbricks.py` |
| 5 | commonfloor.com | `commonfloor.py` |
| 6 | squareyards.com | `squareyards.py` |
| 7 | proptiger.com | `proptiger.py` |
| 8 | roofandfloor.com | `roofandfloor.py` |
| 9 | sulekha.com/properties | `sulekha.py` |
| 10 | quikr.com/homes | `quikr.py` |
| 11 | makaan.com | `makaan.py` |
| 12 | nestaway.com | `nestaway.py` |
| 13 | RERA Karnataka Portal | `rera_karnataka.py` |

### Social Media Channels (8)

| # | Platform | Crawler | Notes |
|---|----------|---------|-------|
| 1 | Telegram | `telegram_crawler.py` | Telethon-based, monitors groups/channels |
| 2 | WhatsApp | `whatsapp_crawler.py` | Chat export parser + web automation |
| 3 | Facebook | `facebook_crawler.py` | Groups + Marketplace (Playwright) |
| 4 | Instagram | `social_crawlers.py` | Post/story/bio extraction |
| 5 | Twitter / X | `social_crawlers.py` | Tweet search + thread parsing |
| 6 | Reddit | `social_crawlers.py` | Subreddit monitoring (r/bangalore etc.) |
| 7 | YouTube | `social_crawlers.py` | Video descriptions + comments |
| 8 | OLX / Quikr | `social_crawlers.py` | Classified listing extraction |

---

## Environment Variables

The application ships with sensible defaults and **works without any `.env` file**. Create a `.env` in the project root only to override:

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `sqlite+aiosqlite:///backend/realestate.db` | Async DB connection string |
| `SYNC_DATABASE_URL` | `sqlite:///backend/realestate.db` | Sync DB connection string |
| `DEBUG` | `True` | Enable debug logging |
| `REDIS_URL` | _(empty)_ | Redis URL (optional, for Celery) |
| `CELERY_BROKER_URL` | _(empty)_ | Celery broker (optional) |
| `SCRAPE_DELAY_MIN` | `2.0` | Min delay between scrape requests (sec) |
| `SCRAPE_DELAY_MAX` | `5.0` | Max delay between scrape requests (sec) |
| `MAX_CONCURRENT_SCRAPERS` | `3` | Concurrent scraper limit |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | Backend URL (used by frontend) |
| `MAPBOX_ACCESS_TOKEN` | _(empty)_ | Optional Mapbox token for premium tiles |

---

## Database

The project uses **SQLite** for zero-configuration local development. The database file is created automatically at `backend/realestate.db` on first startup.

### Key Models (13 total)

| Model | Table | Description |
|-------|-------|-------------|
| `Property` | `properties` | Core listing data (price, BHK, area, zone, RERA, etc.) |
| `RawListing` | `raw_listings` | Raw scraped data before processing |
| `PriceHistory` | `price_history` | Historical price records per property |
| `Locality` | `localities` | Canonical Bangalore localities |
| `LocalityAlias` | `locality_aliases` | Alternative names for fuzzy matching |
| `LocalityStat` | `locality_stats` | Aggregated price statistics per locality |
| `SocialListing` | `social_listings` | Parsed social media property posts |
| `SocialChannelConfig` | `social_channel_configs` | Monitored social channel configs |
| `BuyScore` | `buy_scores` | Composite buy recommendation scores |
| `MarketAlert` | `market_alerts` | Price drop / trend change notifications |
| `PricePrediction` | `price_predictions` | ML price forecasts |
| `ModelMetadata` | `model_metadata` | ML model performance tracking |
| `ScrapeLog` | `scrape_logs` | Scraping run history and stats |

---

## Quick Reference — Full Setup (Copy/Paste)

```bash
# Clone
git clone <your-repo-url> RealEstateCrawl
cd RealEstateCrawl

# Backend
cd backend
python -m venv venv
# Windows: .\venv\Scripts\Activate.ps1
# Linux/Mac: source venv/bin/activate
pip install -r requirements.txt
python seed_demo_data.py
python seed_social_data.py
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# Frontend (new terminal)
cd frontend
npm install
npm run dev
```

Then open http://localhost:3000 in your browser.

---

## License

This project is for educational and research purposes.
