"""
RERA Karnataka portal (rera.karnataka.gov.in) scraper.
Extracts RERA-registered project details, builder compliance status,
and approved project prices in Bangalore.
"""
from typing import Optional, List, Dict, Any
from bs4 import BeautifulSoup
from loguru import logger

from app.scrapers.base_scraper import BaseScraper
from app.models.property import Platform


class RERAKarnatakaScraper(BaseScraper):
    PLATFORM = Platform.RERA_KARNATAKA
    BASE_URL = "https://rera.karnataka.gov.in"
    SEARCH_URL = "https://rera.karnataka.gov.in/projectViewDetails"
    PROJECT_LIST_URL = "https://rera.karnataka.gov.in/projectDetails"

    async def scrape_listings(self, max_pages: Optional[int] = None) -> List[Dict[str, Any]]:
        max_pages = max_pages or self.MAX_PAGES
        all_listings = []

        for page in range(1, max_pages + 1):
            try:
                params = {
                    "dist": "Bangalore",
                    "page": page,
                    "type": "registered",
                }
                html = await self.fetch_page(self.PROJECT_LIST_URL, params=params)
                listings = self._parse_project_list(html)

                if not listings:
                    break

                all_listings.extend(listings)
                logger.info(f"[rera_karnataka] Page {page}: {len(listings)} projects")

            except Exception as e:
                logger.error(f"[rera_karnataka] Error on page {page}: {e}")
                self.scrape_log["errors"].append(f"Page {page}: {str(e)}")
                continue

        return all_listings

    def _parse_project_list(self, html: str) -> List[Dict]:
        soup = BeautifulSoup(html, "lxml")
        listings = []

        # RERA portal typically shows projects in table format
        rows = soup.select("table tbody tr, [class*='project-row'], .project-item")

        for row in rows:
            try:
                listing = self.parse_listing(row)
                if listing:
                    listings.append(listing)
            except Exception:
                continue

        return listings

    def parse_listing(self, row) -> Optional[Dict[str, Any]]:
        data = {"source": "rera_karnataka"}

        cells = row.select("td")
        if cells and len(cells) >= 3:
            # Typical RERA table: RERA No | Project Name | Builder | Location | Status
            if len(cells) >= 1:
                data["rera_id"] = cells[0].get_text(strip=True)
            if len(cells) >= 2:
                data["project_name"] = cells[1].get_text(strip=True)
                link = cells[1].select_one("a[href]")
                if link:
                    href = link.get("href", "")
                    data["url"] = href if href.startswith("http") else f"{self.BASE_URL}{href}"
            if len(cells) >= 3:
                data["builder_name"] = cells[2].get_text(strip=True)
            if len(cells) >= 4:
                data["locality"] = cells[3].get_text(strip=True)
            if len(cells) >= 5:
                status = cells[4].get_text(strip=True).lower()
                if "registered" in status:
                    data["rera_status"] = "registered"
                elif "expired" in status:
                    data["rera_status"] = "expired"
                else:
                    data["rera_status"] = status
            if len(cells) >= 6:
                data["possession_status"] = cells[5].get_text(strip=True)
            if len(cells) >= 7:
                data["price"] = cells[6].get_text(strip=True)
        else:
            # Try non-table layout
            rera_el = row.select_one('[class*="rera"], .rera-no')
            if rera_el:
                data["rera_id"] = rera_el.get_text(strip=True)

            name_el = row.select_one('[class*="name"], .project-name, h3, h4')
            if name_el:
                data["project_name"] = name_el.get_text(strip=True)

            builder_el = row.select_one('[class*="builder"], .promoter')
            if builder_el:
                data["builder_name"] = builder_el.get_text(strip=True)

            loc_el = row.select_one('[class*="location"], [class*="district"]')
            if loc_el:
                data["locality"] = loc_el.get_text(strip=True)

            status_el = row.select_one('[class*="status"]')
            if status_el:
                data["rera_status"] = status_el.get_text(strip=True)

        # Additional fields
        data["rera_registered"] = True
        data["property_type"] = "apartment"  # Most RERA registered are apartments

        return data if data.get("rera_id") or data.get("project_name") else None

    async def get_project_details(self, rera_id: str) -> Optional[Dict]:
        """Fetch detailed information for a specific RERA registered project."""
        try:
            params = {"reraNumber": rera_id}
            html = await self.fetch_page(self.SEARCH_URL, params=params)
            return self._parse_project_detail(html, rera_id)
        except Exception as e:
            logger.error(f"[rera_karnataka] Error fetching project {rera_id}: {e}")
            return None

    def _parse_project_detail(self, html: str, rera_id: str) -> Optional[Dict]:
        soup = BeautifulSoup(html, "lxml")
        data = {
            "source": "rera_karnataka",
            "rera_id": rera_id,
            "rera_registered": True,
        }

        # Extract all labeled fields
        for row in soup.select("tr, .detail-row, .info-row"):
            label_el = row.select_one("th, .label, td:first-child")
            value_el = row.select_one("td:last-child, .value, td:nth-child(2)")

            if label_el and value_el:
                label = label_el.get_text(strip=True).lower()
                value = value_el.get_text(strip=True)

                if "project name" in label:
                    data["project_name"] = value
                elif "promoter" in label or "builder" in label:
                    data["builder_name"] = value
                elif "district" in label or "location" in label:
                    data["locality"] = value
                elif "completion" in label or "possession" in label:
                    data["possession_status"] = value
                elif "total units" in label:
                    data["total_units"] = value
                elif "land area" in label:
                    data["plot_size"] = value
                elif "approved" in label and "price" in label:
                    data["price"] = value

        return data if data.get("project_name") else None
