"""
nobroker.com scraper for Bangalore property listings.
NoBroker provides a REST API that can be used for structured data extraction.
"""
from typing import Optional, List, Dict, Any
from loguru import logger

from app.scrapers.base_scraper import BaseScraper
from app.models.property import Platform


class NoBrokerScraper(BaseScraper):
    PLATFORM = Platform.NOBROKER
    BASE_URL = "https://www.nobroker.in"
    API_URL = "https://www.nobroker.in/api/v3/multi/property/filter"

    async def scrape_listings(self, max_pages: Optional[int] = None) -> List[Dict[str, Any]]:
        max_pages = max_pages or self.MAX_PAGES
        all_listings = []

        for page in range(0, max_pages):
            try:
                params = {
                    "city": "bangalore",
                    "pageNo": page,
                    "searchParam": "BUY",
                    "latLongDE": "13.227,77.852",
                    "latLongUP": "12.734,77.379",
                    "sharedAccomodation": 0,
                    "orderBy": "DATE",
                    "limit": self.LISTINGS_PER_PAGE,
                }

                data = await self.fetch_json(self.API_URL, params=params)

                if not data or "data" not in data:
                    break

                properties = data.get("data", [])
                if not properties:
                    logger.info(f"[nobroker] No more listings at page {page}")
                    break

                for prop in properties:
                    listing = self.parse_listing(prop)
                    if listing:
                        all_listings.append(listing)

                logger.info(f"[nobroker] Page {page}: {len(properties)} listings")

            except Exception as e:
                logger.error(f"[nobroker] Error on page {page}: {e}")
                self.scrape_log["errors"].append(f"Page {page}: {str(e)}")
                continue

        return all_listings

    def parse_listing(self, prop: Any) -> Optional[Dict[str, Any]]:
        if not isinstance(prop, dict):
            return None

        data = {"source": "nobroker"}

        data["platform_listing_id"] = prop.get("id", "")
        data["url"] = f"{self.BASE_URL}/property/{prop.get('id', '')}" if prop.get("id") else None

        # Price
        data["price"] = prop.get("rent") or prop.get("price") or prop.get("expectedPrice")

        # Title
        data["title"] = prop.get("title", "")

        # Property type
        data["property_type"] = prop.get("type", "").lower()

        # BHK
        bhk = prop.get("bhk")
        if bhk:
            data["bhk_type"] = f"{bhk}BHK"

        # Area
        data["carpet_area"] = prop.get("carpetArea")
        data["super_buildup_area"] = prop.get("builtUpArea") or prop.get("superBuiltupArea")

        # Location
        data["locality"] = prop.get("locality", "")
        data["address"] = prop.get("street", "")
        data["latitude"] = prop.get("latitude")
        data["longitude"] = prop.get("longitude")

        # Floor
        data["floor_number"] = prop.get("floor")
        data["total_floors"] = prop.get("totalFloor")

        # Furnishing
        furnishing_map = {0: "unfurnished", 1: "semi-furnished", 2: "fully furnished"}
        data["furnishing"] = furnishing_map.get(prop.get("furnishing"), "unknown")

        # Facing
        data["facing"] = prop.get("facing", "")

        # Amenities from features
        amenities = []
        if prop.get("parking"):
            amenities.append("Parking")
        if prop.get("gym"):
            amenities.append("Gym")
        if prop.get("swimmingPool"):
            amenities.append("Swimming Pool")
        if prop.get("lift"):
            amenities.append("Lift")
        if prop.get("powerBackup"):
            amenities.append("Power Backup")
        if prop.get("security"):
            amenities.append("Security")
        if prop.get("clubHouse"):
            amenities.append("Club House")
        data["amenities"] = amenities

        # Builder
        data["builder_name"] = prop.get("buildername", "")

        # Description (may contain plot dimensions)
        data["description"] = prop.get("description", "")

        # Listing date
        data["listing_date"] = prop.get("activationDate") or prop.get("lastUpdateDate")

        # Possession
        if prop.get("underConstruction"):
            data["possession_status"] = "under construction"
        else:
            data["possession_status"] = "ready to move"

        return data
