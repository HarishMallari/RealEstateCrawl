"""
quikr.com/homes scraper for Bangalore resale and rental listings.
Owner-posted property data.
"""
from typing import Optional, List, Dict, Any
from bs4 import BeautifulSoup
from loguru import logger

from app.scrapers.base_scraper import BaseScraper
from app.models.property import Platform


class QuikrScraper(BaseScraper):
    PLATFORM = Platform.QUIKR
    BASE_URL = "https://www.quikr.com"
    SEARCH_URL = "https://www.quikr.com/homes/property-for-sale-in-bangalore"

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
                logger.info(f"[quikr] Page {page}: {len(listings)} listings")

            except Exception as e:
                logger.error(f"[quikr] Error on page {page}: {e}")
                self.scrape_log["errors"].append(f"Page {page}: {str(e)}")
                continue

        return all_listings

    def _parse_search_page(self, html: str) -> List[Dict]:
        soup = BeautifulSoup(html, "lxml")
        listings = []

        cards = soup.select('[class*="srpCard"], [class*="listing-card"], .listitem, .property-card')

        for card in cards:
            try:
                listing = self.parse_listing(card)
                if listing:
                    listings.append(listing)
            except Exception:
                continue

        return listings

    def parse_listing(self, card) -> Optional[Dict[str, Any]]:
        data = {"source": "quikr"}

        link = card.select_one("a[href]")
        if link:
            href = link.get("href", "")
            data["url"] = href if href.startswith("http") else f"{self.BASE_URL}{href}"

        price_el = card.select_one('[class*="price"], .amt')
        if price_el:
            data["price"] = price_el.get_text(strip=True)

        title_el = card.select_one('[class*="heading"], h2, h3, .title')
        if title_el:
            data["title"] = title_el.get_text(strip=True)

        bhk_el = card.select_one('[class*="bhk"], [class*="bedroom"]')
        if bhk_el:
            data["bhk_type"] = bhk_el.get_text(strip=True)

        area_el = card.select_one('[class*="area"], [class*="sqft"]')
        if area_el:
            data["super_buildup_area"] = area_el.get_text(strip=True)

        loc_el = card.select_one('[class*="locality"], [class*="location"], .loc')
        if loc_el:
            data["locality"] = loc_el.get_text(strip=True)

        type_el = card.select_one('[class*="property-type"], [class*="type"]')
        if type_el:
            data["property_type"] = type_el.get_text(strip=True)

        desc_el = card.select_one('[class*="description"], .desc, p')
        if desc_el:
            data["description"] = desc_el.get_text(strip=True)

        date_el = card.select_one('[class*="posted"], [class*="date"]')
        if date_el:
            data["listing_date"] = date_el.get_text(strip=True)

        # Owner posted indicator
        owner_el = card.select_one('[class*="owner"], [class*="posted-by"]')
        if owner_el:
            data["posted_by"] = owner_el.get_text(strip=True)

        return data if data.get("price") or data.get("title") else None
