import asyncio
import subprocess
import time
from pathlib import Path

from telegram import ReplyKeyboardMarkup, Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

DELAY = 20  # секунд до выключения или перезагрузки
BASE_DIR = Path(__file__).parent
with open(BASE_DIR / "owner_id.txt", encoding="utf-8") as f:
    ALLOWED_ID = int(f.read().strip())
import logging

logging.basicConfig(
    filename=BASE_DIR / "bot.log",
    level=logging.INFO,
    format="%(asctime)s %(message)s",
    encoding="utf-8",
)

with open(BASE_DIR / "token.txt", encoding="utf-8") as f:
    TOKEN = f.read().strip()

BTN_OFF = "🔴 Выключить ПК"
BTN_RESTART = "🔄 Перезагрузить"
BTN_SLEEP = "😴 Спящий режим"
BTN_CANCEL = "↩️ Отменить выключение"

KEYBOARD = ReplyKeyboardMarkup(
    [[BTN_OFF, BTN_RESTART], [BTN_SLEEP], [BTN_CANCEL]],
    resize_keyboard=True,
    is_persistent=True,
)


def is_owner(update: Update) -> bool:
    return update.effective_user.id == ALLOWED_ID


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    await update.message.reply_text("Управление ПК:", reply_markup=KEYBOARD)


async def off(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    subprocess.run(["shutdown", "/s", "/t", str(DELAY)])
    await update.message.reply_text(f"ПК выключится через {DELAY} секунд.")


async def restart(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    subprocess.run(["shutdown", "/r", "/t", str(DELAY)])
    await update.message.reply_text(f"ПК перезагрузится через {DELAY} секунд.")


async def sleep(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    await update.message.reply_text("Усыпляю ПК. Разбудить можно только клавишей на ПК.")
    subprocess.Popen(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"])


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    result = subprocess.run(["shutdown", "/a"])
    if result.returncode == 0:
        await update.message.reply_text("Выключение отменено.")
    else:
        await update.message.reply_text("Нечего отменять.")


def build_app():
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.Text([BTN_OFF]), off))
    app.add_handler(MessageHandler(filters.Text([BTN_RESTART]), restart))
    app.add_handler(MessageHandler(filters.Text([BTN_SLEEP]), sleep))
    app.add_handler(MessageHandler(filters.Text([BTN_CANCEL]), cancel))
    return app


while True:
    try:
        asyncio.set_event_loop(asyncio.new_event_loop())
        build_app().run_polling(bootstrap_retries=0)
        break  # нормальная остановка (Ctrl+C)
    except Exception as e:
        logging.warning("Нет связи с Telegram, повтор через 10 секунд: %s", e)
        time.sleep(10)