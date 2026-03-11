"""
Bangalore locality normalization engine.
Maps various locality name variations to canonical names.
"""
import json
import re
from pathlib import Path
from typing import Optional, Dict, Tuple
from rapidfuzz import fuzz, process
from loguru import logger


class LocalityNormalizer:
    """
    Normalizes Bangalore locality names to canonical forms.
    Handles aliases, fuzzy matching, and common abbreviations.
    """

    def __init__(self, data_path: Optional[str] = None):
        self._alias_map: Dict[str, str] = {}  # lowercase alias -> canonical name
        self._canonical_zones: Dict[str, str] = {}  # canonical -> zone
        self._canonical_data: Dict[str, dict] = {}  # canonical -> full data
        self._all_canonical: list = []

        if data_path is None:
            data_path = str(Path(__file__).parent.parent.parent / "data" / "bangalore_localities.json")

        self._load_data(data_path)
        self._build_common_patterns()

    def _load_data(self, data_path: str):
        """Load locality data from JSON seed file."""
        try:
            with open(data_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            for loc in data["localities"]:
                canonical = loc["canonical_name"]
                self._canonical_data[canonical] = loc
                self._canonical_zones[canonical] = loc["zone"]
                self._all_canonical.append(canonical)

                # Map canonical name itself
                self._alias_map[canonical.lower().strip()] = canonical

                # Map all aliases
                for alias in loc.get("aliases", []):
                    self._alias_map[alias.lower().strip()] = canonical

            logger.info(f"Loaded {len(self._all_canonical)} localities with {len(self._alias_map)} alias mappings")
        except Exception as e:
            logger.error(f"Failed to load locality data: {e}")

    def _build_common_patterns(self):
        """Build regex patterns for common Bangalore locality naming conventions."""
        self._patterns = [
            # "Koramangala 4th Block" -> "Koramangala"
            (re.compile(r'^([\w\s]+?)\s+\d+(?:st|nd|rd|th)\s+(?:block|stage|phase|sector)\b', re.I), r'\1'),
            # "BTM Layout 1st Stage" -> "BTM Layout"
            (re.compile(r'^([\w\s]+?)\s+(?:layout|nagar|pura|puram)\s+\d+', re.I), r'\1'),
            # "HSR Layout Sector 3" -> "HSR Layout"
            (re.compile(r'^([\w\s]+?)\s+sector\s+\d+', re.I), r'\1'),
            # "JP Nagar Phase 5" -> "JP Nagar"
            (re.compile(r'^([\w\s]+?)\s+phase\s+\d+', re.I), r'\1'),
            # Remove "Main Road" / "Road" suffix
            (re.compile(r'\s+(?:main\s+)?road$', re.I), ''),
            # Remove "Near X" patterns
            (re.compile(r'\s+near\s+.+$', re.I), ''),
            # Remove "Opp X" / "Opposite X"
            (re.compile(r'\s+(?:opp\.?|opposite)\s+.+$', re.I), ''),
        ]

    def normalize(self, raw_name: str) -> Tuple[Optional[str], Optional[str], float]:
        """
        Normalize a raw locality name to its canonical form.

        Returns:
            Tuple of (canonical_name, zone, confidence_score)
            confidence_score: 1.0 = exact match, < 1.0 = fuzzy
        """
        if not raw_name or not raw_name.strip():
            return None, None, 0.0

        cleaned = raw_name.strip()

        # Step 1: Exact alias match
        key = cleaned.lower().strip()
        if key in self._alias_map:
            canonical = self._alias_map[key]
            return canonical, self._canonical_zones[canonical], 1.0

        # Step 2: Apply pattern simplification and try again
        simplified = cleaned
        for pattern, replacement in self._patterns:
            simplified = pattern.sub(replacement, simplified).strip()

        key = simplified.lower().strip()
        if key in self._alias_map:
            canonical = self._alias_map[key]
            return canonical, self._canonical_zones[canonical], 0.95

        # Step 3: Try removing common suffixes and prefixes
        for suffix in [" bangalore", " bengaluru", " blr", ", bangalore", ", bengaluru"]:
            if key.endswith(suffix):
                key_stripped = key[:-len(suffix)].strip()
                if key_stripped in self._alias_map:
                    canonical = self._alias_map[key_stripped]
                    return canonical, self._canonical_zones[canonical], 0.9

        # Step 4: Fuzzy matching
        result = process.extractOne(
            cleaned,
            list(self._alias_map.keys()),
            scorer=fuzz.token_sort_ratio,
            score_cutoff=75,
        )

        if result:
            matched_alias, score, _ = result
            canonical = self._alias_map[matched_alias]
            confidence = score / 100.0
            return canonical, self._canonical_zones[canonical], confidence

        # Step 5: Try partial matching against canonical names
        result = process.extractOne(
            cleaned,
            self._all_canonical,
            scorer=fuzz.partial_ratio,
            score_cutoff=80,
        )

        if result:
            canonical, score, _ = result
            confidence = (score / 100.0) * 0.85  # lower confidence for partial
            return canonical, self._canonical_zones[canonical], confidence

        logger.debug(f"Could not normalize locality: {raw_name}")
        return None, None, 0.0

    def get_zone(self, canonical_name: str) -> Optional[str]:
        """Get the Bangalore zone for a canonical locality."""
        return self._canonical_zones.get(canonical_name)

    def get_locality_data(self, canonical_name: str) -> Optional[dict]:
        """Get full locality data including infrastructure info."""
        return self._canonical_data.get(canonical_name)

    def add_alias(self, alias: str, canonical_name: str):
        """Dynamically add a new alias mapping."""
        if canonical_name in self._canonical_data:
            self._alias_map[alias.lower().strip()] = canonical_name
            logger.info(f"Added alias '{alias}' -> '{canonical_name}'")
        else:
            logger.warning(f"Cannot add alias: canonical name '{canonical_name}' not found")

    def get_all_localities(self) -> list:
        """Return all canonical locality names."""
        return self._all_canonical.copy()

    def get_all_aliases(self) -> Dict[str, str]:
        """Return the full alias -> canonical mapping."""
        return self._alias_map.copy()

    def search(self, query: str, limit: int = 5) -> list:
        """Search localities by partial name match, returning top results."""
        results = process.extract(
            query,
            self._all_canonical,
            scorer=fuzz.partial_ratio,
            limit=limit,
        )
        return [(name, score) for name, score, _ in results]


# Singleton instance
_normalizer: Optional[LocalityNormalizer] = None


def get_normalizer() -> LocalityNormalizer:
    global _normalizer
    if _normalizer is None:
        _normalizer = LocalityNormalizer()
    return _normalizer
