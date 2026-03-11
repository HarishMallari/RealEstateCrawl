"""
housing.com scraper for Bangalore property listings.
Uses housing.com's internal API for structured data.
"""
from typing import Optional, List, Dict, Any
from bs4 import BeautifulSoup
from loguru import logger

from app.scrapers.base_scraper import BaseScraper
from app.models.property import Platform


class HousingScraper(BaseScraper):
    PLATFORM = Platform.HOUSING
    BASE_URL = "https://housing.com"
    API_URL = "https://mightyzeus.housing.com/api/gql"
    SEARCH_URL = "https://housing.com/in/buy/search?f=eyJiYXNlIjpbeyJ0eXBlIjoiQ0lUWSIsInZhbHVlIjoiYmVuZ2FsdXJ1In1dfQ=="

    async def scrape_listings(self, max_pages: Optional[int] = None) -> List[Dict[str, Any]]:
        max_pages = max_pages or self.MAX_PAGES
        all_listings = []

        for page in range(1, max_pages + 1):
            try:
                # Housing.com uses a GraphQL-like API
                params = {
                    "city": "bengaluru",
                    "type": "buy",
                    "page": page,
                    "limit": self.LISTINGS_PER_PAGE,
                }
                url = f"{self.BASE_URL}/in/buy/real-estate-bengaluru?page={page}"
                html = await self.fetch_page(url)
                listings = self._parse_search_page(html)

                if not listings:
                    logger.info(f"[housing] No more listings at page {page}")
                    break

                all_listings.extend(listings)
                logger.info(f"[housing] Page {page}: {len(listings)} listings")

            except Exception as e:
                logger.error(f"[housing] Error on page {page}: {e}")
                self.scrape_log["errors"].append(f"Page {page}: {str(e)}")
                continue

        return all_listings

    def _parse_search_page(self, html: str) -> List[Dict]:
        soup = BeautifulSoup(html, "lxml")
        listings = []

        cards = soup.select('[class*="ListingCard"], [class*="listing-card"], [data-test="listing-card"]')
        if not cards:
            cards = soup.select('[class*="css-"] article, [class*="PropertyCard"]')

        for card in cards:
            try:
                listing = self.parse_listing(card)
                if listing:
                    listings.append(listing)
            except Exception as e:
                logger.debug(f"[housing] Failed to parse card: {e}")
                continue

        return listings

    def parse_listing(self, card) -> Optional[Dict[str, Any]]:
        data = {"source": "housing"}

        # URL
        link = card.select_one("a[href]")
        if link:
            href = link.get("href", "")
            data["url"] = f"{self.BASE_URL}{href}" if href.startswith("/") else href

        # Price
        price_el = card.select_one('[class*="price"], [class*="Price"], [data-test="price"]')
        if price_el:
            data["price"] = price_el.get_text(strip=True)

        # BHK and property type
        config_el = card.select_one('[class*="config"], [class*="Config"], [data-test="config"]')
        if config_el:
            text = config_el.get_text(strip=True)
            data["bhk_type"] = text
            if "apartment" in text.lower():
                data["property_type"] = "apartment"
            elif "villa" in text.lower():
                data["property_type"] = "villa"

        # Area
        area_el = card.select_one('[class*="area"], [class*="Area"], [class*="carpet"]')
        if area_el:
            data["carpet_area"] = area_el.get_text(strip=True)

        # Location
        loc_el = card.select_one('[class*="locality"], [class*="location"], [data-test="locality"]')
        if loc_el:
            data["locality"] = loc_el.get_text(strip=True)

        # Builder
        builder_el = card.select_one('[class*="builder"], [class*="developer"]')
        if builder_el:
            data["builder_name"] = builder_el.get_text(strip=True)

        # Project name
        project_el = card.select_one('[class*="project"], [class*="society"]')
        if project_el:
            data["project_name"] = project_el.get_text(strip=True)

        # Amenities
        amenity_els = card.select('[class*="amenity"], [class*="feature"]')
        if amenity_els:
            data["amenities"] = [el.get_text(strip=True) for el in amenity_els]

        # Possession
        possession_el = card.select_one('[class*="possession"], [class*="availability"]')
        if possession_el:
            data["possession_status"] = possession_el.get_text(strip=True)

        # RERA
        rera_el = card.select_one('[class*="rera"]')
        if rera_el:
            data["rera_id"] = rera_el.get_text(strip=True)

        # Description
        desc_el = card.select_one('[class*="description"], [class*="desc"]')
        if desc_el:
            data["description"] = desc_el.get_text(strip=True)

        return data if data.get("price") or data.get("url") else None
