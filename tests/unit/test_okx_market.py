"""OKX 公开 K 线解析（无网络：`closes_from_okx_candles`）。"""
from core.intelligence.ingestion.fetchers.okx_market import closes_from_okx_candles


def test_closes_sorted_by_ts():
    rows = [
        ["3", "1", "1", "1", "10", "0", "0", "0", "1"],
        ["1", "1", "1", "1", "4", "0", "0", "0", "1"],
        ["2", "1", "1", "1", "6", "0", "0", "0", "1"],
    ]
    assert closes_from_okx_candles(rows) == [4.0, 6.0, 10.0]
