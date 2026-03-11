"""
nestaway.com scraper for Bangalore rental data.
Useful for rental yield calculations and investment decisions.
"""
from typing import Optional, List, Dict, Any
from bs4 import BeautifulSoup
from loguru import logger

from app.scrapers.base_scraper import BaseScraper
from app.models.property import Platform


class NestawayScraper(BaseScraper):
    PLATFORM = Platform.NESTAWAY
    BASE_URL = "https://www.nestaway.com"
    SEARCH_URL = "https://www.nestaway.com/bangalore/house-for-rent"
    API_URL = "https://www.nestaway.com/api/v2/house/search"

    async def scrape_listings(self, max_pages: Optional[int] = None) -> List[Dict[str, Any]]:
        max_pages = max_pages or self.MAX_PAGES
        all_listings = []

        for page in range(1, max_pages + 1):
            try:
                # Try API first
                try:
                    params = {
                        "city": "bangalore",
                        "page": page,
                        "limit": self.LISTINGS_PER_PAGE,
                        "type": "rent",
                    }
                    data = await self.fetch_json(self.API_URL, params=params)
                    if data and "data" in data and data["data"]:
                        for item in data["data"]:
                            listing = self._parse_api_listing(item)
                            if listing:
                                all_listings.append(listing)
                        logger.info(f"[nestaway] Page {page}: {len(data['data'])} listings (API)")
                        continue
                except Exception:
                    pass

                # Fallback to HTML
                url = f"{self.SEARCH_URL}?page={page}"
                html = await self.fetch_page(url)
                listings = self._parse_search_page(html)

                if not listings:
                    break

                all_listings.extend(listings)
                logger.info(f"[nestaway] Page {page}: {len(listings)} listings")

            except Exception as e:
                logger.error(f"[nestaway] Error on page {page}: {e}")
                self.scrape_log["errors"].append(f"Page {page}: {str(e)}")
                continue

        return all_listings

    def _parse_api_listing(self, item: Dict) -> Optional[Dict]:
        data = {"source": "nestaway"}

        data["platform_listing_id"] = str(item.get("id", ""))
        data["url"] = f"{self.BASE_URL}/house/{item.get('id', '')}"
        data["price"] = item.get("rent") or item.get("price")
        data["listing_type"] = "rent"
        data["bhk_type"] = f"{item.get('bhk', '')}BHK" if item.get("bhk") else None
        data["property_type"] = item.get("houseType", "apartment").lower()
        data["locality"] = item.get("locality", "")
        data["address"] = item.get("address", "")
        data["latitude"] = item.get("lat")
        data["longitude"] = item.get("lng")
        data["furnishing"] = item.get("furnishing", "")
        data["amenities"] = item.get("amenities", [])
        data["super_buildup_area"] = item.get("buildUpArea")

        return data if data.get("price") else None

    def _parse_search_page(self, html: str) -> List[Dict]:
        soup = BeautifulSoup(html, "lxml")
        listings = []

        cards = soup.select('[class*="property-card"], [class*="listing-card"], .house-card')

        for card in cards:
            try:
                listing = self.parse_listing(card)
                if listing:
                    listings.append(listing)
            except Exception:
                continue

        return listings

    def parse_listing(self, card) -> Optional[Dict[str, Any]]:
        data = {"source": "nestaway", "listing_type": "rent"}

        link = card.select_one("a[href]")
        if link:
            href = link.get("href", "")
            data["url"] = href if href.startswith("http") else f"{self.BASE_URL}{href}"

        price_el = card.select_one('[class*="price"], [class*="rent"]')
        if price_el:
            data["price"] = price_el.get_text(strip=True)

        title_el = card.select_one('[class*="title"], h2, h3')
        if title_el:
            data["title"] = title_el.get_text(strip=True)

        bhk_el = card.select_one('[class*="bhk"], [class*="config"]')
        if bhk_el:
            data["bhk_type"] = bhk_el.get_text(strip=True)

        loc_el = card.select_one('[class*="locality"], [class*="location"]')
        if loc_el:
            data["locality"] = loc_el.get_text(strip=True)

        furnish_el = card.select_one('[class*="furnish"]')
        if furnish_el:
            data["furnishing"] = furnish_el.get_text(strip=True)

        area_el = card.select_one('[class*="area"]')
        if area_el:
            data["super_buildup_area"] = area_el.get_text(strip=True)

        return data if data.get("price") else None
