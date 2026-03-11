"""
magicbricks.com scraper for Bangalore property listings.
"""
from typing import Optional, List, Dict, Any
from bs4 import BeautifulSoup
from loguru import logger

from app.scrapers.base_scraper import BaseScraper
from app.models.property import Platform


class MagicBricksScraper(BaseScraper):
    PLATFORM = Platform.MAGICBRICKS
    BASE_URL = "https://www.magicbricks.com"
    SEARCH_URL = "https://www.magicbricks.com/property-for-sale/residential-real-estate"
    API_URL = "https://www.magicbricks.com/mbsrp/propertySearch.html"

    async def scrape_listings(self, max_pages: Optional[int] = None) -> List[Dict[str, Any]]:
        max_pages = max_pages or self.MAX_PAGES
        all_listings = []

        for page in range(1, max_pages + 1):
            try:
                params = {
                    "editSearch": "Y",
                    "category": "S",
                    "propertyType": "10001,10002,10003,10017",
                    "city": "Bangalore",
                    "page": page,
                    "groupstart": (page - 1) * self.LISTINGS_PER_PAGE,
                    "offset": "0",
                    "maxOffset": "300",
                    "sortBy": "premiumRecent",
                }
                html = await self.fetch_page(self.SEARCH_URL, params=params)
                listings = self._parse_search_page(html)

                if not listings:
                    logger.info(f"[magicbricks] No more listings at page {page}")
                    break

                all_listings.extend(listings)
                logger.info(f"[magicbricks] Page {page}: {len(listings)} listings")

            except Exception as e:
                logger.error(f"[magicbricks] Error on page {page}: {e}")
                self.scrape_log["errors"].append(f"Page {page}: {str(e)}")
                continue

        return all_listings

    def _parse_search_page(self, html: str) -> List[Dict]:
        soup = BeautifulSoup(html, "lxml")
        listings = []

        cards = soup.select('[class*="mb-srp__card"], .SRCard, [data-id]')
        if not cards:
            cards = soup.select('[class*="property-card"], .srpCard')

        for card in cards:
            try:
                listing = self.parse_listing(card)
                if listing:
                    listings.append(listing)
            except Exception as e:
                logger.debug(f"[magicbricks] Failed to parse card: {e}")
                continue

        return listings

    def parse_listing(self, card) -> Optional[Dict[str, Any]]:
        data = {"source": "magicbricks"}

        # ID
        data["platform_listing_id"] = card.get("data-id", "") or card.get("id", "")

        # URL
        link = card.select_one("a[href*='propertyDetail']") or card.select_one("a[href]")
        if link:
            href = link.get("href", "")
            data["url"] = f"{self.BASE_URL}{href}" if href.startswith("/") else href

        # Price
        price_el = card.select_one('[class*="mb-srp__card__price"], [class*="price"], .price')
        if price_el:
            data["price"] = price_el.get_text(strip=True)

        # Title
        title_el = card.select_one('[class*="mb-srp__card__title"], h2, h3, .title')
        if title_el:
            data["title"] = title_el.get_text(strip=True)

        # BHK
        bhk_el = card.select_one('[class*="mb-srp__card__bhk"], [class*="bhk"]')
        if bhk_el:
            data["bhk_type"] = bhk_el.get_text(strip=True)

        # Super built-up area
        area_el = card.select_one('[class*="mb-srp__card__area"], [class*="area"], [class*="sqft"]')
        if area_el:
            data["super_buildup_area"] = area_el.get_text(strip=True)

        # Location
        loc_el = card.select_one('[class*="mb-srp__card__society"], [class*="locality"]')
        if loc_el:
            data["locality"] = loc_el.get_text(strip=True)

        # Floor details
        floor_el = card.select_one('[class*="floor"], [class*="mb-srp__card__floor"]')
        if floor_el:
            data["floor_details"] = floor_el.get_text(strip=True)

        # Furnishing
        furnish_el = card.select_one('[class*="furnish"]')
        if furnish_el:
            data["furnishing"] = furnish_el.get_text(strip=True)

        # Possession
        possession_el = card.select_one('[class*="possession"], [class*="status"]')
        if possession_el:
            data["possession_status"] = possession_el.get_text(strip=True)

        # Builder
        builder_el = card.select_one('[class*="developer"], [class*="builder"]')
        if builder_el:
            data["builder_name"] = builder_el.get_text(strip=True)

        # Description
        desc_el = card.select_one('[class*="mb-srp__card__desc"], .description')
        if desc_el:
            data["description"] = desc_el.get_text(strip=True)

        # RERA
        rera_el = card.select_one('[class*="rera"]')
        if rera_el:
            data["rera_id"] = rera_el.get_text(strip=True)

        # Facing
        facing_el = card.select_one('[class*="facing"]')
        if facing_el:
            data["facing"] = facing_el.get_text(strip=True)

        # Property type
        type_el = card.select_one('[class*="property-type"], [class*="propertyType"]')
        if type_el:
            data["property_type"] = type_el.get_text(strip=True)

        return data if data.get("price") or data.get("title") else None
