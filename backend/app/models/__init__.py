from app.models.property import Property, RawListing, PriceHistory
from app.models.locality import Locality, LocalityAlias, LocalityStat
from app.models.prediction import PricePrediction, ModelMetadata
from app.models.recommendation import BuyScore, MarketAlert
from app.models.scrape_log import ScrapeLog
from app.models.social import SocialListing, SocialChannelConfig

__all__ = [
    "Property",
    "RawListing",
    "PriceHistory",
    "Locality",
    "LocalityAlias",
    "LocalityStat",
    "PricePrediction",
    "ModelMetadata",
    "BuyScore",
    "MarketAlert",
    "ScrapeLog",
    "SocialListing",
    "SocialChannelConfig",
]
