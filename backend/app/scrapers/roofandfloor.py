"""
roofandfloor.com (by The Hindu) scraper for Bangalore listings.
Popular in South Indian markets with locality-level pricing.
"""
from typing import Optional, List, Dict, Any
from bs4 import BeautifulSoup
from loguru import logger

from app.scrapers.base_scraper import BaseScraper
from app.models.property import Platform


class RoofAndFloorScraper(BaseScraper):
    PLATFORM = Platform.ROOFANDFLOOR
    BASE_URL = "https://www.roofandfloor.com"
    SEARCH_URL = "https://www.roofandfloor.com/property-in-bangalore"

    async def scrape_listings(self, max_pages: Optional[int] = None) -> List[Dict[str, Any]]:
        max_pages = max_pages or self.MAX_PAGES
        all_listings = []

        for page in range(1, max_pages + 1):
            try:
                url = f"{self.SEARCH_URL}?page={page}"
                html = await self.fetch_page(url)
                listings = self._parse_search_page(html)

                if not listings:
                    break

                all_listings.extend(listings)
                logger.info(f"[roofandfloor] Page {page}: {len(listings)} listings")

            except Exception as e:
                logger.error(f"[roofandfloor] Error on page {page}: {e}")
                self.scrape_log["errors"].append(f"Page {page}: {str(e)}")
                continue

        return all_listings

    def _parse_search_page(self, html: str) -> List[Dict]:
        soup = BeautifulSoup(html, "lxml")
        listings = []

        cards = soup.select('[class*="property-card"], [class*="listing-item"], .prop-card, article')

        for card in cards:
            try:
                listing = self.parse_listing(card)
                if listing:
                    listings.append(listing)
            except Exception:
                continue

        return listings

    def parse_listing(self, card) -> Optional[Dict[str, Any]]:
        data = {"source": "roofandfloor"}

        link = card.select_one("a[href]")
        if link:
            href = link.get("href", "")
            data["url"] = f"{self.BASE_URL}{href}" if href.startswith("/") else href

        price_el = card.select_one('[class*="price"], .prop-price')
        if price_el:
            data["price"] = price_el.get_text(strip=True)

        title_el = card.select_one('[class*="title"], h2, h3, .prop-name')
        if title_el:
            data["title"] = title_el.get_text(strip=True)

        bhk_el = card.select_one('[class*="config"], [class*="bhk"], .prop-config')
        if bhk_el:
            data["bhk_type"] = bhk_el.get_text(strip=True)

        area_el = card.select_one('[class*="area"], .prop-area')
        if area_el:
            data["super_buildup_area"] = area_el.get_text(strip=True)

        loc_el = card.select_one('[class*="locality"], [class*="location"], .prop-loc')
        if loc_el:
            data["locality"] = loc_el.get_text(strip=True)

        builder_el = card.select_one('[class*="builder"], .builder-name')
        if builder_el:
            data["builder_name"] = builder_el.get_text(strip=True)

        possession_el = card.select_one('[class*="possession"], .prop-status')
        if possession_el:
            data["possession_status"] = possession_el.get_text(strip=True)

        desc_el = card.select_one('[class*="description"], .prop-desc')
        if desc_el:
            data["description"] = desc_el.get_text(strip=True)

        # Price per sqft (roofandfloor often shows this)
        ppsf_el = card.select_one('[class*="rate"], [class*="per-sqft"]')
        if ppsf_el:
            data["price_per_sqft_text"] = ppsf_el.get_text(strip=True)

        return data if data.get("price") or data.get("title") else None
