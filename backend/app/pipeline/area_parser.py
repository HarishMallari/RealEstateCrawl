"""
Parse plot/area sizes from unstructured description text using regex and NLP heuristics.
Handles common Bangalore real estate description patterns.
"""
import re
from typing import Optional, Dict, Tuple
from loguru import logger


class AreaParser:
    """
    Extracts plot size / area measurements from unstructured property descriptions.
    Handles Indian real estate conventions (sq.ft, sqft, sq.m, guntha, etc.)
    """

    # Conversion factors to sq ft
    CONVERSIONS = {
        "sqft": 1.0,
        "sq.ft": 1.0,
        "sq ft": 1.0,
        "sft": 1.0,
        "square feet": 1.0,
        "square foot": 1.0,
        "sqm": 10.7639,
        "sq.m": 10.7639,
        "sq m": 10.7639,
        "square meters": 10.7639,
        "square metres": 10.7639,
        "acres": 43560.0,
        "acre": 43560.0,
        "guntha": 1089.0,
        "gunthas": 1089.0,
        "cents": 435.6,
        "cent": 435.6,
        "grounds": 2400.0,
        "ground": 2400.0,
    }

    def __init__(self):
        self._build_patterns()

    def _build_patterns(self):
        """Build regex patterns for area extraction."""
        unit_pattern = "|".join(re.escape(u) for u in sorted(self.CONVERSIONS.keys(), key=len, reverse=True))

        self._patterns = [
            # "30x40 site", "30 x 40 plot", "30×40"
            re.compile(
                r'(\d+(?:\.\d+)?)\s*[x×X]\s*(\d+(?:\.\d+)?)\s*(?:site|plot|land|ft|feet)?',
                re.I
            ),

            # "1200 sqft plot", "2400 sq.ft land area", "1500 sft"
            re.compile(
                rf'(\d{{3,6}}(?:\.\d+)?)\s*(?:{unit_pattern})\s*(?:plot|land|site|area|carpet|built[\-\s]?up|super\s*built[\-\s]?up)?',
                re.I
            ),

            # "plot area: 1200 sqft", "land area : 2400 sq ft"
            re.compile(
                rf'(?:plot|land|site|carpet|built[\-\s]?up|super\s*built[\-\s]?up)\s*(?:area|size)?\s*[:\-]?\s*(\d{{3,6}}(?:\.\d+)?)\s*(?:{unit_pattern})',
                re.I
            ),

            # "area of 1200 sqft", "measuring 1500 sq ft"
            re.compile(
                rf'(?:area|measuring|spread|spanning)\s+(?:of\s+)?(\d{{3,6}}(?:\.\d+)?)\s*(?:{unit_pattern})',
                re.I
            ),

            # "1200 sq.ft." standalone
            re.compile(
                rf'(\d{{3,6}}(?:\.\d+)?)\s*(?:{unit_pattern})',
                re.I
            ),
        ]

        # Pattern for extracting unit from text
        self._unit_pattern = re.compile(
            rf'(\d{{3,6}}(?:\.\d+)?)\s*({unit_pattern})',
            re.I
        )

        # Dimension pattern (e.g., "30x40")
        self._dimension_pattern = re.compile(
            r'(\d+(?:\.\d+)?)\s*[x×X]\s*(\d+(?:\.\d+)?)',
            re.I
        )

    def parse_area(self, text: str) -> Optional[Dict[str, float]]:
        """
        Parse area from text. Returns dict with parsed values.

        Returns:
            {
                "value_sqft": float,  # area in sq ft
                "raw_value": float,   # original number
                "raw_unit": str,      # original unit
                "source_pattern": str # which pattern matched
            }
        """
        if not text:
            return None

        text = text.strip()

        # Try dimension pattern first (30x40 = 1200 sqft)
        dim_match = self._dimension_pattern.search(text)
        if dim_match:
            length = float(dim_match.group(1))
            width = float(dim_match.group(2))
            if 10 <= length <= 500 and 10 <= width <= 500:
                area_sqft = length * width
                return {
                    "value_sqft": area_sqft,
                    "raw_value": area_sqft,
                    "raw_unit": "sqft",
                    "source_pattern": "dimension",
                    "dimensions": f"{length}x{width}",
                }

        # Try unit-based patterns
        unit_match = self._unit_pattern.search(text)
        if unit_match:
            raw_value = float(unit_match.group(1))
            raw_unit = unit_match.group(2).lower().strip()

            # Find conversion factor
            conversion = self.CONVERSIONS.get(raw_unit, 1.0)
            value_sqft = raw_value * conversion

            # Sanity check: residential plots in Bangalore typically  100-50000 sqft
            if 50 <= value_sqft <= 100000:
                return {
                    "value_sqft": value_sqft,
                    "raw_value": raw_value,
                    "raw_unit": raw_unit,
                    "source_pattern": "unit_match",
                }

        logger.debug(f"Could not parse area from: {text[:100]}")
        return None

    def parse_all_areas(self, text: str) -> Dict[str, Optional[float]]:
        """
        Extract multiple area types from text (carpet, built-up, super built-up, plot).

        Returns dict with keys: plot_size_sqft, carpet_area_sqft, super_buildup_area_sqft
        """
        result = {
            "plot_size_sqft": None,
            "carpet_area_sqft": None,
            "super_buildup_area_sqft": None,
        }

        if not text:
            return result

        # Look for labeled areas
        labeled_patterns = {
            "carpet_area_sqft": re.compile(
                r'carpet\s*(?:area)?\s*[:\-]?\s*(\d{3,6}(?:\.\d+)?)\s*(?:sq\.?\s*ft|sqft|sft)',
                re.I
            ),
            "super_buildup_area_sqft": re.compile(
                r'(?:super\s*)?built[\-\s]?up\s*(?:area)?\s*[:\-]?\s*(\d{3,6}(?:\.\d+)?)\s*(?:sq\.?\s*ft|sqft|sft)',
                re.I
            ),
            "plot_size_sqft": re.compile(
                r'(?:plot|land|site)\s*(?:area|size)?\s*[:\-]?\s*(\d{3,6}(?:\.\d+)?)\s*(?:sq\.?\s*ft|sqft|sft)',
                re.I
            ),
        }

        for key, pattern in labeled_patterns.items():
            match = pattern.search(text)
            if match:
                result[key] = float(match.group(1))

        # Also try dimension pattern for plot size
        if result["plot_size_sqft"] is None:
            dim_result = self.parse_area(text)
            if dim_result and dim_result["source_pattern"] == "dimension":
                result["plot_size_sqft"] = dim_result["value_sqft"]

        return result

    def parse_price(self, price_text: str) -> Optional[float]:
        """
        Parse Indian price notation to numeric value.
        Handles: "45 Lac", "1.2 Cr", "₹45,00,000", "45L", "1.2C"
        """
        if not price_text:
            return None

        text = price_text.strip().replace(",", "").replace("₹", "").replace("Rs.", "").replace("Rs", "").strip()

        # "1.2 Cr" / "1.2 Crore" / "1.2C"
        cr_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:cr(?:ore)?s?|C)\b', text, re.I)
        if cr_match:
            return float(cr_match.group(1)) * 10000000

        # "45 Lac" / "45 Lakh" / "45L"
        lac_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:la(?:c|kh)s?|L)\b', text, re.I)
        if lac_match:
            return float(lac_match.group(1)) * 100000

        # "45 K" / "45 Thousand"
        k_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:k|thousand)\b', text, re.I)
        if k_match:
            return float(k_match.group(1)) * 1000

        # Plain number
        num_match = re.search(r'(\d+(?:\.\d+)?)', text)
        if num_match:
            value = float(num_match.group(1))
            if value > 1000:  # likely in absolute terms
                return value

        return None

    def compute_price_per_sqft(self, price: Optional[float], area_sqft: Optional[float]) -> Optional[float]:
        """Compute price per sqft, with sanity checks."""
        if not price or not area_sqft or area_sqft <= 0:
            return None

        ppsf = price / area_sqft

        # Bangalore residential price/sqft typically 2000-50000
        if 500 <= ppsf <= 100000:
            return round(ppsf, 2)

        return None


# Singleton
_parser: Optional[AreaParser] = None


def get_area_parser() -> AreaParser:
    global _parser
    if _parser is None:
        _parser = AreaParser()
    return _parser
