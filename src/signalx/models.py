from dataclasses import dataclass
from typing import Optional


@dataclass
class Announcement:
    exchange: str
    token: str
    listing_type: str
    url: str
    published_at: str
    raw_title: Optional[str] = None
