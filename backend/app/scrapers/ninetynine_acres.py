"""
99acres.com scraper for Bangalore property listings.
"""
from typing import Optional, List, Dict, Any
from bs4 import BeautifulSoup
from loguru import logger

from app.scrapers.base_scraper import BaseScraper
from app.models.property import Platform


class NinetyNineAcresScraper(BaseScraper):
    PLATFORM = Platform.NINETY_NINE_ACRES
    BASE_URL = "https://www.99acres.com"
    SEARCH_URL = "https://www.99acres.com/search/property/buy/bangalore-all"
    API_URL = "https://www.99acres.com/api/v1/search"

    async def scrape_listings(self, max_pages: Optional[int] = None) -> List[Dict[str, Any]]:
        max_pages = max_pages or self.MAX_PAGES
        all_listings = []

        for page in range(1, max_pages + 1):
            try:
                url = f"{self.SEARCH_URL}-?page={page}"
                html = await self.fetch_page(url)
                listings = self._parse_search_page(html)

                if not listings:
                    logger.info(f"[99acres] No more listings at page {page}")
                    break

                all_listings.extend(listings)
                logger.info(f"[99acres] Page {page}: {len(listings)} listings")

            except Exception as e:
                logger.error(f"[99acres] Error on page {page}: {e}")
                self.scrape_log["errors"].append(f"Page {page}: {str(e)}")
                continue

        return all_listings

    def _parse_search_page(self, html: str) -> List[Dict]:
        """Parse the search results page HTML."""
        soup = BeautifulSoup(html, "lxml")
        listings = []

        # 99acres uses tupleNew__* class pattern for listing cards
        cards = soup.select('[class*="tupleNew"], [class*="srpTuple"], .projectTuple')
        if not cards:
            cards = soup.select('[data-listing-id]')

        for card in cards:
            try:
                listing = self.parse_listing(card)
                if listing:
                    listings.append(listing)
            except Exception as e:
                logger.debug(f"[99acres] Failed to parse card: {e}")
                continue

        return listings

    def parse_listing(self, card) -> Optional[Dict[str, Any]]:
        """Parse a single 99acres listing card."""
        data = {"source": "99acres"}

        # Listing ID
        listing_id = card.get("data-listing-id") or card.get("id", "")
        data["platform_listing_id"] = listing_id

        # URL
        link = card.select_one("a[href*='/property/']") or card.select_one("a")
        if link:
            href = link.get("href", "")
            data["url"] = f"{self.BASE_URL}{href}" if href.startswith("/") else href

        # Price
        price_el = (
            card.select_one('[class*="price"], [class*="Price"]')
            or card.select_one('[class*="configurationCards__price"]')
        )
        if price_el:
            data["price"] = price_el.get_text(strip=True)

        # Title / Property type
        title_el = card.select_one('[class*="tupleNew__heading"], [class*="projectTuple__title"], h2, h3')
        if title_el:
            data["title"] = title_el.get_text(strip=True)

        # BHK
        bhk_el = card.select_one('[class*="configurationCards__bhk"], [class*="bhk"]')
        if bhk_el:
            data["bhk_type"] = bhk_el.get_text(strip=True)

        # Area
        area_el = card.select_one('[class*="area"], [class*="sqft"], [class*="configurationCards__area"]')
        if area_el:
            data["super_buildup_area"] = area_el.get_text(strip=True)

        # Location
        loc_el = card.select_one('[class*="tupleNew__location"], [class*="projectTuple__subHeading"], [class*="locality"]')
        if loc_el:
            data["locality"] = loc_el.get_text(strip=True)

        # Property type
        type_el = card.select_one('[class*="tupleNew__propertyType"], [class*="property_type"]')
        if type_el:
            data["property_type"] = type_el.get_text(strip=True)

        # Listing date
        date_el = card.select_one('[class*="tupleNew__postedOn"], [class*="postedOn"]')
        if date_el:
            data["listing_date"] = date_el.get_text(strip=True)

        # Floor
        floor_el = card.select_one('[class*="floor"]')
        if floor_el:
            data["floor_details"] = floor_el.get_text(strip=True)

        # Facing
        facing_el = card.select_one('[class*="facing"]')
        if facing_el:
            data["facing"] = facing_el.get_text(strip=True)

        # Furnishing
        furnish_el = card.select_one('[class*="furnish"]')
        if furnish_el:
            data["furnishing"] = furnish_el.get_text(strip=True)

        # Description
        desc_el = card.select_one('[class*="tupleNew__desc"], [class*="description"], p')
        if desc_el:
            data["description"] = desc_el.get_text(strip=True)

        # RERA
        rera_el = card.select_one('[class*="rera"]')
        if rera_el:
            data["rera_id"] = rera_el.get_text(strip=True)

        # Builder
        builder_el = card.select_one('[class*="builder"], [class*="developer"]')
        if builder_el:
            data["builder_name"] = builder_el.get_text(strip=True)

        return data if data.get("price") or data.get("title") else None
