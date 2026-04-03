"""Apify X (Twitter) Scraper fetcher for KOL mentions (Phase 2, optional)."""
from __future__ import annotations

import logging
import re
from collections import defaultdict
from typing import List, Optional

from ....analysis.signals import XSignal

logger = logging.getLogger(__name__)

# Popular X User Tweets actor - no auth required
DEFAULT_ACTOR_ID = "xtdata/twitter-x-user-tweets-scraper"


class ApifyXFetcher:
    """Fetch tweets from KOL handles and extract token mentions."""

    def __init__(
        self,
        token: str,
        actor_id: str = DEFAULT_ACTOR_ID,
        usernames: Optional[List[str]] = None,
        max_tweets_per_user: int = 20,
    ):
        self.token = token
        self.actor_id = actor_id
        self.usernames = usernames or []
        self.max_tweets_per_user = max_tweets_per_user

        # Regex for $SYMBOL mentions (crypto style)
        self._symbol_re = re.compile(r"\$([A-Za-z0-9]{2,10})\b")

    def _extract_symbols(self, text: str) -> List[str]:
        """Extract $SYMBOL tokens from tweet text."""
        if not text:
            return []
        return list(set(self._symbol_re.findall(text)))

    def fetch_x_signals(self) -> List[XSignal]:
        """
        Run Apify X Scraper and return XSignals per mentioned token.
        Returns [] if token not set or usernames empty.
        """
        if not self.token or not self.usernames:
            return []

        try:
            from apify_client import ApifyClient
        except ImportError:
            logger.warning("apify_client not installed; skip KOL tweet fetch")
            return []

        client = ApifyClient(self.token)
        run_input = {
            "twitterHandles": self.usernames,
            "maxItems": self.max_tweets_per_user,
        }

        try:
            run = client.actor(self.actor_id).call(run_input=run_input)
        except Exception as e:
            logger.warning("Apify X actor failed (%s): %s", self.actor_id, e)
            return []

        # symbol -> {count, has_official (placeholder), growth placeholder}
        mentions: dict[str, dict] = defaultdict(
            lambda: {"count": 0, "official": False, "total_7d": 0}
        )

        tweet_rows = 0
        rows_with_dollar_symbol = 0
        for item in client.dataset(run["defaultDatasetId"]).iterate_items():
            tweet_rows += 1
            text = item.get("text") or item.get("full_text") or ""
            symbols = self._extract_symbols(text)
            if symbols:
                rows_with_dollar_symbol += 1
            for s in symbols:
                mentions[s.upper()]["count"] += 1
                mentions[s.upper()]["total_7d"] += 1  # Simplification: no 7d window

        result = [
            XSignal(
                token_symbol=sym,
                token_address=None,
                kol_mention_count=data["count"],
                official_mention=data["official"],
                mention_7d_growth=0.0,
                total_mentions_7d=data["total_7d"],
            )
            for sym, data in mentions.items()
            if data["count"] >= 1
        ]
        logger.info(
            "Apify X: %d tweets in dataset, %d with $SYMBOL, %d distinct symbols → %d XSignals",
            tweet_rows,
            rows_with_dollar_symbol,
            len(mentions),
            len(result),
        )
        return result
