"""
Property deduplication engine.
Detects and merges duplicate listings across platforms.
"""
import hashlib
from typing import Optional, Dict, List, Tuple
from loguru import logger
from rapidfuzz import fuzz


class PropertyDeduplicator:
    """
    Identifies duplicate property listings across multiple platforms.
    Uses a combination of exact fingerprinting and fuzzy matching.
    """

    # Weights for fuzzy matching components
    WEIGHTS = {
        "address": 0.25,
        "locality": 0.20,
        "price": 0.15,
        "area": 0.15,
        "bhk": 0.10,
        "property_type": 0.10,
        "builder": 0.05,
    }

    DUPLICATE_THRESHOLD = 0.85  # Minimum similarity score to consider duplicate

    def generate_fingerprint(self, property_data: Dict) -> str:
        """
        Generate a deterministic fingerprint for a property.
        Same property on different platforms should produce the same fingerprint.
        """
        components = []

        # Locality (canonical)
        locality = (property_data.get("_locality_canonical") or "").lower().strip()
        components.append(locality)

        # Approximate area bucket (round to nearest 100 sqft)
        area = (
            property_data.get("super_buildup_area_sqft")
            or property_data.get("carpet_area_sqft")
            or property_data.get("plot_size_sqft")
        )
        if area:
            area_bucket = round(area / 100) * 100
            components.append(str(area_bucket))

        # BHK
        bhk = (property_data.get("bhk_type") or "").lower()
        components.append(bhk)

        # Property type
        pt = str(property_data.get("property_type") or "").lower()
        components.append(pt)

        # Price bucket (round to nearest 1 lakh)
        price = property_data.get("price")
        if price:
            price_bucket = round(price / 100000) * 100000
            components.append(str(price_bucket))

        # Floor (if apartment)
        floor = property_data.get("floor_number")
        if floor is not None:
            components.append(f"f{floor}")

        fingerprint_str = "|".join(c for c in components if c)
        return hashlib.sha256(fingerprint_str.encode()).hexdigest()[:16]

    def compute_similarity(self, prop_a: Dict, prop_b: Dict) -> float:
        """
        Compute similarity score between two property records.
        Returns float between 0 and 1.
        """
        scores = {}

        # Address similarity
        addr_a = str(prop_a.get("address") or "").lower()
        addr_b = str(prop_b.get("address") or "").lower()
        if addr_a and addr_b:
            scores["address"] = fuzz.token_sort_ratio(addr_a, addr_b) / 100.0
        else:
            scores["address"] = 0.0

        # Locality match
        loc_a = prop_a.get("_locality_canonical") or ""
        loc_b = prop_b.get("_locality_canonical") or ""
        scores["locality"] = 1.0 if loc_a and loc_a == loc_b else 0.0

        # Price proximity (within 5%)
        price_a = prop_a.get("price")
        price_b = prop_b.get("price")
        if price_a and price_b and price_a > 0 and price_b > 0:
            ratio = min(price_a, price_b) / max(price_a, price_b)
            scores["price"] = ratio if ratio > 0.9 else ratio * 0.5
        else:
            scores["price"] = 0.0

        # Area proximity (within 10%)
        area_a = (prop_a.get("super_buildup_area_sqft") or prop_a.get("carpet_area_sqft")
                  or prop_a.get("plot_size_sqft"))
        area_b = (prop_b.get("super_buildup_area_sqft") or prop_b.get("carpet_area_sqft")
                  or prop_b.get("plot_size_sqft"))
        if area_a and area_b and area_a > 0 and area_b > 0:
            ratio = min(area_a, area_b) / max(area_a, area_b)
            scores["area"] = ratio if ratio > 0.85 else ratio * 0.5
        else:
            scores["area"] = 0.0

        # BHK match
        bhk_a = prop_a.get("bhk_type", "")
        bhk_b = prop_b.get("bhk_type", "")
        scores["bhk"] = 1.0 if bhk_a and bhk_a == bhk_b else 0.0

        # Property type match
        pt_a = str(prop_a.get("property_type", ""))
        pt_b = str(prop_b.get("property_type", ""))
        scores["property_type"] = 1.0 if pt_a and pt_a == pt_b else 0.0

        # Builder match
        builder_a = str(prop_a.get("builder_name") or "").lower()
        builder_b = str(prop_b.get("builder_name") or "").lower()
        if builder_a and builder_b:
            scores["builder"] = fuzz.token_sort_ratio(builder_a, builder_b) / 100.0
        else:
            scores["builder"] = 0.5  # Neutral if unknown

        # Weighted total
        total = sum(scores[k] * self.WEIGHTS[k] for k in self.WEIGHTS)
        return total

    def find_duplicates(self, new_property: Dict, existing_properties: List[Dict]) -> List[Tuple[Dict, float]]:
        """
        Find potential duplicates for a new property among existing ones.

        Returns:
            List of (existing_property, similarity_score) tuples, sorted by score desc
        """
        candidates = []

        # First pass: fingerprint matching
        new_fp = self.generate_fingerprint(new_property)
        for existing in existing_properties:
            if existing.get("fingerprint") == new_fp:
                candidates.append((existing, 0.99))
                continue

            # Quick spatial filter: same locality
            if (new_property.get("_locality_canonical") and
                existing.get("_locality_canonical") and
                new_property["_locality_canonical"] != existing["_locality_canonical"]):
                continue

            # Detailed comparison
            sim = self.compute_similarity(new_property, existing)
            if sim >= self.DUPLICATE_THRESHOLD:
                candidates.append((existing, sim))

        candidates.sort(key=lambda x: x[1], reverse=True)
        return candidates

    def merge_properties(self, primary: Dict, secondary: Dict) -> Dict:
        """
        Merge two duplicate property records, keeping the best data from each.
        Primary record takes precedence for conflicts.
        """
        merged = primary.copy()

        # Fill in missing fields from secondary
        for key, value in secondary.items():
            if key.startswith("_"):
                continue
            if merged.get(key) is None and value is not None:
                merged[key] = value

        # For price, keep the lower one (more conservative)
        if primary.get("price") and secondary.get("price"):
            merged["price"] = min(primary["price"], secondary["price"])

        # Merge amenities
        pa = set(primary.get("amenities", []))
        sa = set(secondary.get("amenities", []))
        merged["amenities"] = list(pa | sa)

        # Track all sources
        sources = set()
        if primary.get("primary_source"):
            sources.add(str(primary["primary_source"]))
        if secondary.get("primary_source"):
            sources.add(str(secondary["primary_source"]))
        merged["_all_sources"] = list(sources)

        return merged
