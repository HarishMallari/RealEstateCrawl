"""
Facebook Group & Marketplace Crawler.

Uses Playwright for browser automation to scrape:
  - Facebook Groups (Bangalore real estate groups)
  - Facebook Marketplace (apartments, plots, houses in Bangalore)

Approach:
  1. Login with stored session / cookies
  2. Navigate to configured group pages
  3. Scroll & extract post content
  4. Run NLP pipeline on each post
  5. Deduplicate & store

LEGAL NOTICE:
  Facebook scraping may violate Meta's Terms of Service.
  This module is provided for educational / research purposes.
  Use at your own risk and consider using the official Graph API
  for any authorized data access.
"""
import re
import uuid
import logging
import asyncio
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any

logger = logging.getLogger(__name__)


# Default groups to monitor
DEFAULT_FB_GROUPS = [
    {"name": "Bangalore Real Estate - Buy Sell Rent", "url": "https://www.facebook.com/groups/bangalore.realestate.buysellrent"},
    {"name": "Bangalore Property Buy Sell", "url": "https://www.facebook.com/groups/bangalorepropertybuysell"},
    {"name": "Bangalore Flats & Flatmates", "url": "https://www.facebook.com/groups/bangaloreflats"},
    {"name": "Whitefield Bangalore Real Estate", "url": "https://www.facebook.com/groups/whitefieldrealestate"},
    {"name": "Sarjapur Road Properties", "url": "https://www.facebook.com/groups/sarjapurroadproperties"},
    {"name": "Electronic City Bangalore Properties", "url": "https://www.facebook.com/groups/electroniccityproperties"},
    {"name": "HSR Layout Buyers Sellers", "url": "https://www.facebook.com/groups/hsrlayoutbuyers"},
    {"name": "Bangalore Plot for Sale", "url": "https://www.facebook.com/groups/bangaloreplotforsale"},
]

# Marketplace search URLs
DEFAULT_MARKETPLACE_SEARCHES = [
    "https://www.facebook.com/marketplace/bangalore/propertyrentals",
    "https://www.facebook.com/marketplace/bangalore/propertyforsale",
]


class FacebookGroupCrawler:
    """Crawl Facebook Groups for real estate listings using Playwright."""

    def __init__(
        self,
        groups: Optional[List[Dict[str, str]]] = None,
        cookies_file: Optional[str] = None,
        headless: bool = True,
    ):
        self.groups = groups or DEFAULT_FB_GROUPS
        self.cookies_file = cookies_file
        self.headless = headless
        self.browser = None
        self.page = None

    async def launch(self):
        """Launch Playwright browser."""
        try:
            from playwright.async_api import async_playwright
        except ImportError:
            logger.error("Playwright not installed. Run: pip install playwright && python -m playwright install chromium")
            return False

        self._pw = await async_playwright().__aenter__()
        self.browser = await self._pw.chromium.launch(headless=self.headless)
        self.context = await self.browser.new_context(
            viewport={"width": 1280, "height": 900},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        )

        # Load cookies if available
        if self.cookies_file:
            import json
            from pathlib import Path
            cookies_path = Path(self.cookies_file)
            if cookies_path.exists():
                with open(cookies_path) as f:
                    cookies = json.load(f)
                await self.context.add_cookies(cookies)
                logger.info("Loaded Facebook session cookies")

        self.page = await self.context.new_page()
        return True

    async def login(self, email: str, password: str):
        """Login to Facebook (manual step — use cookies after first login)."""
        await self.page.goto("https://www.facebook.com/login")
        await self.page.fill('input[name="email"]', email)
        await self.page.fill('input[name="pass"]', password)
        await self.page.click('button[name="login"]')
        await self.page.wait_for_load_state("networkidle")
        await asyncio.sleep(3)

        # Save cookies for future use
        if self.cookies_file:
            import json
            cookies = await self.context.cookies()
            with open(self.cookies_file, "w") as f:
                json.dump(cookies, f)
            logger.info("Saved Facebook session cookies")

    async def scrape_group(self, group_url: str, group_name: str, max_posts: int = 50) -> List[Dict[str, Any]]:
        """
        Scrape posts from a Facebook group.
        Scrolls the page and extracts post content.
        """
        from app.pipeline.social_extractor import extract_property_from_text

        await self.page.goto(group_url, timeout=30000)
        await self.page.wait_for_load_state("domcontentloaded")
        await asyncio.sleep(3)

        posts = []
        seen_texts = set()
        scroll_count = 0
        max_scrolls = max_posts // 3 + 5  # ~3 posts per scroll

        while len(posts) < max_posts and scroll_count < max_scrolls:
            # Extract post elements
            post_elements = await self.page.query_selector_all('[role="article"]')

            for el in post_elements:
                try:
                    text_content = await el.inner_text()
                    text_content = text_content.strip()

                    # Skip too short or already seen
                    if len(text_content) < 30 or text_content[:100] in seen_texts:
                        continue
                    seen_texts.add(text_content[:100])

                    # Extract poster name
                    poster_el = await el.query_selector('h4, strong, a[role="link"]')
                    poster = (await poster_el.inner_text()).strip() if poster_el else "Unknown"

                    # Extract post URL
                    link_el = await el.query_selector('a[href*="/posts/"], a[href*="/permalink/"]')
                    post_url = None
                    if link_el:
                        post_url = await link_el.get_attribute("href")
                        if post_url and not post_url.startswith("http"):
                            post_url = f"https://www.facebook.com{post_url}"

                    # Run NLP extraction
                    result = extract_property_from_text(
                        text=text_content,
                        source="facebook_group",
                        source_group=group_name,
                        source_url=post_url,
                        posted_by=poster,
                        timestamp=datetime.utcnow().isoformat(),
                    )

                    if result is not None:
                        posts.append(result)

                except Exception as e:
                    logger.debug(f"Error extracting post: {e}")
                    continue

            # Scroll down
            await self.page.evaluate("window.scrollBy(0, 1500)")
            await asyncio.sleep(2)
            scroll_count += 1

        logger.info(f"Scraped {len(posts)} property posts from {group_name}")
        return posts

    async def scrape_all_groups(self, max_posts_per_group: int = 30) -> List[Dict[str, Any]]:
        """Scrape all configured groups."""
        all_posts = []
        for group in self.groups:
            try:
                posts = await self.scrape_group(
                    group["url"], group["name"], max_posts_per_group
                )
                all_posts.extend(posts)
            except Exception as e:
                logger.error(f"Error scraping group {group['name']}: {e}")
        return all_posts

    async def save_to_db(self, posts: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Save extracted Facebook posts to database."""
        from app.database import AsyncSessionLocal
        from app.models.social import SocialListing, SocialSource, DataConfidence
        from app.pipeline.social_extractor import social_listing_fingerprint
        from sqlalchemy import select

        stats = {"saved": 0, "duplicates": 0, "total": len(posts)}

        async with AsyncSessionLocal() as session:
            for data in posts:
                fp = social_listing_fingerprint(
                    data.get("locality"),
                    data.get("bhk_type"),
                    data.get("area_sqft"),
                    data.get("price"),
                    data.get("contact_phone"),
                )

                existing = await session.execute(
                    select(SocialListing).where(SocialListing.fingerprint == fp)
                )
                if existing.scalar_one_or_none():
                    stats["duplicates"] += 1
                    continue

                listing = SocialListing(
                    id=str(uuid.uuid4()),
                    source_platform=SocialSource.FACEBOOK_GROUP,
                    source_group=data.get("source_group", ""),
                    source_url=data.get("source_url"),
                    posted_by=data.get("posted_by", ""),
                    posted_at=datetime.utcnow(),
                    price=data.get("price"),
                    area_sqft=data.get("area_sqft"),
                    bhk_type=data.get("bhk_type"),
                    property_type=data.get("property_type"),
                    possession_status=data.get("possession_status"),
                    locality=data.get("locality"),
                    listed_by=data.get("listed_by", "unknown"),
                    contact_phone=data.get("contact_phone"),
                    raw_text=data.get("raw_text", "")[:2000],
                    extracted_data=data,
                    confidence=DataConfidence(data.get("confidence", "low")),
                    fingerprint=fp,
                )

                if listing.price and listing.area_sqft:
                    listing.price_per_sqft = round(listing.price / listing.area_sqft, 2)

                session.add(listing)
                stats["saved"] += 1

            await session.commit()

        return stats

    async def close(self):
        if self.browser:
            await self.browser.close()
        if hasattr(self, "_pw"):
            await self._pw.__aexit__(None, None, None)


class FacebookMarketplaceCrawler:
    """Crawl Facebook Marketplace for property listings."""

    def __init__(self, headless: bool = True, cookies_file: Optional[str] = None):
        self.headless = headless
        self.cookies_file = cookies_file
        self.search_urls = DEFAULT_MARKETPLACE_SEARCHES
        self.browser = None

    async def launch(self):
        try:
            from playwright.async_api import async_playwright
        except ImportError:
            logger.error("Playwright not installed.")
            return False

        self._pw = await async_playwright().__aenter__()
        self.browser = await self._pw.chromium.launch(headless=self.headless)
        self.context = await self.browser.new_context(
            viewport={"width": 1280, "height": 900},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        )

        if self.cookies_file:
            import json
            from pathlib import Path
            if Path(self.cookies_file).exists():
                with open(self.cookies_file) as f:
                    await self.context.add_cookies(json.load(f))

        self.page = await self.context.new_page()
        return True

    async def scrape_listings(self, max_results: int = 50) -> List[Dict[str, Any]]:
        """Scrape Facebook Marketplace property listings."""
        from app.pipeline.social_extractor import extract_property_from_text

        all_results = []

        for search_url in self.search_urls:
            try:
                await self.page.goto(search_url, timeout=30000)
                await self.page.wait_for_load_state("domcontentloaded")
                await asyncio.sleep(3)

                # Scroll to load more
                for _ in range(5):
                    await self.page.evaluate("window.scrollBy(0, 2000)")
                    await asyncio.sleep(2)

                # Extract listing cards
                cards = await self.page.query_selector_all('div[data-testid="marketplace_search_feed"] a')
                if not cards:
                    cards = await self.page.query_selector_all('a[href*="/marketplace/item/"]')

                for card in cards[:max_results]:
                    try:
                        text = await card.inner_text()
                        href = await card.get_attribute("href")

                        if href and not href.startswith("http"):
                            href = f"https://www.facebook.com{href}"

                        result = extract_property_from_text(
                            text=text,
                            source="facebook_marketplace",
                            source_url=href,
                            posted_by="Marketplace Seller",
                            timestamp=datetime.utcnow().isoformat(),
                        )

                        if result:
                            all_results.append(result)

                    except Exception:
                        continue

            except Exception as e:
                logger.error(f"Error scraping marketplace URL {search_url}: {e}")

        return all_results

    async def close(self):
        if self.browser:
            await self.browser.close()
        if hasattr(self, "_pw"):
            await self._pw.__aexit__(None, None, None)
