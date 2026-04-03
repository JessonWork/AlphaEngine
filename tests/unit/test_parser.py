"""Tests for listing parser."""
import pytest
from core.intelligence.normalization.models import EventType
from core.intelligence.normalization.parser import parse_announcement_from_item, parse_listing_from_item


def test_parse_binance_listing_title():
    item = {
        "url": "https://binance.com/ann/123",
        "title": "Binance Will List XXX (XXX) with Seed Tag Applied",
    }
    ann = parse_listing_from_item("Binance", item)
    assert ann is not None
    assert ann.token == "XXX"
    assert ann.exchange == "Binance"


def test_parse_ignores_non_listing():
    item = {"url": "https://binance.com/ann/456", "title": "Binance Maintenance Notice"}
    ann = parse_listing_from_item("Binance", item)
    assert ann is None
