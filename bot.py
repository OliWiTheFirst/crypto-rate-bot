"""Telegram bot that reports the EUR value of a BTC and ETH portfolio."""
import datetime
import json
import logging
import os
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
from telegram import ReplyKeyboardMarkup, Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

PRICE_URL = "https://api.coingecko.com/api/v3/simple/price"
BUTTON = "Get rate"
KEYBOARD = ReplyKeyboardMarkup([[BUTTON]], resize_keyboard=True)

log = logging.getLogger("crypto-rate-bot")


def load_config(env=os.environ):
    return {
        "token": env["BOT_TOKEN"],
        "admin_id": int(env.get("ADMIN_USER_ID", "0")),
        "btc": float(env.get("BTC_AMOUNT", "1")),
        "eth": float(env.get("ETH_AMOUNT", "1")),
        "users_file": Path(env.get("USERS_FILE", "users.json")),
        "timezone": ZoneInfo(env.get("TIMEZONE", "UTC")),
        "times": [datetime.time.fromisoformat(t.strip()) for t in env.get("SEND_TIMES", "10:30,18:30").split(",")],
    }


def load_users(path):
    if not path.exists():
        return []
    try:
        return json.loads(path.read_text() or "[]")
    except json.JSONDecodeError:
        log.error("Cannot parse %s", path)
        raise


def add_user(path, user_id):
    users = load_users(path)
    if user_id not in users:
        path.write_text(json.dumps(users + [user_id]))


async def fetch_prices():
    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.get(PRICE_URL, params={"ids": "bitcoin,ethereum", "vs_currencies": "eur"})
    response.raise_for_status()
    data = response.json()
    return data["bitcoin"]["eur"], data["ethereum"]["eur"]


def format_message(btc_price, eth_price, btc, eth):
    return (
        "Portfolio value:\n\n"
        f"Bitcoin ({btc:g} BTC): {btc_price * btc:,.2f} EUR\n"
        f"Ethereum ({eth:g} ETH): {eth_price * eth:,.2f} EUR"
    )


async def current_message(config):
    btc_price, eth_price = await fetch_prices()
    return format_message(btc_price, eth_price, config["btc"], config["eth"])


async def send_to_all(bot, users, text):
    sent = 0
    for user_id in users:
        try:
            await bot.send_message(chat_id=user_id, text=text)
            sent += 1
        except Exception as error:
            log.error("Message to one subscriber failed: %s", type(error).__name__)
    return sent


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    add_user(context.bot_data["users_file"], update.effective_chat.id)
    await update.message.reply_text(f"Hi! Press “{BUTTON}” to see the current value.", reply_markup=KEYBOARD)


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text != BUTTON:
        text = f"Please press “{BUTTON}”."
    else:
        try:
            text = await current_message(context.bot_data)
        except httpx.HTTPError:
            text = "The price service is not responding. Please try again later."
    await update.message.reply_text(text, reply_markup=KEYBOARD)


async def broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != context.bot_data["admin_id"]:
        await update.message.reply_text("This command is for the administrator only.")
        return
    if not context.args:
        await update.message.reply_text("Usage: /broadcast <message>")
        return
    users = load_users(context.bot_data["users_file"])
    sent = await send_to_all(context.bot, users, " ".join(context.args))
    await update.message.reply_text(f"Delivered: {sent} of {len(users)}.")


async def scheduled_send(context: ContextTypes.DEFAULT_TYPE):
    users = load_users(context.bot_data["users_file"])
    if users:
        await send_to_all(context.bot, users, await current_message(context.bot_data))


def build_app(config):
    app = Application.builder().token(config["token"]).build()
    app.bot_data.update(config)
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("broadcast", broadcast))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    for time in config["times"]:
        app.job_queue.run_daily(scheduled_send, time=time.replace(tzinfo=config["timezone"]))
    return app


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)  # request URLs contain the bot token
    build_app(load_config()).run_polling()
