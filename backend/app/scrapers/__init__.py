from app.scrapers.base_scraper import BaseScraper
from app.scrapers.ninetynine_acres import NinetyNineAcresScraper
from app.scrapers.housing import HousingScraper
from app.scrapers.nobroker import NoBrokerScraper
from app.scrapers.magicbricks import MagicBricksScraper
from app.scrapers.commonfloor import CommonFloorScraper
from app.scrapers.squareyards import SquareYardsScraper
from app.scrapers.proptiger import PropTigerScraper
from app.scrapers.roofandfloor import RoofAndFloorScraper
from app.scrapers.sulekha import SulekhaScraper
from app.scrapers.quikr import QuikrScraper
from app.scrapers.makaan import MakaanScraper
from app.scrapers.nestaway import NestawayScraper
from app.scrapers.rera_karnataka import RERAKarnatakaScraper
from app.models.property import Platform

SCRAPER_REGISTRY = {
    Platform.NINETY_NINE_ACRES: NinetyNineAcresScraper,
    Platform.HOUSING: HousingScraper,
    Platform.NOBROKER: NoBrokerScraper,
    Platform.MAGICBRICKS: MagicBricksScraper,
    Platform.COMMONFLOOR: CommonFloorScraper,
    Platform.SQUAREYARDS: SquareYardsScraper,
    Platform.PROPTIGER: PropTigerScraper,
    Platform.ROOFANDFLOOR: RoofAndFloorScraper,
    Platform.SULEKHA: SulekhaScraper,
    Platform.QUIKR: QuikrScraper,
    Platform.MAKAAN: MakaanScraper,
    Platform.NESTAWAY: NestawayScraper,
    Platform.RERA_KARNATAKA: RERAKarnatakaScraper,
}


def get_scraper(platform: Platform) -> BaseScraper:
    """Factory function to get a scraper instance for a platform."""
    scraper_class = SCRAPER_REGISTRY.get(platform)
    if scraper_class is None:
        raise ValueError(f"No scraper registered for platform: {platform}")
    return scraper_class()


def get_all_scrapers():
    """Get instances of all registered scrapers."""
    return {platform: cls() for platform, cls in SCRAPER_REGISTRY.items()}


__all__ = [
    "BaseScraper",
    "get_scraper",
    "get_all_scrapers",
    "SCRAPER_REGISTRY",
]
