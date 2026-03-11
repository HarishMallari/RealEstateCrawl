"""
Data cleaning and normalization pipeline.
Transforms raw scraped data into clean Property records.
"""
import re
from datetime import datetime
from typing import Optional, Dict, Any
from loguru import logger

from app.models.property import (
    PropertyType, FurnishingStatus, PossessionStatus,
    ListingType, BangaloreZone, Platform
)
from app.pipeline.locality_normalizer import get_normalizer
from app.pipeline.area_parser import get_area_parser


class DataCleaner:
    """Cleans and normalizes raw scraped property data into structured format."""

    # BHK normalization
    BHK_PATTERNS = [
        (re.compile(r'(\d)\s*bhk', re.I), lambda m: f"{m.group(1)}BHK"),
        (re.compile(r'(\d)\s*bed(?:room)?s?', re.I), lambda m: f"{m.group(1)}BHK"),
        (re.compile(r'studio', re.I), lambda m: "1RK"),
        (re.compile(r'(\d)\s*rk', re.I), lambda m: f"{m.group(1)}RK"),
    ]

    # Property type mapping
    PROPERTY_TYPE_MAP = {
        "apartment": PropertyType.APARTMENT,
        "flat": PropertyType.APARTMENT,
        "residential apartment": PropertyType.APARTMENT,
        "villa": PropertyType.VILLA,
        "independent villa": PropertyType.VILLA,
        "independent house": PropertyType.INDEPENDENT_HOUSE,
        "individual house": PropertyType.INDEPENDENT_HOUSE,
        "builder floor": PropertyType.INDEPENDENT_HOUSE,
        "plot": PropertyType.PLOT,
        "residential plot": PropertyType.PLOT,
        "residential land": PropertyType.PLOT,
        "land": PropertyType.PLOT,
        "penthouse": PropertyType.PENTHOUSE,
        "row house": PropertyType.ROW_HOUSE,
        "rowhouse": PropertyType.ROW_HOUSE,
        "studio": PropertyType.STUDIO,
        "studio apartment": PropertyType.STUDIO,
    }

    # Furnishing status
    FURNISHING_MAP = {
        "unfurnished": FurnishingStatus.UNFURNISHED,
        "un-furnished": FurnishingStatus.UNFURNISHED,
        "semi-furnished": FurnishingStatus.SEMI_FURNISHED,
        "semi furnished": FurnishingStatus.SEMI_FURNISHED,
        "semi": FurnishingStatus.SEMI_FURNISHED,
        "fully furnished": FurnishingStatus.FULLY_FURNISHED,
        "fully-furnished": FurnishingStatus.FULLY_FURNISHED,
        "furnished": FurnishingStatus.FULLY_FURNISHED,
    }

    # Facing directions
    FACING_MAP = {
        "east": "East", "e": "East",
        "west": "West", "w": "West",
        "north": "North", "n": "North",
        "south": "South", "s": "South",
        "north-east": "North-East", "ne": "North-East",
        "north-west": "North-West", "nw": "North-West",
        "south-east": "South-East", "se": "South-East",
        "south-west": "South-West", "sw": "South-West",
    }

    COMMON_AMENITIES = {
        "parking", "gym", "swimming pool", "pool", "clubhouse", "club house",
        "power backup", "lift", "elevator", "security", "24x7 security",
        "children play area", "park", "garden", "jogging track",
        "indoor games", "intercom", "piped gas", "rain water harvesting",
        "fire safety", "visitor parking", "maintenance staff",
        "cctv", "gated community", "sports facility", "multipurpose hall",
    }

    def __init__(self):
        self.normalizer = get_normalizer()
        self.area_parser = get_area_parser()

    def clean(self, raw_data: Dict[str, Any], platform: Platform) -> Dict[str, Any]:
        """
        Clean and normalize raw scraped data into a structured property dict.

        Args:
            raw_data: Raw scraped data dict from a platform scraper
            platform: Source platform enum

        Returns:
            Cleaned property data dict ready for Property model
        """
        cleaned = {}

        # Price
        cleaned["price"] = self._clean_price(raw_data)
        cleaned["listing_type"] = self._clean_listing_type(raw_data)

        # Areas
        areas = self._clean_areas(raw_data)
        cleaned.update(areas)

        # Price per sqft
        primary_area = (
            areas.get("super_buildup_area_sqft")
            or areas.get("carpet_area_sqft")
            or areas.get("plot_size_sqft")
        )
        cleaned["price_per_sqft"] = self.area_parser.compute_price_per_sqft(
            cleaned["price"], primary_area
        )

        # Location
        location = self._clean_location(raw_data)
        cleaned.update(location)

        # Property details
        cleaned["bhk_type"] = self._clean_bhk(raw_data)
        cleaned["property_type"] = self._clean_property_type(raw_data)
        cleaned["furnishing"] = self._clean_furnishing(raw_data)
        cleaned["possession_status"] = self._clean_possession(raw_data)
        cleaned["facing"] = self._clean_facing(raw_data)

        # Floor info
        cleaned.update(self._clean_floor(raw_data))

        # Builder & RERA
        cleaned["builder_name"] = self._clean_string(raw_data.get("builder_name") or raw_data.get("builder"))
        cleaned["project_name"] = self._clean_string(raw_data.get("project_name") or raw_data.get("project"))
        cleaned["rera_id"] = self._clean_string(raw_data.get("rera_id") or raw_data.get("rera_number"))
        cleaned["rera_registered"] = bool(cleaned["rera_id"])

        # Amenities
        cleaned["amenities"] = self._clean_amenities(raw_data)
        cleaned["nearby_landmarks"] = raw_data.get("nearby_landmarks", {})
        cleaned["description"] = self._clean_string(raw_data.get("description"))

        # Source
        cleaned["primary_source"] = platform
        cleaned["source_url"] = raw_data.get("url") or raw_data.get("source_url")
        cleaned["listing_date"] = self._parse_date(raw_data.get("listing_date") or raw_data.get("posted_date"))

        return cleaned

    def _clean_price(self, raw: Dict) -> Optional[float]:
        """Clean and normalize price."""
        price = raw.get("price")
        if isinstance(price, (int, float)) and price > 0:
            return float(price)
        if isinstance(price, str):
            return self.area_parser.parse_price(price)
        # Try alternate fields
        for field in ["total_price", "asking_price", "expected_price"]:
            val = raw.get(field)
            if val:
                if isinstance(val, (int, float)):
                    return float(val)
                return self.area_parser.parse_price(str(val))
        return None

    def _clean_listing_type(self, raw: Dict) -> ListingType:
        """Determine if sale, rent, or resale."""
        lt = str(raw.get("listing_type", "") or raw.get("transaction_type", "")).lower()
        if "rent" in lt:
            return ListingType.RENT
        if "resale" in lt:
            return ListingType.RESALE
        return ListingType.SALE

    def _clean_areas(self, raw: Dict) -> Dict[str, Optional[float]]:
        """Extract and normalize area measurements."""
        result = {
            "plot_size_sqft": None,
            "carpet_area_sqft": None,
            "super_buildup_area_sqft": None,
        }

        # Direct fields
        for field, key in [
            ("plot_size", "plot_size_sqft"),
            ("plot_area", "plot_size_sqft"),
            ("land_area", "plot_size_sqft"),
            ("carpet_area", "carpet_area_sqft"),
            ("super_buildup_area", "super_buildup_area_sqft"),
            ("super_built_up_area", "super_buildup_area_sqft"),
            ("built_up_area", "super_buildup_area_sqft"),
            ("builtup_area", "super_buildup_area_sqft"),
        ]:
            val = raw.get(field)
            if val and result[key] is None:
                if isinstance(val, (int, float)):
                    result[key] = float(val)
                elif isinstance(val, str):
                    parsed = self.area_parser.parse_area(val)
                    if parsed:
                        result[key] = parsed["value_sqft"]

        # Try parsing from description if no area found
        if all(v is None for v in result.values()):
            desc = raw.get("description", "")
            if desc:
                parsed_areas = self.area_parser.parse_all_areas(desc)
                for key, val in parsed_areas.items():
                    if val is not None and result[key] is None:
                        result[key] = val

        return result

    def _clean_location(self, raw: Dict) -> Dict:
        """Clean and normalize location data."""
        locality_raw = (
            raw.get("locality")
            or raw.get("location")
            or raw.get("area")
            or raw.get("sub_locality")
            or ""
        )

        canonical_name, zone, confidence = self.normalizer.normalize(locality_raw)

        result = {
            "address": self._clean_string(raw.get("address", "")),
            "latitude": self._clean_float(raw.get("latitude")),
            "longitude": self._clean_float(raw.get("longitude")),
        }

        if canonical_name and confidence >= 0.7:
            result["_locality_canonical"] = canonical_name
            result["zone"] = BangaloreZone(zone) if zone else None
            result["_locality_confidence"] = confidence
        else:
            result["_locality_canonical"] = None
            result["zone"] = self._infer_zone(locality_raw)
            result["_locality_confidence"] = 0.0

        return result

    def _infer_zone(self, locality: str) -> Optional[BangaloreZone]:
        """Try to infer zone from locality text when normalization fails."""
        if not locality:
            return None
        text = locality.lower()
        east_markers = ["whitefield", "marathahalli", "varthur", "kr puram", "sarjapur",
                       "bellandur", "indiranagar", "ulsoor", "old airport"]
        west_markers = ["rajajinagar", "malleshwaram", "yeshwanthpur", "nagarbhavi",
                       "vijayanagar", "basaveshwara"]
        north_markers = ["hebbal", "yelahanka", "devanahalli", "hennur", "thanisandra",
                        "bagalur", "jakkur", "sahakara nagar"]
        south_markers = ["electronic city", "jp nagar", "jayanagar", "bannerghatta",
                        "hsr layout", "btm", "koramangala", "banashankari", "kanakapura"]

        for marker in east_markers:
            if marker in text:
                return BangaloreZone.EAST
        for marker in west_markers:
            if marker in text:
                return BangaloreZone.WEST
        for marker in north_markers:
            if marker in text:
                return BangaloreZone.NORTH
        for marker in south_markers:
            if marker in text:
                return BangaloreZone.SOUTH

        return None

    def _clean_bhk(self, raw: Dict) -> Optional[str]:
        """Normalize BHK type."""
        bhk = raw.get("bhk_type") or raw.get("bhk") or raw.get("bedroom") or ""
        if isinstance(bhk, (int, float)):
            return f"{int(bhk)}BHK"
        bhk_str = str(bhk)
        for pattern, formatter in self.BHK_PATTERNS:
            match = pattern.search(bhk_str)
            if match:
                return formatter(match)
        return None

    def _clean_property_type(self, raw: Dict) -> Optional[PropertyType]:
        """Normalize property type."""
        pt = str(raw.get("property_type", "") or raw.get("type", "")).lower().strip()
        return self.PROPERTY_TYPE_MAP.get(pt, PropertyType.OTHER if pt else None)

    def _clean_furnishing(self, raw: Dict) -> FurnishingStatus:
        """Normalize furnishing status."""
        f = str(raw.get("furnishing") or raw.get("furnishing_status") or "").lower().strip()
        return self.FURNISHING_MAP.get(f, FurnishingStatus.UNKNOWN)

    def _clean_possession(self, raw: Dict) -> PossessionStatus:
        """Normalize possession status."""
        p = str(raw.get("possession_status") or raw.get("possession") or raw.get("availability") or "").lower()
        if "ready" in p or "immediate" in p:
            return PossessionStatus.READY_TO_MOVE
        if "under" in p or "construction" in p:
            return PossessionStatus.UNDER_CONSTRUCTION
        if "upcoming" in p or any(month in p for month in ["jan", "feb", "mar", "apr", "may", "jun",
                                                            "jul", "aug", "sep", "oct", "nov", "dec"]):
            return PossessionStatus.UPCOMING
        return PossessionStatus.UNKNOWN

    def _clean_facing(self, raw: Dict) -> Optional[str]:
        """Normalize facing direction."""
        f = str(raw.get("facing") or "").lower().strip()
        return self.FACING_MAP.get(f)

    def _clean_floor(self, raw: Dict) -> Dict:
        """Extract floor number and total floors."""
        result = {"floor_number": None, "total_floors": None}

        floor = raw.get("floor_number") or raw.get("floor")
        total = raw.get("total_floors") or raw.get("total_floor")

        if isinstance(floor, (int, float)):
            result["floor_number"] = int(floor)
        elif isinstance(floor, str):
            match = re.search(r'(\d+)', floor)
            if match:
                result["floor_number"] = int(match.group(1))

        if isinstance(total, (int, float)):
            result["total_floors"] = int(total)
        elif isinstance(total, str):
            match = re.search(r'(\d+)', total)
            if match:
                result["total_floors"] = int(match.group(1))

        # Try "3 out of 10" or "3/10" pattern
        floor_text = str(raw.get("floor_details", "") or raw.get("floor_info", ""))
        if floor_text:
            match = re.search(r'(\d+)\s*(?:out\s*of|/|of)\s*(\d+)', floor_text)
            if match:
                result["floor_number"] = int(match.group(1))
                result["total_floors"] = int(match.group(2))

        return result

    def _clean_amenities(self, raw: Dict) -> list:
        """Normalize amenities list."""
        amenities = raw.get("amenities", [])
        if isinstance(amenities, str):
            amenities = [a.strip() for a in amenities.split(",")]
        if isinstance(amenities, list):
            normalized = []
            for a in amenities:
                a_lower = str(a).lower().strip()
                if a_lower and len(a_lower) > 1:
                    # Capitalize each word
                    normalized.append(a_lower.title())
            return normalized
        return []

    def _clean_string(self, val) -> Optional[str]:
        """Clean a string value."""
        if val is None:
            return None
        s = str(val).strip()
        return s if s else None

    def _clean_float(self, val) -> Optional[float]:
        """Clean a float value."""
        if val is None:
            return None
        try:
            f = float(val)
            return f if f != 0 else None
        except (ValueError, TypeError):
            return None

    def _parse_date(self, val) -> Optional[datetime]:
        """Parse a listing date from various formats."""
        if val is None:
            return None
        if isinstance(val, datetime):
            return val

        date_str = str(val).strip()
        formats = [
            "%Y-%m-%d",
            "%d-%m-%Y",
            "%d/%m/%Y",
            "%Y-%m-%dT%H:%M:%S",
            "%d %b %Y",
            "%d %B %Y",
            "%b %d, %Y",
            "%B %d, %Y",
        ]
        for fmt in formats:
            try:
                return datetime.strptime(date_str, fmt)
            except ValueError:
                continue

        # Try relative dates
        text = date_str.lower()
        if "today" in text or "just now" in text:
            return datetime.utcnow()
        if "yesterday" in text:
            from datetime import timedelta
            return datetime.utcnow() - timedelta(days=1)

        match = re.search(r'(\d+)\s*(?:days?|d)\s*ago', text)
        if match:
            from datetime import timedelta
            return datetime.utcnow() - timedelta(days=int(match.group(1)))

        return None
