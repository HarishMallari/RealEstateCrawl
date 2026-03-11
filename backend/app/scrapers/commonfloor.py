"""
commonfloor.com scraper for Bangalore property listings.
Extracts project-level and resale listings with price trends.
"""
from typing import Optional, List, Dict, Any
from bs4 import BeautifulSoup
from loguru import logger

from app.scrapers.base_scraper import BaseScraper
from app.models.property import Platform


class CommonFloorScraper(BaseScraper):
    PLATFORM = Platform.COMMONFLOOR
    BASE_URL = "https://www.commonfloor.com"
    SEARCH_URL = "https://www.commonfloor.com/listing-search"

    async def scrape_listings(self, max_pages: Optional[int] = None) -> List[Dict[str, Any]]:
        max_pages = max_pages or self.MAX_PAGES
        all_listings = []

        for page in range(1, max_pages + 1):
            try:
                params = {
                    "search_intent": "buy",
                    "city": "Bangalore",
                    "page": page,
                    "property_location_filter[city][]": "Bangalore",
                    "property_type[]": "Apartment,Villa,Plot,Independent House",
                }
                html = await self.fetch_page(self.SEARCH_URL, params=params)
                listings = self._parse_search_page(html)

                if not listings:
                    break

                all_listings.extend(listings)
                logger.info(f"[commonfloor] Page {page}: {len(listings)} listings")

            except Exception as e:
                logger.error(f"[commonfloor] Error on page {page}: {e}")
                self.scrape_log["errors"].append(f"Page {page}: {str(e)}")
                continue

        return all_listings

    def _parse_search_page(self, html: str) -> List[Dict]:
        soup = BeautifulSoup(html, "lxml")
        listings = []

        cards = soup.select('.listing-card, .snb-card, [class*="PropertyCard"], [class*="listing"]')

        for card in cards:
            try:
                listing = self.parse_listing(card)
                if listing:
                    listings.append(listing)
            except Exception as e:
                logger.debug(f"[commonfloor] Failed to parse card: {e}")
                continue

        return listings

    def parse_listing(self, card) -> Optional[Dict[str, Any]]:
        data = {"source": "commonfloor"}

        link = card.select_one("a[href]")
        if link:
            href = link.get("href", "")
            data["url"] = f"{self.BASE_URL}{href}" if href.startswith("/") else href

        price_el = card.select_one('[class*="price"], .price-text')
        if price_el:
            data["price"] = price_el.get_text(strip=True)

        title_el = card.select_one('[class*="title"], h2, h3, .project-name')
        if title_el:
            data["title"] = title_el.get_text(strip=True)

        config_el = card.select_one('[class*="config"], .bhk-info')
        if config_el:
            data["bhk_type"] = config_el.get_text(strip=True)

        area_el = card.select_one('[class*="area"], .size-info')
        if area_el:
            data["super_buildup_area"] = area_el.get_text(strip=True)

        loc_el = card.select_one('[class*="locality"], [class*="location"], .loc-info')
        if loc_el:
            data["locality"] = loc_el.get_text(strip=True)

        builder_el = card.select_one('[class*="builder"], .developer-name')
        if builder_el:
            data["builder_name"] = builder_el.get_text(strip=True)

        project_el = card.select_one('[class*="project"], .society-name')
        if project_el:
            data["project_name"] = project_el.get_text(strip=True)

        # Society reviews / ratings
        rating_el = card.select_one('[class*="rating"], .society-rating')
        if rating_el:
            data["society_rating"] = rating_el.get_text(strip=True)

        possession_el = card.select_one('[class*="possession"], .status')
        if possession_el:
            data["possession_status"] = possession_el.get_text(strip=True)

        desc_el = card.select_one('[class*="description"], .desc')
        if desc_el:
            data["description"] = desc_el.get_text(strip=True)

        rera_el = card.select_one('[class*="rera"]')
        if rera_el:
            data["rera_id"] = rera_el.get_text(strip=True)

        return data if data.get("price") or data.get("title") else None
