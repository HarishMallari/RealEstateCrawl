"""
Additional Social Channel Crawlers.

Includes scrapers / monitors for:
  - Instagram (#bangaloreproperty hashtag monitoring)
  - Twitter / X (keyword monitoring)
  - Reddit (r/bangalore, r/indianrealestate)
  - YouTube (property tour video metadata)
  - OLX / Quikr Classifieds

Each scraper follows a common pattern:
  1. Fetch content from the platform
  2. Extract text/metadata
  3. Run through NLP extraction pipeline (social_extractor)
  4. Deduplicate and save to SocialListing table
"""
import re
import uuid
import logging
import asyncio
from datetime import datetime
from typing import List, Optional, Dict, Any

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════
# Instagram Hashtag / Account Monitor
# ═══════════════════════════════════════════════════

INSTAGRAM_HASHTAGS = [
    "bangaloreproperty",
    "bangalorerealestate",
    "bangaloreflats",
    "bangalorevillas",
    "bangaloreplot",
    "bangalorehomes",
    "bangaloreapartment",
    "whitefieldproperty",
    "sarjapurroadrealestate",
    "electroniccityproperty",
    "hsrlayoutflats",
    "bangalorenewlaunch",
]

INSTAGRAM_ACCOUNTS = [
    "bangalore_property_deals",
    "bangalore_realestate_hub",
    "bangalore_flats_sale",
]


class InstagramCrawler:
    """
    Instagram hashtag and account monitoring for property listings.
    Uses Playwright to scrape public posts (no API key needed for public data).

    For production, consider using the Instagram Basic Display API or
    Instagram Graph API with proper authorization.
    """

    def __init__(self, headless: bool = True):
        self.headless = headless
        self.hashtags = INSTAGRAM_HASHTAGS
        self.accounts = INSTAGRAM_ACCOUNTS

    async def scrape_hashtag(self, hashtag: str, max_posts: int = 20) -> List[Dict[str, Any]]:
        """Scrape recent posts from an Instagram hashtag."""
        from app.pipeline.social_extractor import extract_property_from_text

        results = []
        try:
            from playwright.async_api import async_playwright
            async with async_playwright() as pw:
                browser = await pw.chromium.launch(headless=self.headless)
                page = await browser.new_page()

                url = f"https://www.instagram.com/explore/tags/{hashtag}/"
                await page.goto(url, timeout=30000)
                await asyncio.sleep(3)

                # Extract post links
                links = await page.query_selector_all('a[href*="/p/"]')
                post_urls = []
                for link in links[:max_posts]:
                    href = await link.get_attribute("href")
                    if href:
                        post_urls.append(f"https://www.instagram.com{href}" if not href.startswith("http") else href)

                # Visit each post and extract caption
                for post_url in post_urls:
                    try:
                        await page.goto(post_url, timeout=20000)
                        await asyncio.sleep(2)

                        # Get caption text
                        caption_el = await page.query_selector('div[data-testid="post-comment-root"] span, article span[dir="auto"]')
                        if not caption_el:
                            continue

                        caption = (await caption_el.inner_text()).strip()
                        if len(caption) < 20:
                            continue

                        # Get poster
                        poster_el = await page.query_selector('header a[href*="/"]')
                        poster = (await poster_el.inner_text()).strip() if poster_el else "unknown"

                        result = extract_property_from_text(
                            text=caption,
                            source="instagram",
                            source_group=f"#{hashtag}",
                            source_url=post_url,
                            posted_by=poster,
                            timestamp=datetime.utcnow().isoformat(),
                        )

                        if result:
                            results.append(result)

                    except Exception as e:
                        logger.debug(f"Error scraping IG post: {e}")

                await browser.close()

        except ImportError:
            logger.error("Playwright not installed for Instagram scraping")

        return results

    async def scrape_all_hashtags(self, max_per_tag: int = 10) -> List[Dict[str, Any]]:
        all_results = []
        for tag in self.hashtags:
            results = await self.scrape_hashtag(tag, max_per_tag)
            all_results.extend(results)
        return all_results


# ═══════════════════════════════════════════════════
# Twitter / X Keyword Monitor
# ═══════════════════════════════════════════════════

TWITTER_SEARCH_QUERIES = [
    "bangalore flat sale",
    "bangalore apartment sale",
    "bangalore villa sale",
    "bangalore property sale",
    "bangalore plot sale",
    "bangalore 2BHK sale",
    "bangalore 3BHK sale",
    "whitefield flat sale",
    "sarjapur road property",
    "electronic city flat",
]


class TwitterCrawler:
    """
    Twitter/X keyword monitoring for real estate listings.

    Supports two approaches:
      A) Twitter API v2 (requires Bearer Token) — recommended
      B) Web scraping via Playwright (fragile, may break)

    For production, use the Twitter API with proper authentication.
    """

    def __init__(self, bearer_token: Optional[str] = None):
        self.bearer_token = bearer_token
        self.search_queries = TWITTER_SEARCH_QUERIES

    async def search_api(self, query: str, max_results: int = 20) -> List[Dict[str, Any]]:
        """
        Search tweets via Twitter API v2.
        Requires TWITTER_BEARER_TOKEN env var.
        """
        from app.pipeline.social_extractor import extract_property_from_text
        import os

        token = self.bearer_token or os.getenv("TWITTER_BEARER_TOKEN")
        if not token:
            logger.warning("No Twitter Bearer Token configured")
            return []

        results = []
        try:
            import httpx
            async with httpx.AsyncClient() as client:
                resp = await client.get(
                    "https://api.twitter.com/2/tweets/search/recent",
                    params={
                        "query": f"{query} -is:retweet lang:en",
                        "max_results": min(max_results, 100),
                        "tweet.fields": "author_id,created_at,text",
                        "expansions": "author_id",
                        "user.fields": "username,name",
                    },
                    headers={"Authorization": f"Bearer {token}"},
                )

                if resp.status_code != 200:
                    logger.error(f"Twitter API error: {resp.status_code}")
                    return []

                data = resp.json()
                tweets = data.get("data", [])
                users = {u["id"]: u for u in data.get("includes", {}).get("users", [])}

                for tweet in tweets:
                    author = users.get(tweet.get("author_id"), {})
                    result = extract_property_from_text(
                        text=tweet["text"],
                        source="twitter",
                        source_url=f"https://twitter.com/i/web/status/{tweet['id']}",
                        posted_by=author.get("username", ""),
                        timestamp=tweet.get("created_at"),
                    )
                    if result:
                        results.append(result)

        except ImportError:
            logger.error("httpx not installed for Twitter API access")
        except Exception as e:
            logger.error(f"Twitter API error: {e}")

        return results

    async def search_all_queries(self, max_per_query: int = 10) -> List[Dict[str, Any]]:
        all_results = []
        for q in self.search_queries:
            results = await self.search_api(q, max_per_query)
            all_results.extend(results)
            await asyncio.sleep(1)  # Rate limit
        return all_results


# ═══════════════════════════════════════════════════
# Reddit Scraper (r/bangalore, r/indianrealestate)
# ═══════════════════════════════════════════════════

REDDIT_SUBREDDITS = [
    "bangalore",
    "indianrealestate",
    "india",
    "BangaloreNest",
]

REDDIT_SEARCH_QUERIES = [
    "flat sale bangalore",
    "apartment bangalore",
    "property bangalore",
    "plot sale bangalore",
    "villa bangalore",
    "3bhk bangalore",
    "2bhk bangalore",
]


class RedditCrawler:
    """
    Reddit scraper using the public JSON API (no auth needed for public data).
    Monitors subreddits and search results for property listings.
    """

    def __init__(self):
        self.subreddits = REDDIT_SUBREDDITS
        self.search_queries = REDDIT_SEARCH_QUERIES

    async def fetch_subreddit(self, subreddit: str, max_posts: int = 25) -> List[Dict[str, Any]]:
        """Fetch recent posts from a subreddit using Reddit JSON API."""
        from app.pipeline.social_extractor import extract_property_from_text

        results = []
        try:
            import httpx
            async with httpx.AsyncClient() as client:
                resp = await client.get(
                    f"https://www.reddit.com/r/{subreddit}/new.json",
                    params={"limit": max_posts},
                    headers={"User-Agent": "RealEstateBot/1.0"},
                )

                if resp.status_code != 200:
                    logger.error(f"Reddit API error for r/{subreddit}: {resp.status_code}")
                    return []

                data = resp.json()
                posts = data.get("data", {}).get("children", [])

                for post in posts:
                    pd = post.get("data", {})
                    title = pd.get("title", "")
                    body = pd.get("selftext", "")
                    full_text = f"{title}\n{body}".strip()

                    if len(full_text) < 20:
                        continue

                    result = extract_property_from_text(
                        text=full_text,
                        source="reddit",
                        source_group=f"r/{subreddit}",
                        source_url=f"https://www.reddit.com{pd.get('permalink', '')}",
                        posted_by=pd.get("author", ""),
                        timestamp=datetime.utcfromtimestamp(pd.get("created_utc", 0)).isoformat() if pd.get("created_utc") else None,
                    )

                    if result:
                        results.append(result)

        except ImportError:
            logger.error("httpx not installed for Reddit scraping")
        except Exception as e:
            logger.error(f"Reddit scraping error: {e}")

        return results

    async def search_reddit(self, query: str, max_results: int = 15) -> List[Dict[str, Any]]:
        """Search across Reddit for property-related posts."""
        from app.pipeline.social_extractor import extract_property_from_text

        results = []
        try:
            import httpx
            async with httpx.AsyncClient() as client:
                resp = await client.get(
                    "https://www.reddit.com/search.json",
                    params={"q": query, "sort": "new", "limit": max_results},
                    headers={"User-Agent": "RealEstateBot/1.0"},
                )

                if resp.status_code != 200:
                    return []

                data = resp.json()
                posts = data.get("data", {}).get("children", [])

                for post in posts:
                    pd = post.get("data", {})
                    full_text = f"{pd.get('title', '')}\n{pd.get('selftext', '')}".strip()

                    result = extract_property_from_text(
                        text=full_text,
                        source="reddit",
                        source_group=f"r/{pd.get('subreddit', '')}",
                        source_url=f"https://www.reddit.com{pd.get('permalink', '')}",
                        posted_by=pd.get("author", ""),
                        timestamp=datetime.utcfromtimestamp(pd.get("created_utc", 0)).isoformat() if pd.get("created_utc") else None,
                    )
                    if result:
                        results.append(result)

        except Exception as e:
            logger.error(f"Reddit search error: {e}")

        return results

    async def scrape_all(self, max_per_sub: int = 15) -> List[Dict[str, Any]]:
        all_results = []
        for sub in self.subreddits:
            results = await self.fetch_subreddit(sub, max_per_sub)
            all_results.extend(results)
            await asyncio.sleep(1)

        for query in self.search_queries:
            results = await self.search_reddit(query, 10)
            all_results.extend(results)
            await asyncio.sleep(1)

        return all_results


# ═══════════════════════════════════════════════════
# YouTube Property Tour Video Monitor
# ═══════════════════════════════════════════════════

YOUTUBE_SEARCH_QUERIES = [
    "bangalore flat tour",
    "bangalore apartment walkthrough",
    "bangalore villa tour",
    "bangalore property review",
    "bangalore plot site visit",
    "whitefield apartment tour",
    "sarjapur road flat tour",
    "electronic city apartment",
]


class YouTubeCrawler:
    """
    YouTube property tour video metadata extractor.
    Extracts property details from video titles, descriptions, and metadata.

    Uses YouTube Data API v3 (requires API key) or web scraping fallback.
    """

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key
        self.search_queries = YOUTUBE_SEARCH_QUERIES

    async def search_videos(self, query: str, max_results: int = 10) -> List[Dict[str, Any]]:
        """Search YouTube via Data API v3."""
        from app.pipeline.social_extractor import extract_property_from_text
        import os

        key = self.api_key or os.getenv("YOUTUBE_API_KEY")
        if not key:
            logger.warning("No YouTube API key configured")
            return []

        results = []
        try:
            import httpx
            async with httpx.AsyncClient() as client:
                # Search
                search_resp = await client.get(
                    "https://www.googleapis.com/youtube/v3/search",
                    params={
                        "part": "snippet",
                        "q": query,
                        "type": "video",
                        "maxResults": max_results,
                        "order": "date",
                        "regionCode": "IN",
                        "key": key,
                    },
                )

                if search_resp.status_code != 200:
                    logger.error(f"YouTube API error: {search_resp.status_code}")
                    return []

                data = search_resp.json()
                items = data.get("items", [])

                for item in items:
                    snippet = item.get("snippet", {})
                    video_id = item.get("id", {}).get("videoId", "")
                    title = snippet.get("title", "")
                    desc = snippet.get("description", "")
                    channel = snippet.get("channelTitle", "")
                    published = snippet.get("publishedAt")

                    full_text = f"{title}\n{desc}"

                    result = extract_property_from_text(
                        text=full_text,
                        source="youtube",
                        source_url=f"https://www.youtube.com/watch?v={video_id}",
                        posted_by=channel,
                        timestamp=published,
                    )

                    if result:
                        result["source_message_id"] = video_id
                        results.append(result)

        except ImportError:
            logger.error("httpx not installed")
        except Exception as e:
            logger.error(f"YouTube API error: {e}")

        return results

    async def search_all(self, max_per_query: int = 5) -> List[Dict[str, Any]]:
        all_results = []
        for q in self.search_queries:
            results = await self.search_videos(q, max_per_query)
            all_results.extend(results)
            await asyncio.sleep(0.5)
        return all_results


# ═══════════════════════════════════════════════════
# OLX / Quikr Classifieds Scraper
# ═══════════════════════════════════════════════════

OLX_SEARCH_URLS = [
    "https://www.olx.in/bangalore_g4058997/for-sale-houses-apartments_c1723",
    "https://www.olx.in/bangalore_g4058997/for-sale-land-plots_c1724",
]

QUIKR_SEARCH_URLS = [
    "https://bangalore.quikr.com/real-estate/property-for-sale+apartments",
    "https://bangalore.quikr.com/real-estate/property-for-sale+plots",
    "https://bangalore.quikr.com/real-estate/property-for-sale+house-villas",
]


class OLXQuikrCrawler:
    """Scrape OLX and Quikr classifieds for property listings."""

    def __init__(self, headless: bool = True):
        self.headless = headless

    async def scrape_olx(self, max_listings: int = 30) -> List[Dict[str, Any]]:
        """Scrape OLX property listings in Bangalore."""
        from app.pipeline.social_extractor import extract_property_from_text

        results = []
        try:
            from playwright.async_api import async_playwright
            async with async_playwright() as pw:
                browser = await pw.chromium.launch(headless=self.headless)
                page = await browser.new_page()

                for url in OLX_SEARCH_URLS:
                    try:
                        await page.goto(url, timeout=30000)
                        await asyncio.sleep(3)

                        # Scroll to load
                        for _ in range(3):
                            await page.evaluate("window.scrollBy(0, 2000)")
                            await asyncio.sleep(1.5)

                        # Extract listing cards
                        cards = await page.query_selector_all('li[data-aut-id="itemBox"]')
                        if not cards:
                            cards = await page.query_selector_all('[data-aut-id="itemBox"]')

                        for card in cards[:max_listings]:
                            try:
                                text = await card.inner_text()
                                link_el = await card.query_selector("a")
                                link = await link_el.get_attribute("href") if link_el else None
                                if link and not link.startswith("http"):
                                    link = f"https://www.olx.in{link}"

                                result = extract_property_from_text(
                                    text=text,
                                    source="olx",
                                    source_url=link,
                                    timestamp=datetime.utcnow().isoformat(),
                                )
                                if result:
                                    results.append(result)
                            except Exception:
                                continue

                    except Exception as e:
                        logger.error(f"OLX scrape error: {e}")

                await browser.close()

        except ImportError:
            logger.error("Playwright not installed for OLX scraping")

        return results

    async def scrape_quikr(self, max_listings: int = 30) -> List[Dict[str, Any]]:
        """Scrape Quikr classifieds property listings in Bangalore."""
        from app.pipeline.social_extractor import extract_property_from_text

        results = []
        try:
            from playwright.async_api import async_playwright
            async with async_playwright() as pw:
                browser = await pw.chromium.launch(headless=self.headless)
                page = await browser.new_page()

                for url in QUIKR_SEARCH_URLS:
                    try:
                        await page.goto(url, timeout=30000)
                        await asyncio.sleep(3)

                        cards = await page.query_selector_all('.snb-tile, .list_unit')

                        for card in cards[:max_listings]:
                            try:
                                text = await card.inner_text()
                                link_el = await card.query_selector("a")
                                link = await link_el.get_attribute("href") if link_el else None

                                result = extract_property_from_text(
                                    text=text,
                                    source="quikr_classifieds",
                                    source_url=link,
                                    timestamp=datetime.utcnow().isoformat(),
                                )
                                if result:
                                    results.append(result)
                            except Exception:
                                continue

                    except Exception as e:
                        logger.error(f"Quikr scrape error: {e}")

                await browser.close()

        except ImportError:
            logger.error("Playwright not installed for Quikr scraping")

        return results


# ═══════════════════════════════════════════════════
# Unified Social Crawl Orchestrator
# ═══════════════════════════════════════════════════

async def run_all_social_crawlers() -> Dict[str, Any]:
    """
    Run all social channel crawlers and save results.
    Returns combined stats from all platforms.
    """
    from app.database import AsyncSessionLocal
    from app.models.social import SocialListing, SocialSource, DataConfidence
    from app.pipeline.social_extractor import social_listing_fingerprint
    from sqlalchemy import select

    all_results = []
    platform_stats = {}

    # Reddit (no auth needed)
    try:
        reddit = RedditCrawler()
        reddit_results = await reddit.scrape_all(max_per_sub=10)
        all_results.extend(reddit_results)
        platform_stats["reddit"] = len(reddit_results)
    except Exception as e:
        logger.error(f"Reddit crawler failed: {e}")
        platform_stats["reddit"] = 0

    # Twitter (needs API key)
    try:
        twitter = TwitterCrawler()
        twitter_results = await twitter.search_all_queries(max_per_query=5)
        all_results.extend(twitter_results)
        platform_stats["twitter"] = len(twitter_results)
    except Exception as e:
        logger.error(f"Twitter crawler failed: {e}")
        platform_stats["twitter"] = 0

    # YouTube (needs API key)
    try:
        youtube = YouTubeCrawler()
        yt_results = await youtube.search_all(max_per_query=3)
        all_results.extend(yt_results)
        platform_stats["youtube"] = len(yt_results)
    except Exception as e:
        logger.error(f"YouTube crawler failed: {e}")
        platform_stats["youtube"] = 0

    # Save all to DB
    saved = 0
    duplicates = 0

    async with AsyncSessionLocal() as session:
        for data in all_results:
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
                duplicates += 1
                continue

            source_map = {
                "reddit": SocialSource.REDDIT,
                "twitter": SocialSource.TWITTER,
                "youtube": SocialSource.YOUTUBE,
                "instagram": SocialSource.INSTAGRAM,
                "olx": SocialSource.OLX,
                "quikr_classifieds": SocialSource.QUIKR_CLASSIFIEDS,
            }

            listing = SocialListing(
                id=str(uuid.uuid4()),
                source_platform=source_map.get(data.get("source", ""), SocialSource.OTHER),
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
            saved += 1

        await session.commit()

    return {
        "total_extracted": len(all_results),
        "saved": saved,
        "duplicates": duplicates,
        "by_platform": platform_stats,
    }
