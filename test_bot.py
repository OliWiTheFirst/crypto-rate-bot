import asyncio
import datetime
from unittest.mock import AsyncMock

import pytest

import bot

ENV = {"BOT_TOKEN": "1:test", "BTC_AMOUNT": "0.5", "ETH_AMOUNT": "2", "TIMEZONE": "Asia/Dubai"}


def test_message_multiplies_price_by_amount():
    text = bot.format_message(80000, 3000, 0.5, 2)
    assert "40,000.00 EUR" in text and "6,000.00 EUR" in text


def test_users_are_stored_once(tmp_path):
    path = tmp_path / "users.json"
    bot.add_user(path, 7)
    bot.add_user(path, 7)
    assert bot.load_users(path) == [7]


def test_broken_user_file_is_not_overwritten(tmp_path):
    path = tmp_path / "users.json"
    path.write_text("[1, 2")
    with pytest.raises(ValueError):
        bot.add_user(path, 3)
    assert path.read_text() == "[1, 2"


def test_schedule_uses_the_configured_timezone():
    app = bot.build_app(bot.load_config(ENV))
    assert len(app.job_queue.jobs()) == 2
    zone = app.bot_data["timezone"]
    assert datetime.datetime(2026, 1, 1, tzinfo=zone).utcoffset() == datetime.timedelta(hours=4)


def test_one_failed_delivery_does_not_stop_the_rest():
    fake = AsyncMock()
    fake.send_message.side_effect = [RuntimeError("blocked"), None]
    assert asyncio.run(bot.send_to_all(fake, [1, 2], "hi")) == 1
