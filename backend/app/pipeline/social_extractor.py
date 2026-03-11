"""
Unified NLP extraction pipeline for parsing property details from
unstructured social media / messaging text.

Handles:
- Price patterns (₹50L, 50 lakhs, 1.2 cr, 1.2 crore, 12000000, 80L negotiable)
- Area patterns  (1200 sqft, 30x40, 30*40 site, 1200 sft, 2400 sq.ft, 1 guntha, 3 cents)
- BHK patterns   (2BHK, 2 BHK, 3bhk, 3 bedroom)
- Locality names  (matched against locality master table)
- Owner/broker    (infer from keywords in message text)
- Property type   (flat, apartment, villa, plot, site, house, row house, penthouse)
- Possession      (ready to move, under construction, new launch, possession 2027)
- Phone numbers   (Indian +91 / 10-digit patterns)
- Confidence scoring (high / medium / low)
"""
import re
from typing import Optional, List, Dict, Any


# ── Locality master list (Bangalore) ─────────────────────────
# Loaded dynamically, but default list for fast matching:
BANGALORE_LOCALITIES = [
    "Koramangala", "HSR Layout", "HSR", "Indiranagar", "Whitefield",
    "Electronic City", "Marathahalli", "Sarjapur Road", "Sarjapur",
    "Hebbal", "Yelahanka", "Hennur", "Devanahalli", "Thanisandra",
    "Bagalur", "Bellandur", "Varthur", "KR Puram", "JP Nagar",
    "Jayanagar", "Banashankari", "BTM Layout", "BTM", "Rajajinagar",
    "Malleshwaram", "Nagarbhavi", "Yeshwanthpur", "MG Road",
    "Ulsoor", "Bannerghatta Road", "Bannerghatta", "Kanakapura Road",
    "Hosa Road", "Begur", "Bommanahalli", "Brookefield", "ITPL",
    "Hoskote", "Jakkur", "Bellary Road", "Manyata Tech Park",
    "Kengeri", "Mysore Road", "Tumkur Road", "Domlur", "HAL",
    "CV Raman Nagar", "Banaswadi", "RT Nagar", "Vijayanagar",
    "Basavanagudi", "Wilson Garden", "Richmond Town", "Shivajinagar",
    "Mahadevapura", "Kadugodi", "Hoodi", "Kundalahalli",
    "Panathur", "Kadubeesanahalli", "Arekere", "Gottigere",
    "Hulimavu", "Akshayanagar", "Chandapura", "Anekal",
    "Attibele", "Jigani", "Bommasandra", "Narayanapura",
    "Ramamurthy Nagar", "Old Airport Road", "Kasturi Nagar",
    "Kalyan Nagar", "HBR Layout", "Sahakara Nagar",
    "Vidyaranyapura", "Rajarajeshwari Nagar", "RR Nagar",
    "Uttarahalli", "Kumaraswamy Layout", "Padmanabhanagar",
    "Banashankari Stage", "Girinagar", "Basaveshwaranagar",
    "Mahalakshmi Layout", "Peenya", "Dasarahalli",
]

# Pre-compile locality regex (case-insensitive word boundary match)
_locality_patterns: List[re.Pattern] = []


def _build_locality_patterns(localities: Optional[List[str]] = None):
    global _locality_patterns
    names = localities or BANGALORE_LOCALITIES
    _locality_patterns = [
        re.compile(r'\b' + re.escape(name) + r'\b', re.IGNORECASE)
        for name in sorted(names, key=len, reverse=True)  # longest first
    ]


_build_locality_patterns()


# ── Price extraction ─────────────────────────────────────────

_PRICE_PATTERNS = [
    # ₹ symbol patterns: ₹50L, ₹1.2Cr, ₹85 Lakhs
    re.compile(r'₹\s*([\d,.]+)\s*(cr(?:ore)?s?|c)\b', re.IGNORECASE),
    re.compile(r'₹\s*([\d,.]+)\s*(l(?:akh?)?s?|lac)\b', re.IGNORECASE),
    re.compile(r'₹\s*([\d,.]+)\s*(?:k)\b', re.IGNORECASE),
    re.compile(r'₹\s*([\d,.]+)', re.IGNORECASE),

    # Rs / INR patterns
    re.compile(r'(?:Rs\.?|INR)\s*([\d,.]+)\s*(cr(?:ore)?s?|c)\b', re.IGNORECASE),
    re.compile(r'(?:Rs\.?|INR)\s*([\d,.]+)\s*(l(?:akh?)?s?|lac)\b', re.IGNORECASE),
    re.compile(r'(?:Rs\.?|INR)\s*([\d,.]+)', re.IGNORECASE),

    # Number + unit: 50L, 1.2Cr, 85 lakhs, 50 lacs
    re.compile(r'([\d,.]+)\s*(cr(?:ore)?s?)\b', re.IGNORECASE),
    re.compile(r'([\d,.]+)\s*(l(?:akh?)?s?|lac(?:s)?)\b', re.IGNORECASE),
]


def extract_price(text: str) -> Optional[float]:
    """Extract price from text, return value in absolute INR (not lakhs/crores)."""
    for pat in _PRICE_PATTERNS:
        m = pat.search(text)
        if m:
            try:
                num_str = m.group(1).replace(",", "")
                num = float(num_str)
                if m.lastindex and m.lastindex >= 2:
                    unit = m.group(2).lower()
                    if unit.startswith("cr") or unit == "c":
                        return num * 1_00_00_000
                    elif unit.startswith("l") or unit.startswith("lac"):
                        return num * 1_00_000
                    elif unit == "k":
                        return num * 1000
                # Plain number — if > 10000, treat as absolute
                if num >= 10_00_000:
                    return num
                return None  # ambiguous small number
            except (ValueError, IndexError):
                continue
    return None


# ── Area extraction ──────────────────────────────────────────

_AREA_PATTERNS = [
    # DIMxDIM format: 30x40, 30*40, 30 x 40
    re.compile(r'(\d+)\s*[x×*]\s*(\d+)\s*(?:site|plot|ft)?', re.IGNORECASE),
    # Sqft patterns: 1200 sqft, 1200 sft, 1200 sq.ft, 1200 sq ft
    re.compile(r'([\d,.]+)\s*(?:sq\.?\s*ft|sft|sqft|square\s*feet)', re.IGNORECASE),
    # Guntha / cents (Karnataka land units)
    re.compile(r'([\d,.]+)\s*(?:guntha|gunta)', re.IGNORECASE),
    re.compile(r'([\d,.]+)\s*(?:cents?)\b', re.IGNORECASE),
    # Acres
    re.compile(r'([\d,.]+)\s*(?:acres?)\b', re.IGNORECASE),
]

_GUNTHA_TO_SQFT = 1089
_CENT_TO_SQFT = 435.6
_ACRE_TO_SQFT = 43560


def extract_area(text: str) -> Optional[float]:
    """Extract area in sqft from text."""
    for i, pat in enumerate(_AREA_PATTERNS):
        m = pat.search(text)
        if m:
            try:
                if i == 0:  # DxD pattern
                    return float(m.group(1)) * float(m.group(2))
                num = float(m.group(1).replace(",", ""))
                if i == 1:  # sqft
                    return num
                elif i == 2:  # guntha
                    return num * _GUNTHA_TO_SQFT
                elif i == 3:  # cents
                    return num * _CENT_TO_SQFT
                elif i == 4:  # acres
                    return num * _ACRE_TO_SQFT
            except (ValueError, IndexError):
                continue
    return None


# ── BHK extraction ───────────────────────────────────────────

_BHK_PATTERN = re.compile(
    r'(\d)\s*(?:bhk|BHK|Bhk|bedroom|bed\s*room|br)\b',
    re.IGNORECASE,
)


def extract_bhk(text: str) -> Optional[str]:
    """Return e.g. '2 BHK' or None."""
    m = _BHK_PATTERN.search(text)
    if m:
        n = int(m.group(1))
        if 1 <= n <= 9:
            return f"{n} BHK"
    return None


# ── Locality extraction ──────────────────────────────────────

def extract_localities(text: str) -> List[str]:
    """Return all matched Bangalore locality names (canonical)."""
    found = []
    for pat in _locality_patterns:
        if pat.search(text):
            # Return the pattern's original locality name
            name = pat.pattern.replace(r'\b', '').replace('\\', '')
            if name not in found:
                found.append(name)
    return found


# ── Property type extraction ─────────────────────────────────

_PROPTYPE_MAP = [
    (re.compile(r'\b(?:apartment|flat)\b', re.I), "apartment"),
    (re.compile(r'\b(?:villa|villas)\b', re.I), "villa"),
    (re.compile(r'\b(?:independent\s*house|ind\.?\s*house)\b', re.I), "independent_house"),
    (re.compile(r'\b(?:plot|site|land)\b', re.I), "plot"),
    (re.compile(r'\b(?:penthouse|pent\s*house)\b', re.I), "penthouse"),
    (re.compile(r'\b(?:row\s*house|rowhouse|townhouse)\b', re.I), "row_house"),
    (re.compile(r'\b(?:studio)\b', re.I), "studio"),
]


def extract_property_type(text: str) -> Optional[str]:
    for pat, ptype in _PROPTYPE_MAP:
        if pat.search(text):
            return ptype
    return None


# ── Possession status extraction ─────────────────────────────

_POSSESSION_MAP = [
    (re.compile(r'\b(?:ready\s*to\s*move|rtm|immediate\s*possess)', re.I), "ready_to_move"),
    (re.compile(r'\b(?:under\s*construct|uc|ongoing)\b', re.I), "under_construction"),
    (re.compile(r'\b(?:new\s*launch|pre[- ]?launch|upcoming)\b', re.I), "upcoming"),
    (re.compile(r'\bpossession\s*(?:by\s*)?20\d{2}\b', re.I), "under_construction"),
]


def extract_possession(text: str) -> Optional[str]:
    for pat, status in _POSSESSION_MAP:
        if pat.search(text):
            return status
    return None


# ── Owner vs Broker inference ────────────────────────────────

_OWNER_KEYWORDS = re.compile(
    r'\b(?:direct\s*owner|owner\s*sell|no\s*broker|no\s*agent|'
    r'owner\s*direct|self\s*own|my\s*(?:flat|house|plot|property)|'
    r'i\s*am\s*(?:the\s*)?owner)\b',
    re.IGNORECASE,
)

_BROKER_KEYWORDS = re.compile(
    r'\b(?:agent|broker|dealer|realtor|consultant|'
    r'call\s*(?:me\s*)?for\s*(?:more\s*)?details|'
    r'multiple\s*options|many\s*properties|'
    r'we\s*have|property\s*consultant)\b',
    re.IGNORECASE,
)


def infer_listed_by(text: str) -> str:
    """Return 'owner', 'broker', or 'unknown'."""
    if _OWNER_KEYWORDS.search(text):
        return "owner"
    if _BROKER_KEYWORDS.search(text):
        return "broker"
    return "unknown"


# ── Phone number extraction ──────────────────────────────────

_PHONE_PATTERN = re.compile(
    r'(?:\+91[\s-]?)?\b([6-9]\d{4}[\s.-]?\d{5})\b'
)


def extract_phone_numbers(text: str) -> List[str]:
    """Extract Indian mobile numbers."""
    matches = _PHONE_PATTERN.findall(text)
    cleaned = []
    for m in matches:
        digits = re.sub(r'[\s.\-]', '', m)
        if len(digits) == 10 and digits[0] in '6789':
            cleaned.append(digits)
    return list(set(cleaned))


# ── Spam / irrelevant detection ──────────────────────────────

_SPAM_PATTERNS = [
    re.compile(r'\b(?:good\s*morning|happy\s*(?:diwali|christmas|new\s*year|birthday))', re.I),
    re.compile(r'\b(?:join\s*(?:my|our)\s*group|forward\s*this|share\s*this)\b', re.I),
    re.compile(r'\b(?:loan\s*(?:available|offer)|home\s*loan\s*\d)', re.I),
    re.compile(r'^(?:hi|hello|ok|thanks|thank\s*you|good|nice)[\s!.]*$', re.I),
]

_PROPERTY_SIGNAL_PATTERNS = [
    re.compile(r'\b(?:bhk|sqft|sft|sq\.?\s*ft|plot|flat|apartment|villa|'
               r'property|for\s*sale|sell|rent|crore|lakh|lac)\b', re.I),
    re.compile(r'₹|Rs\.?|INR', re.I),
    re.compile(r'\d+\s*[x×*]\s*\d+', re.I),
]


def is_spam(text: str) -> bool:
    """Return True if the message looks like spam / off-topic."""
    if not text or len(text.strip()) < 10:
        return True
    for pat in _SPAM_PATTERNS:
        if pat.search(text):
            return True
    # No property signals at all
    has_signal = any(p.search(text) for p in _PROPERTY_SIGNAL_PATTERNS)
    if not has_signal:
        return True
    return False


# ── Confidence scoring ───────────────────────────────────────

def compute_confidence(
    price: Optional[float],
    localities: List[str],
    area: Optional[float],
) -> str:
    """
    High   — price + location + area all present
    Medium — at least 2 of 3 key fields
    Low    — only 1 or 0
    """
    fields_present = sum([
        price is not None,
        len(localities) > 0,
        area is not None,
    ])
    if fields_present >= 3:
        return "high"
    elif fields_present >= 2:
        return "medium"
    else:
        return "low"


# ── Full extraction pipeline ─────────────────────────────────

def extract_property_from_text(
    text: str,
    source: str = "unknown",
    source_group: str = "",
    source_url: str = "",
    posted_by: str = "",
    timestamp: Optional[str] = None,
    extra_localities: Optional[List[str]] = None,
) -> Optional[Dict[str, Any]]:
    """
    Run the full extraction pipeline on unstructured text.
    Returns a dict with all extracted fields + confidence, or None if spam.
    """
    if is_spam(text):
        return None

    # Rebuild patterns if extra localities provided
    if extra_localities:
        _build_locality_patterns(BANGALORE_LOCALITIES + extra_localities)

    price = extract_price(text)
    area = extract_area(text)
    bhk = extract_bhk(text)
    locs = extract_localities(text)
    prop_type = extract_property_type(text)
    possession = extract_possession(text)
    listed_by = infer_listed_by(text)
    phones = extract_phone_numbers(text)
    confidence = compute_confidence(price, locs, area)

    return {
        "price": price,
        "area_sqft": area,
        "bhk_type": bhk,
        "localities": locs,
        "locality": locs[0] if locs else None,
        "property_type": prop_type,
        "possession_status": possession,
        "listed_by": listed_by,
        "phone_numbers": phones,
        "contact_phone": phones[0] if phones else None,
        "confidence": confidence,
        "raw_text": text[:2000],  # truncate
        "source_platform": source,
        "source_group": source_group,
        "source_url": source_url,
        "posted_by": posted_by,
        "timestamp": timestamp,
    }


# ── Deduplication helper ─────────────────────────────────────

def social_listing_fingerprint(
    locality: Optional[str],
    bhk: Optional[str],
    area: Optional[float],
    price: Optional[float],
    phone: Optional[str],
) -> str:
    """Generate a fingerprint for dedup of social listings."""
    import hashlib
    parts = [
        (locality or "").lower().strip(),
        (bhk or "").strip(),
        str(int(area)) if area else "",
        str(int(price / 100000)) if price else "",  # round to lakhs
        (phone or "")[-6:],  # last 6 digits
    ]
    raw = "|".join(parts)
    return hashlib.sha256(raw.encode()).hexdigest()[:48]
