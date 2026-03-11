"""
makaan.com scraper for Bangalore listings.
Extracts locality insights, price trends, and nearby infrastructure.
"""
from typing import Optional, List, Dict, Any
from bs4 import BeautifulSoup
from loguru import logger

from app.scrapers.base_scraper import BaseScraper
from app.models.property import Platform


class MakaanScraper(BaseScraper):
    PLATFORM = Platform.MAKAAN
    BASE_URL = "https://www.makaan.com"
    SEARCH_URL = "https://www.makaan.com/bangalore-residential-property/buy-property-in-bangalore-city"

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
                logger.info(f"[makaan] Page {page}: {len(listings)} listings")

            except Exception as e:
                logger.error(f"[makaan] Error on page {page}: {e}")
                self.scrape_log["errors"].append(f"Page {page}: {str(e)}")
                continue

        return all_listings

    def _parse_search_page(self, html: str) -> List[Dict]:
        soup = BeautifulSoup(html, "lxml")
        listings = []

        cards = soup.select('[class*="listing-card"], [class*="srp-card"], .listingCard, [data-listing-id]')

        for card in cards:
            try:
                listing = self.parse_listing(card)
                if listing:
                    listings.append(listing)
            except Exception:
                continue

        return listings

    def parse_listing(self, card) -> Optional[Dict[str, Any]]:
        data = {"source": "makaan"}

        data["platform_listing_id"] = card.get("data-listing-id", "")

        link = card.select_one("a[href]")
        if link:
            href = link.get("href", "")
            data["url"] = href if href.startswith("http") else f"{self.BASE_URL}{href}"

        price_el = card.select_one('[class*="price"], .val')
        if price_el:
            data["price"] = price_el.get_text(strip=True)

        title_el = card.select_one('[class*="title"], h2, h3, .name')
        if title_el:
            data["title"] = title_el.get_text(strip=True)

        bhk_el = card.select_one('[class*="bhk"], [class*="config"]')
        if bhk_el:
            data["bhk_type"] = bhk_el.get_text(strip=True)

        area_el = card.select_one('[class*="area"], [class*="size"]')
        if area_el:
            data["super_buildup_area"] = area_el.get_text(strip=True)

        loc_el = card.select_one('[class*="locality"], [class*="location"], .locName')
        if loc_el:
            data["locality"] = loc_el.get_text(strip=True)

        builder_el = card.select_one('[class*="builder"], [class*="seller-name"]')
        if builder_el:
            data["builder_name"] = builder_el.get_text(strip=True)

        possession_el = card.select_one('[class*="possession"]')
        if possession_el:
            data["possession_status"] = possession_el.get_text(strip=True)

        rera_el = card.select_one('[class*="rera"]')
        if rera_el:
            data["rera_id"] = rera_el.get_text(strip=True)

        furnish_el = card.select_one('[class*="furnish"]')
        if furnish_el:
            data["furnishing"] = furnish_el.get_text(strip=True)

        # Nearby infrastructure
        infra_els = card.select('[class*="nearby"], [class*="landmark"]')
        if infra_els:
            data["nearby_landmarks"] = {
                "items": [el.get_text(strip=True) for el in infra_els]
            }

        # Price trend indicator
        trend_el = card.select_one('[class*="trend"], [class*="growth"]')
        if trend_el:
            data["price_trend"] = trend_el.get_text(strip=True)

        desc_el = card.select_one('[class*="description"], .desc')
        if desc_el:
            data["description"] = desc_el.get_text(strip=True)

        return data if data.get("price") or data.get("title") else None
