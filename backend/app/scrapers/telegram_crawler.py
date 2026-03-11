"""
Telegram Group Monitoring Crawler.

Uses Telethon (user client library) to join and monitor public Bangalore
real estate Telegram groups and channels in real-time.

Setup:
  1. pip install telethon
  2. Create a Telegram API app at https://my.telegram.org
  3. Set env vars: TELEGRAM_API_ID, TELEGRAM_API_HASH, TELEGRAM_PHONE
  4. Run this module to start monitoring

Features:
  - Real-time message listening across multiple groups
  - NLP extraction of property details from unstructured text
  - Image/document download for OCR processing
  - Message deduplication
  - Spam filtering
  - Confidence scoring
"""
import os
import re
import asyncio
import uuid
from datetime import datetime
from typing import List, Optional, Dict, Any
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

# ── Default groups to monitor ────────────────────────────────
DEFAULT_TELEGRAM_GROUPS = [
    # Public Bangalore real estate groups (replace with actual group usernames)
    "bangalore_real_estate",
    "bangalore_property_buy_sell",
    "bangalore_flats_plots",
    "whitefield_properties",
    "sarjapur_road_real_estate",
    "electronic_city_homes",
    "hsr_layout_properties",
    "koramangala_flats",
    "bangalore_nri_property",
    "bangalore_plot_site_sale",
]


class TelegramCrawler:
    """
    Monitors Telegram groups for property listings using Telethon.
    """

    def __init__(
        self,
        api_id: Optional[int] = None,
        api_hash: Optional[str] = None,
        phone: Optional[str] = None,
        session_name: str = "realestate_bot",
    ):
        self.api_id = api_id or int(os.getenv("TELEGRAM_API_ID", "0"))
        self.api_hash = api_hash or os.getenv("TELEGRAM_API_HASH", "")
        self.phone = phone or os.getenv("TELEGRAM_PHONE", "")
        self.session_name = session_name
        self.client = None
        self._monitored_groups: List[str] = []
        self._running = False

    async def connect(self):
        """Initialize Telethon client and authenticate."""
        try:
            from telethon import TelegramClient
            self.client = TelegramClient(
                self.session_name,
                self.api_id,
                self.api_hash,
            )
            await self.client.start(phone=self.phone)
            me = await self.client.get_me()
            logger.info(f"Telegram connected as: {me.first_name} ({me.phone})")
            return True
        except ImportError:
            logger.error("Telethon not installed. Run: pip install telethon")
            return False
        except Exception as e:
            logger.error(f"Telegram connection failed: {e}")
            return False

    async def join_groups(self, groups: Optional[List[str]] = None):
        """Join specified Telegram groups."""
        if not self.client:
            return
        groups = groups or DEFAULT_TELEGRAM_GROUPS
        for group in groups:
            try:
                from telethon.tl.functions.channels import JoinChannelRequest
                entity = await self.client.get_entity(group)
                await self.client(JoinChannelRequest(entity))
                self._monitored_groups.append(group)
                logger.info(f"Joined Telegram group: {group}")
            except Exception as e:
                logger.warning(f"Could not join {group}: {e}")

    async def start_monitoring(self, callback=None):
        """
        Start real-time monitoring of all joined groups.
        Calls callback(extracted_data) for each valid property message.
        """
        if not self.client:
            logger.error("Client not connected")
            return

        from telethon import events

        @self.client.on(events.NewMessage(chats=self._monitored_groups))
        async def handler(event):
            await self._process_message(event, callback)

        self._running = True
        logger.info(f"Monitoring {len(self._monitored_groups)} Telegram groups...")
        await self.client.run_until_disconnected()

    async def _process_message(self, event, callback=None):
        """Process a single Telegram message through the extraction pipeline."""
        from app.pipeline.social_extractor import extract_property_from_text

        text = event.message.text or event.message.message or ""
        if not text or len(text.strip()) < 15:
            return

        # Get sender info
        sender = await event.get_sender()
        sender_name = ""
        if sender:
            sender_name = getattr(sender, 'first_name', '') or ''
            if getattr(sender, 'last_name', None):
                sender_name += f" {sender.last_name}"

        # Get group info
        chat = await event.get_chat()
        group_name = getattr(chat, 'title', '') or getattr(chat, 'username', '') or ''

        # Run extraction
        result = extract_property_from_text(
            text=text,
            source="telegram",
            source_group=group_name,
            source_url=f"https://t.me/{getattr(chat, 'username', '')}",
            posted_by=sender_name,
            timestamp=event.message.date.isoformat() if event.message.date else None,
        )

        if result is None:
            return  # spam or irrelevant

        # Add Telegram-specific metadata
        result["source_message_id"] = str(event.message.id)
        result["images"] = []

        # Check for media (photos/documents)
        if event.message.media:
            try:
                media_path = await event.message.download_media(
                    file=str(Path("downloads") / f"tg_{event.message.id}")
                )
                if media_path:
                    result["images"].append(media_path)
            except Exception as e:
                logger.debug(f"Media download failed: {e}")

        if callback:
            await callback(result)
        else:
            await self._save_to_db(result)

    async def _save_to_db(self, data: Dict[str, Any]):
        """Save extracted listing to database."""
        from app.database import AsyncSessionLocal
        from app.models.social import SocialListing, SocialSource, DataConfidence
        from app.pipeline.social_extractor import social_listing_fingerprint

        fp = social_listing_fingerprint(
            data.get("locality"),
            data.get("bhk_type"),
            data.get("area_sqft"),
            data.get("price"),
            data.get("contact_phone"),
        )

        async with AsyncSessionLocal() as session:
            # Check dedup
            from sqlalchemy import select
            existing = await session.execute(
                select(SocialListing).where(SocialListing.fingerprint == fp)
            )
            if existing.scalar_one_or_none():
                logger.debug(f"Duplicate social listing skipped: {fp[:12]}")
                return

            listing = SocialListing(
                id=str(uuid.uuid4()),
                source_platform=SocialSource.TELEGRAM,
                source_group=data.get("source_group", ""),
                source_url=data.get("source_url", ""),
                source_message_id=data.get("source_message_id"),
                posted_by=data.get("posted_by", ""),
                posted_at=datetime.fromisoformat(data["timestamp"]) if data.get("timestamp") else datetime.utcnow(),
                price=data.get("price"),
                area_sqft=data.get("area_sqft"),
                bhk_type=data.get("bhk_type"),
                property_type=data.get("property_type"),
                possession_status=data.get("possession_status"),
                locality=data.get("locality"),
                all_localities=data.get("localities", []),
                listed_by=data.get("listed_by", "unknown"),
                contact_name=data.get("posted_by", ""),
                contact_phone=data.get("contact_phone"),
                raw_text=data.get("raw_text", ""),
                extracted_data=data,
                images=data.get("images", []),
                confidence=DataConfidence(data.get("confidence", "low")),
                fingerprint=fp,
            )

            # Compute price_per_sqft
            if listing.price and listing.area_sqft:
                listing.price_per_sqft = round(listing.price / listing.area_sqft, 2)

            session.add(listing)
            await session.commit()
            logger.info(f"Saved Telegram listing: {listing.locality or 'unknown'} "
                        f"[{listing.confidence.value}] ₹{listing.price}")

    async def fetch_history(self, group: str, limit: int = 100, callback=None):
        """Fetch historical messages from a group (backfill)."""
        if not self.client:
            return
        try:
            entity = await self.client.get_entity(group)
            async for message in self.client.iter_messages(entity, limit=limit):
                if message.text:

                    class FakeEvent:
                        def __init__(self, msg, chat_entity):
                            self.message = msg
                            self._chat = chat_entity
                        async def get_sender(self):
                            return self.message.sender
                        async def get_chat(self):
                            return self._chat

                    fake = FakeEvent(message, entity)
                    await self._process_message(fake, callback)
        except Exception as e:
            logger.error(f"History fetch failed for {group}: {e}")

    async def disconnect(self):
        """Disconnect the Telegram client."""
        self._running = False
        if self.client:
            await self.client.disconnect()


# ── CLI entry point ──────────────────────────────────────────

async def main():
    crawler = TelegramCrawler()
    if await crawler.connect():
        await crawler.join_groups()
        await crawler.start_monitoring()


if __name__ == "__main__":
    asyncio.run(main())
