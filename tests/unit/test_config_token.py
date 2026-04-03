"""Telegram token placeholder validation."""
from core.foundation.config import is_plausible_telegram_bot_token


def test_rejects_example_placeholder():
    assert not is_plausible_telegram_bot_token("your_bot_token_here")


def test_rejects_empty():
    assert not is_plausible_telegram_bot_token("")
    assert not is_plausible_telegram_bot_token("   ")


def test_rejects_without_colon():
    assert not is_plausible_telegram_bot_token("onlyletters")


def test_accepts_realistic_shape():
    # 伪造但符合形态的 token（非真实，仅测格式）
    fake = "123456789:" + "A" * 35
    assert is_plausible_telegram_bot_token(fake)
