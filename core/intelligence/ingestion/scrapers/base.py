from abc import ABC, abstractmethod
from typing import List, Dict, Any


class BaseScraper(ABC):
    @abstractmethod
    async def fetch(self) -> List[Dict[str, Any]]:
        """Fetch raw announcement items from exchange."""
        pass
