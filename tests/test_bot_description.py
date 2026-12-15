from family_culture_bot.application.publish_bot_description import (
    BOT_DESCRIPTION,
    BOT_SHORT_DESCRIPTION,
    MAX_DESCRIPTION_LENGTH,
    MAX_SHORT_DESCRIPTION_LENGTH,
)


def test_descriptions_fit_telegram_limits() -> None:
    assert len(BOT_DESCRIPTION) <= MAX_DESCRIPTION_LENGTH
    assert len(BOT_SHORT_DESCRIPTION) <= MAX_SHORT_DESCRIPTION_LENGTH


def test_descriptions_mention_ai_and_privacy() -> None:
    for text in (BOT_DESCRIPTION, BOT_SHORT_DESCRIPTION):
        assert "IA" in text
        assert "🔒" in text
