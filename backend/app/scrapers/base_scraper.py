"""
Base scraper class with common functionality for all platform scrapers.
Implements rate limiting, retry logic, user agent rotation, and proxy support.
"""
import asyncio
import random
import time
from abc import ABC, abstractmethod
from typing import Optional, List, Dict, Any
from datetime import datetime

import httpx
from fake_useragent import UserAgent
from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from app.config import settings
from app.models.property import Platform


class BaseScraper(ABC):
    """
    Abstract base class for all real estate platform scrapers.
    Provides rate limiting, retry logic, rotating user agents, and proxy support.
    """

    PLATFORM: Platform = None
    BASE_URL: str = ""
    CITY_SLUG: str = "bangalore"  # URL fragment for Bangalore
    MAX_PAGES: int = 50
    LISTINGS_PER_PAGE: int = 25

    def __init__(self):
        self.ua = UserAgent()
        self._last_request_time = 0
        self._request_count = 0
        self._session: Optional[httpx.AsyncClient] = None
        self._proxies = self._load_proxies()
        self.scrape_log = {
            "platform": self.PLATFORM,
            "started_at": None,
            "total_listings_found": 0,
            "errors": [],
        }

    def _load_proxies(self) -> List[str]:
        """Load proxy list from config."""
        if settings.PROXY_LIST:
            return [p.strip() for p in settings.PROXY_LIST.split(",") if p.strip()]
        return []

    def _get_headers(self) -> Dict[str, str]:
        """Generate request headers with rotated user agent."""
        return {
            "User-Agent": self.ua.random,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Cache-Control": "max-age=0",
        }

    def _get_proxy(self) -> Optional[str]:
        """Get a random proxy from the pool."""
        if self._proxies:
            return random.choice(self._proxies)
        return None

    async def _rate_limit(self):
        """Enforce rate limiting between requests."""
        elapsed = time.time() - self._last_request_time
        delay = random.uniform(settings.SCRAPE_DELAY_MIN, settings.SCRAPE_DELAY_MAX)
        if elapsed < delay:
            await asyncio.sleep(delay - elapsed)
        self._last_request_time = time.time()

    async def get_session(self) -> httpx.AsyncClient:
        """Get or create an HTTP session."""
        if self._session is None or self._session.is_closed:
            proxy = self._get_proxy()
            self._session = httpx.AsyncClient(
                timeout=httpx.Timeout(30.0),
                follow_redirects=True,
                proxy=proxy,
                headers=self._get_headers(),
            )
        return self._session

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=2, min=4, max=30),
        retry=retry_if_exception_type((httpx.HTTPError, httpx.TimeoutException)),
    )
    async def fetch_page(self, url: str, params: Optional[Dict] = None) -> str:
        """
        Fetch a page with rate limiting, retries, and error handling.

        Returns:
            HTML content of the page
        """
        await self._rate_limit()
        session = await self.get_session()

        logger.debug(f"[{self.PLATFORM}] Fetching: {url}")
        response = await session.get(url, params=params, headers=self._get_headers())
        response.raise_for_status()
        self._request_count += 1

        return response.text

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=2, min=4, max=30),
        retry=retry_if_exception_type((httpx.HTTPError, httpx.TimeoutException)),
    )
    async def fetch_json(self, url: str, params: Optional[Dict] = None) -> Dict:
        """Fetch JSON data with rate limiting and retries."""
        await self._rate_limit()
        session = await self.get_session()

        headers = self._get_headers()
        headers["Accept"] = "application/json"

        logger.debug(f"[{self.PLATFORM}] Fetching JSON: {url}")
        response = await session.get(url, params=params, headers=headers)
        response.raise_for_status()
        self._request_count += 1

        return response.json()

    async def close(self):
        """Close the HTTP session."""
        if self._session and not self._session.is_closed:
            await self._session.aclose()

    @abstractmethod
    async def scrape_listings(self, max_pages: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Scrape property listings from the platform.

        Args:
            max_pages: Maximum number of pages to scrape (default: self.MAX_PAGES)

        Returns:
            List of raw listing dicts
        """
        pass

    @abstractmethod
    def parse_listing(self, raw_html_or_data: Any) -> Optional[Dict[str, Any]]:
        """
        Parse a single listing from raw HTML or API response data.

        Returns:
            Dict with extracted fields, or None if parsing fails
        """
        pass

    async def run(self, max_pages: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Execute the full scraping pipeline.

        Returns:
            List of scraped and parsed listing dicts
        """
        self.scrape_log["started_at"] = datetime.utcnow()
        logger.info(f"[{self.PLATFORM}] Starting scrape...")

        try:
            listings = await self.scrape_listings(max_pages)
            self.scrape_log["total_listings_found"] = len(listings)
            logger.info(f"[{self.PLATFORM}] Scraped {len(listings)} listings")
            return listings
        except Exception as e:
            logger.error(f"[{self.PLATFORM}] Scrape failed: {e}")
            self.scrape_log["errors"].append(str(e))
            return []
        finally:
            await self.close()
            self.scrape_log["completed_at"] = datetime.utcnow()

    def _safe_extract(self, data: Dict, *keys, default=None):
        """Safely extract nested values from a dict."""
        current = data
        for key in keys:
            if isinstance(current, dict):
                current = current.get(key)
            elif isinstance(current, (list, tuple)) and isinstance(key, int):
                try:
                    current = current[key]
                except (IndexError, TypeError):
                    return default
            else:
                return default
        return current if current is not None else default
