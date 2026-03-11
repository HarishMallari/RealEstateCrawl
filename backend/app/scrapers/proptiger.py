"""
proptiger.com scraper for Bangalore property listings.
Extracts new project launches, price per sqft by micro-market, and builder data.
"""
from typing import Optional, List, Dict, Any
from bs4 import BeautifulSoup
from loguru import logger

from app.scrapers.base_scraper import BaseScraper
from app.models.property import Platform


class PropTigerScraper(BaseScraper):
    PLATFORM = Platform.PROPTIGER
    BASE_URL = "https://www.proptiger.com"
    API_URL = "https://www.proptiger.com/api/v2/search"
    SEARCH_URL = "https://www.proptiger.com/bangalore/property-sale"

    async def scrape_listings(self, max_pages: Optional[int] = None) -> List[Dict[str, Any]]:
        max_pages = max_pages or self.MAX_PAGES
        all_listings = []

        for page in range(1, max_pages + 1):
            try:
                # Try API first
                params = {
                    "city": "bangalore",
                    "page": page,
                    "rows": self.LISTINGS_PER_PAGE,
                    "type": "sale",
                    "selector": '["projectId","projectName","minPrice","maxPrice","pricePerUnitArea",'
                                '"locality","builder","bhkConfig","possessionDate","reraId",'
                                '"latitude","longitude","amenities","buildUpArea","carpetArea"]'
                }

                try:
                    data = await self.fetch_json(f"{self.API_URL}", params=params)
                    if data and "data" in data:
                        for item in data["data"]:
                            listing = self._parse_api_listing(item)
                            if listing:
                                all_listings.append(listing)
                        logger.info(f"[proptiger] Page {page}: {len(data['data'])} listings (API)")
                        if len(data["data"]) < self.LISTINGS_PER_PAGE:
                            break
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
                logger.info(f"[proptiger] Page {page}: {len(listings)} listings")

            except Exception as e:
                logger.error(f"[proptiger] Error on page {page}: {e}")
                self.scrape_log["errors"].append(f"Page {page}: {str(e)}")
                continue

        return all_listings

    def _parse_api_listing(self, item: Dict) -> Optional[Dict]:
        data = {"source": "proptiger"}

        data["platform_listing_id"] = str(item.get("projectId", ""))
        data["project_name"] = item.get("projectName", "")
        data["price"] = item.get("minPrice") or item.get("maxPrice")
        data["price_per_sqft"] = item.get("pricePerUnitArea")
        data["locality"] = item.get("locality", "")
        data["builder_name"] = item.get("builder", "")
        data["bhk_type"] = item.get("bhkConfig", "")
        data["possession_status"] = item.get("possessionDate", "")
        data["rera_id"] = item.get("reraId", "")
        data["latitude"] = item.get("latitude")
        data["longitude"] = item.get("longitude")
        data["super_buildup_area"] = item.get("buildUpArea")
        data["carpet_area"] = item.get("carpetArea")
        data["amenities"] = item.get("amenities", [])
        data["url"] = f"{self.BASE_URL}/project/{data['platform_listing_id']}"

        return data if data.get("price") or data.get("project_name") else None

    def _parse_search_page(self, html: str) -> List[Dict]:
        soup = BeautifulSoup(html, "lxml")
        listings = []

        cards = soup.select('[class*="listing-card"], [class*="project-card"], .projectCard')

        for card in cards:
            try:
                listing = self.parse_listing(card)
                if listing:
                    listings.append(listing)
            except Exception:
                continue

        return listings

    def parse_listing(self, card) -> Optional[Dict[str, Any]]:
        data = {"source": "proptiger"}

        link = card.select_one("a[href]")
        if link:
            href = link.get("href", "")
            data["url"] = f"{self.BASE_URL}{href}" if href.startswith("/") else href

        price_el = card.select_one('[class*="price"]')
        if price_el:
            data["price"] = price_el.get_text(strip=True)

        title_el = card.select_one('[class*="name"], h2, h3')
        if title_el:
            data["project_name"] = title_el.get_text(strip=True)

        bhk_el = card.select_one('[class*="config"], [class*="bhk"]')
        if bhk_el:
            data["bhk_type"] = bhk_el.get_text(strip=True)

        area_el = card.select_one('[class*="area"]')
        if area_el:
            data["super_buildup_area"] = area_el.get_text(strip=True)

        loc_el = card.select_one('[class*="locality"], [class*="location"]')
        if loc_el:
            data["locality"] = loc_el.get_text(strip=True)

        builder_el = card.select_one('[class*="builder"]')
        if builder_el:
            data["builder_name"] = builder_el.get_text(strip=True)

        rera_el = card.select_one('[class*="rera"]')
        if rera_el:
            data["rera_id"] = rera_el.get_text(strip=True)

        possession_el = card.select_one('[class*="possession"]')
        if possession_el:
            data["possession_status"] = possession_el.get_text(strip=True)

        # Price per sqft
        ppsf_el = card.select_one('[class*="price-per-sqft"], [class*="rate"]')
        if ppsf_el:
            data["price_per_sqft_text"] = ppsf_el.get_text(strip=True)

        return data if data.get("price") or data.get("project_name") else None
