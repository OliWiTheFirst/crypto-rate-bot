# Crypto Rate Bot

A Telegram bot that shows what a BTC and ETH portfolio is worth in euros.

- **On demand:** press a button and get the current value.
- **On schedule:** subscribers receive the value at set times in the time zone you choose.
- **Broadcast:** the administrator can message all subscribers.

Prices come from the public CoinGecko API.

## Run

```bash
pip install -r requirements.txt
cp .env.example .env      # add your bot token from @BotFather
set -a; source .env; set +a
python bot.py
```

Everyone who starts the bot sees the configured amounts, so use sample values in a public bot.

## Test

```bash
pip install pytest
pytest
```

## About

First written in 2024 as a personal tool. Reworked in 2026: settings moved out of the code, time zone handling fixed, tests added.
