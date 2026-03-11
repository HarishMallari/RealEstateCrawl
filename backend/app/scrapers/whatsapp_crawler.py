"""
WhatsApp Group Data Ingestion.

Supports three approaches:
  A) WhatsApp Web Automation via whatsapp-web.js / Baileys (primary)
  B) WhatsApp Business API integration (if available)
  C) Manual Chat Export upload + parsing (.txt files)

Option C is always available as a compliant fallback.

Legal Notice:
  WhatsApp automation may violate WhatsApp's Terms of Service.
  The manual chat export option (Option C) is the recommended
  compliant alternative. Use automated approaches at your own risk.
"""
import re
import uuid
import logging
from datetime import datetime
from typing import List, Optional, Dict, Any
from pathlib import Path

logger = logging.getLogger(__name__)


# ── WhatsApp Chat Export Parser (Option C — Always Available) ─

# WhatsApp export format patterns:
# Android: "DD/MM/YYYY, HH:MM - Name: Message"
# iOS:     "[DD/MM/YYYY, HH:MM:SS] Name: Message"
_WA_LINE_PATTERN_ANDROID = re.compile(
    r'^(\d{1,2}/\d{1,2}/\d{2,4}),?\s+(\d{1,2}:\d{2}(?::\d{2})?)\s*(?:am|pm|AM|PM)?\s*[-–]\s*'
    r'([^:]+?):\s*(.*)',
    re.DOTALL,
)

_WA_LINE_PATTERN_IOS = re.compile(
    r'^\[(\d{1,2}/\d{1,2}/\d{2,4}),?\s+(\d{1,2}:\d{2}(?::\d{2})?)\s*(?:am|pm|AM|PM)?\]\s*'
    r'([^:]+?):\s*(.*)',
    re.DOTALL,
)

# System messages to skip
_WA_SYSTEM_PATTERNS = [
    re.compile(r'Messages and calls are end-to-end encrypted', re.I),
    re.compile(r'created group', re.I),
    re.compile(r'added you', re.I),
    re.compile(r'changed the subject', re.I),
    re.compile(r'changed the group', re.I),
    re.compile(r'changed this group', re.I),
    re.compile(r'left$', re.I),
    re.compile(r'joined using', re.I),
    re.compile(r'<Media omitted>', re.I),
    re.compile(r'image omitted', re.I),
    re.compile(r'video omitted', re.I),
    re.compile(r'document omitted', re.I),
    re.compile(r'audio omitted', re.I),
    re.compile(r'sticker omitted', re.I),
    re.compile(r'GIF omitted', re.I),
    re.compile(r'contact card omitted', re.I),
    re.compile(r'location:', re.I),
    re.compile(r'This message was deleted', re.I),
    re.compile(r'You deleted this message', re.I),
    re.compile(r'Missed voice call', re.I),
    re.compile(r'Missed video call', re.I),
]


def _parse_wa_date(date_str: str, time_str: str) -> Optional[datetime]:
    """Parse WhatsApp date/time from various formats."""
    # Normalize
    date_str = date_str.strip()
    time_str = time_str.strip().upper()

    formats = [
        f"{date_str} {time_str}",
    ]

    date_patterns = [
        "%d/%m/%Y %H:%M:%S",
        "%d/%m/%Y %H:%M",
        "%d/%m/%y %H:%M:%S",
        "%d/%m/%y %H:%M",
        "%m/%d/%Y %H:%M:%S",
        "%m/%d/%Y %H:%M",
        "%m/%d/%y %H:%M:%S",
        "%m/%d/%y %H:%M",
        "%d/%m/%Y %I:%M %p",
        "%d/%m/%y %I:%M %p",
        "%m/%d/%Y %I:%M %p",
    ]

    combined = f"{date_str} {time_str}"
    for fmt in date_patterns:
        try:
            return datetime.strptime(combined, fmt)
        except ValueError:
            continue
    return None


def _is_system_message(text: str) -> bool:
    return any(p.search(text) for p in _WA_SYSTEM_PATTERNS)


def parse_whatsapp_export(file_content: str, group_name: str = "WhatsApp Export") -> List[Dict[str, Any]]:
    """
    Parse a WhatsApp chat export .txt file.
    Returns list of {sender, timestamp, text} dicts for property-related messages.
    """
    messages = []
    current_msg = None

    for line in file_content.split('\n'):
        line = line.strip()
        if not line:
            continue

        # Try Android format first, then iOS
        match = _WA_LINE_PATTERN_ANDROID.match(line) or _WA_LINE_PATTERN_IOS.match(line)

        if match:
            # Save previous message
            if current_msg:
                messages.append(current_msg)

            date_str = match.group(1)
            time_str = match.group(2)
            sender = match.group(3).strip()
            text = match.group(4).strip()

            ts = _parse_wa_date(date_str, time_str)

            current_msg = {
                "sender": sender,
                "timestamp": ts.isoformat() if ts else None,
                "text": text,
            }
        elif current_msg:
            # Continuation of previous message
            current_msg["text"] += f"\n{line}"

    # Don't forget the last message
    if current_msg:
        messages.append(current_msg)

    # Filter: skip system messages and extract property listings
    from app.pipeline.social_extractor import extract_property_from_text

    results = []
    for msg in messages:
        if _is_system_message(msg["text"]):
            continue

        extracted = extract_property_from_text(
            text=msg["text"],
            source="whatsapp",
            source_group=group_name,
            posted_by=msg["sender"],
            timestamp=msg["timestamp"],
        )

        if extracted is not None:
            extracted["source_message_id"] = None
            results.append(extracted)

    return results


async def process_whatsapp_export(
    file_content: str,
    group_name: str = "WhatsApp Export",
) -> Dict[str, Any]:
    """
    Process a WhatsApp chat export and save extracted listings to DB.
    Returns summary stats.
    """
    from app.database import AsyncSessionLocal
    from app.models.social import SocialListing, SocialSource, DataConfidence
    from app.pipeline.social_extractor import social_listing_fingerprint
    from sqlalchemy import select

    extracted = parse_whatsapp_export(file_content, group_name)

    stats = {
        "total_messages_parsed": 0,
        "property_messages_found": len(extracted),
        "saved": 0,
        "duplicates_skipped": 0,
        "by_confidence": {"high": 0, "medium": 0, "low": 0},
    }

    async with AsyncSessionLocal() as session:
        for data in extracted:
            stats["total_messages_parsed"] += 1

            fp = social_listing_fingerprint(
                data.get("locality"),
                data.get("bhk_type"),
                data.get("area_sqft"),
                data.get("price"),
                data.get("contact_phone"),
            )

            # Check dedup
            existing = await session.execute(
                select(SocialListing).where(SocialListing.fingerprint == fp)
            )
            if existing.scalar_one_or_none():
                stats["duplicates_skipped"] += 1
                continue

            listing = SocialListing(
                id=str(uuid.uuid4()),
                source_platform=SocialSource.WHATSAPP,
                source_group=group_name,
                posted_by=data.get("posted_by", ""),
                posted_at=datetime.fromisoformat(data["timestamp"]) if data.get("timestamp") else None,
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
                confidence=DataConfidence(data.get("confidence", "low")),
                fingerprint=fp,
            )

            if listing.price and listing.area_sqft:
                listing.price_per_sqft = round(listing.price / listing.area_sqft, 2)

            session.add(listing)
            stats["saved"] += 1
            stats["by_confidence"][data.get("confidence", "low")] += 1

        await session.commit()

    return stats


# ── WhatsApp Web Automation (Option A) ───────────────────────

class WhatsAppWebCrawler:
    """
    WhatsApp Web automation using whatsapp-web.js (Node.js) via subprocess.

    This launches a Node.js child process that connects to WhatsApp Web,
    monitors configured groups, and sends extracted messages back via stdout.

    Prerequisites:
      - Node.js installed
      - npm install whatsapp-web.js qrcode-terminal
      - First run requires QR code scan

    LEGAL NOTICE: This may violate WhatsApp Terms of Service.
    Use the manual chat export option as a compliant alternative.
    """

    def __init__(self, groups: Optional[List[str]] = None):
        self.target_groups = groups or [
            "Bangalore Property Deals",
            "Bangalore Real Estate",
            "HSR Layout Properties",
            "Whitefield Flats",
            "Sarjapur Road Properties",
            "NRI Bangalore Property",
            "Bangalore Plot Sale",
        ]
        self._process = None

    async def start(self, callback=None):
        """
        Start WhatsApp Web monitoring.
        This creates a Node.js script and runs it as a subprocess.
        """
        import asyncio
        import json

        # Generate the Node.js monitoring script
        script_path = Path(__file__).parent / "_wa_monitor.js"
        script_content = self._generate_node_script()

        with open(script_path, "w") as f:
            f.write(script_content)

        logger.info("Starting WhatsApp Web monitor... Scan QR code if prompted.")

        # Run Node.js script
        self._process = await asyncio.create_subprocess_exec(
            "node", str(script_path),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        # Read messages from stdout
        while self._process.returncode is None:
            line = await self._process.stdout.readline()
            if not line:
                break
            try:
                msg_data = json.loads(line.decode().strip())
                if msg_data.get("type") == "message":
                    await self._handle_message(msg_data, callback)
                elif msg_data.get("type") == "qr":
                    logger.info(f"QR Code: {msg_data.get('qr', 'check terminal')}")
                elif msg_data.get("type") == "ready":
                    logger.info("WhatsApp Web connected!")
            except json.JSONDecodeError:
                pass

    async def _handle_message(self, msg_data: Dict, callback=None):
        """Process incoming WhatsApp message."""
        from app.pipeline.social_extractor import extract_property_from_text

        text = msg_data.get("body", "")
        if not text or len(text) < 15:
            return

        result = extract_property_from_text(
            text=text,
            source="whatsapp",
            source_group=msg_data.get("group_name", ""),
            posted_by=msg_data.get("sender", ""),
            timestamp=msg_data.get("timestamp"),
        )

        if result and callback:
            await callback(result)

    def _generate_node_script(self) -> str:
        """Generate the Node.js WhatsApp Web monitoring script."""
        groups_json = str(self.target_groups).replace("'", '"')
        return f"""
const {{ Client, LocalAuth }} = require('whatsapp-web.js');
const qrcode = require('qrcode-terminal');

const TARGET_GROUPS = {groups_json};
const PROPERTY_KEYWORDS = /bhk|sqft|sft|plot|flat|apartment|villa|crore|lakh|lac|sale|rent|₹|rs\\.|inr/i;

const client = new Client({{
    authStrategy: new LocalAuth(),
    puppeteer: {{ headless: true }}
}});

client.on('qr', (qr) => {{
    qrcode.generate(qr, {{ small: true }});
    console.log(JSON.stringify({{ type: 'qr', qr: qr }}));
}});

client.on('ready', () => {{
    console.log(JSON.stringify({{ type: 'ready' }}));
}});

client.on('message', async (msg) => {{
    try {{
        const chat = await msg.getChat();
        if (!chat.isGroup) return;
        const groupName = chat.name || '';
        const isTarget = TARGET_GROUPS.some(g =>
            groupName.toLowerCase().includes(g.toLowerCase())
        );
        if (!isTarget && !PROPERTY_KEYWORDS.test(msg.body)) return;
        const contact = await msg.getContact();
        console.log(JSON.stringify({{
            type: 'message',
            body: msg.body,
            sender: contact.pushname || contact.number || '',
            group_name: groupName,
            timestamp: new Date(msg.timestamp * 1000).toISOString(),
            has_media: msg.hasMedia
        }}));
    }} catch(e) {{}}
}});

client.initialize();
"""

    async def stop(self):
        if self._process:
            self._process.terminate()
