"""
sulekha.com/properties scraper for Bangalore property classifieds.
Includes independent houses and plots.
"""
from typing import Optional, List, Dict, Any
from bs4 import BeautifulSoup
from loguru import logger

from app.scrapers.base_scraper import BaseScraper
from app.models.property import Platform


class SulekhaScraper(BaseScraper):
    PLATFORM = Platform.SULEKHA
    BASE_URL = "https://property.sulekha.com"
    SEARCH_URL = "https://property.sulekha.com/properties-for-sale/bangalore"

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
                logger.info(f"[sulekha] Page {page}: {len(listings)} listings")

            except Exception as e:
                logger.error(f"[sulekha] Error on page {page}: {e}")
                self.scrape_log["errors"].append(f"Page {page}: {str(e)}")
                continue

        return all_listings

    def _parse_search_page(self, html: str) -> List[Dict]:
        soup = BeautifulSoup(html, "lxml")
        listings = []

        cards = soup.select('[class*="listing"], [class*="property-card"], .classifiedCard, .propCard')

        for card in cards:
            try:
                listing = self.parse_listing(card)
                if listing:
                    listings.append(listing)
            except Exception:
                continue

        return listings

    def parse_listing(self, card) -> Optional[Dict[str, Any]]:
        data = {"source": "sulekha"}

        link = card.select_one("a[href]")
        if link:
            href = link.get("href", "")
            data["url"] = href if href.startswith("http") else f"{self.BASE_URL}{href}"

        price_el = card.select_one('[class*="price"], .property-price')
        if price_el:
            data["price"] = price_el.get_text(strip=True)

        title_el = card.select_one('[class*="title"], h2, h3, .property-name')
        if title_el:
            data["title"] = title_el.get_text(strip=True)

        # Sulekha often has property type in title
        type_el = card.select_one('[class*="property-type"], [class*="type"]')
        if type_el:
            data["property_type"] = type_el.get_text(strip=True)

        bhk_el = card.select_one('[class*="bhk"], [class*="bedroom"]')
        if bhk_el:
            data["bhk_type"] = bhk_el.get_text(strip=True)

        area_el = card.select_one('[class*="area"], [class*="sqft"]')
        if area_el:
            data["plot_size"] = area_el.get_text(strip=True)

        loc_el = card.select_one('[class*="locality"], [class*="location"]')
        if loc_el:
            data["locality"] = loc_el.get_text(strip=True)

        desc_el = card.select_one('[class*="description"], [class*="desc"], p')
        if desc_el:
            data["description"] = desc_el.get_text(strip=True)

        # Posted date
        date_el = card.select_one('[class*="posted"], [class*="date"]')
        if date_el:
            data["listing_date"] = date_el.get_text(strip=True)

        return data if data.get("price") or data.get("title") else None
