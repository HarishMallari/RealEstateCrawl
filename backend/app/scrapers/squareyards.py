"""
squareyards.com scraper for Bangalore property listings.
Extracts builder reputation, RERA details, and possession dates.
"""
from typing import Optional, List, Dict, Any
from bs4 import BeautifulSoup
from loguru import logger

from app.scrapers.base_scraper import BaseScraper
from app.models.property import Platform


class SquareYardsScraper(BaseScraper):
    PLATFORM = Platform.SQUAREYARDS
    BASE_URL = "https://www.squareyards.com"
    SEARCH_URL = "https://www.squareyards.com/bangalore-real-estate"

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
                logger.info(f"[squareyards] Page {page}: {len(listings)} listings")

            except Exception as e:
                logger.error(f"[squareyards] Error on page {page}: {e}")
                self.scrape_log["errors"].append(f"Page {page}: {str(e)}")
                continue

        return all_listings

    def _parse_search_page(self, html: str) -> List[Dict]:
        soup = BeautifulSoup(html, "lxml")
        listings = []

        cards = soup.select('[class*="project_card"], [class*="listing-card"], .property-card')

        for card in cards:
            try:
                listing = self.parse_listing(card)
                if listing:
                    listings.append(listing)
            except Exception as e:
                logger.debug(f"[squareyards] Failed to parse card: {e}")
                continue

        return listings

    def parse_listing(self, card) -> Optional[Dict[str, Any]]:
        data = {"source": "squareyards"}

        link = card.select_one("a[href]")
        if link:
            href = link.get("href", "")
            data["url"] = f"{self.BASE_URL}{href}" if href.startswith("/") else href

        price_el = card.select_one('[class*="price"], .project-price')
        if price_el:
            data["price"] = price_el.get_text(strip=True)

        title_el = card.select_one('[class*="name"], h2, h3, .project-name')
        if title_el:
            data["title"] = title_el.get_text(strip=True)
            data["project_name"] = data["title"]

        bhk_el = card.select_one('[class*="config"], [class*="bhk"]')
        if bhk_el:
            data["bhk_type"] = bhk_el.get_text(strip=True)

        area_el = card.select_one('[class*="area"], [class*="sqft"]')
        if area_el:
            data["super_buildup_area"] = area_el.get_text(strip=True)

        loc_el = card.select_one('[class*="locality"], [class*="location"]')
        if loc_el:
            data["locality"] = loc_el.get_text(strip=True)

        # Builder reputation
        builder_el = card.select_one('[class*="builder"], [class*="developer"]')
        if builder_el:
            data["builder_name"] = builder_el.get_text(strip=True)

        # RERA details
        rera_el = card.select_one('[class*="rera"]')
        if rera_el:
            data["rera_id"] = rera_el.get_text(strip=True)

        # Possession date
        possession_el = card.select_one('[class*="possession"], [class*="delivery"]')
        if possession_el:
            data["possession_status"] = possession_el.get_text(strip=True)

        # Price per sqft
        ppsf_el = card.select_one('[class*="price-per"], [class*="rate"]')
        if ppsf_el:
            data["price_per_sqft_text"] = ppsf_el.get_text(strip=True)

        desc_el = card.select_one('[class*="description"], [class*="desc"]')
        if desc_el:
            data["description"] = desc_el.get_text(strip=True)

        return data if data.get("price") or data.get("title") else None
