import asyncio
import ctypes
import datetime
import logging
import psutil
import html
import subprocess
import time
from pathlib import Path

from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardMarkup,
    Update,
)
from telegram.ext import (
    Application,
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

DELAY = 20  # секунд до выключения или перезагрузки
BASE_DIR = Path(__file__).parent

with open(BASE_DIR / "owner_id.txt", encoding="utf-8") as f:
    ALLOWED_ID = int(f.read().strip())

logging.basicConfig(
    filename=BASE_DIR / "bot.log",
    level=logging.INFO,
    format="%(asctime)s %(message)s",
    encoding="utf-8",
)
logging.getLogger("httpx").setLevel(logging.WARNING)


with open(BASE_DIR / "token.txt", encoding="utf-8") as f:
    TOKEN = f.read().strip()

BTN_OFF = "🔴 Выключить ПК"
BTN_RESTART = "🔄 Перезагрузить"
BTN_SLEEP = "😴 Спящий режим"
BTN_LOCK = "🔒 Заблокировать"
BTN_STATUS = "📊 Статус"
BTN_CANCEL = "↩️ Отменить выключение"
BTN_TIME = "🕒 Время"


KEYBOARD = ReplyKeyboardMarkup(
    [
        [BTN_OFF, BTN_RESTART],
        [BTN_SLEEP, BTN_LOCK],
        [BTN_STATUS, BTN_TIME],
        [BTN_CANCEL],
    ],
    resize_keyboard=True,
    is_persistent=True,
)


def is_owner(update: Update) -> bool:
    return update.effective_user.id == ALLOWED_ID


def uptime_text() -> str:
    ms = ctypes.windll.kernel32.GetTickCount64()
    return str(datetime.timedelta(seconds=ms // 1000))


GAMES = {
    "rustclient.exe": "Rust",
    "cs2.exe": "Counter-Strike 2",
}


def running_games() -> list[str]:
    found = set()
    for proc in psutil.process_iter(["name"]):
        name = (proc.info["name"] or "").lower()
        if name in GAMES:
            found.add(GAMES[name])
    return sorted(found)


def active_window_title() -> str:
    hwnd = ctypes.windll.user32.GetForegroundWindow()
    length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
    buffer = ctypes.create_unicode_buffer(length + 1)
    ctypes.windll.user32.GetWindowTextW(hwnd, buffer, length + 1)
    return buffer.value or "нет активного окна"
    

async def on_start(app: Application):
    await app.bot.send_message(
        ALLOWED_ID,
        f"✅ ПК включён, бот запущен.\nРаботает уже: {uptime_text()}",
        reply_markup=KEYBOARD,
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    await update.message.reply_text("Управление ПК:", reply_markup=KEYBOARD)


BTN_YES = "✅ Да"
BTN_NO = "❌ Нет"

CONFIRM_KEYBOARD = ReplyKeyboardMarkup(
    [[BTN_YES, BTN_NO]],
    resize_keyboard=True,
    is_persistent=True,
)

QUESTIONS = {
    "off": "Точно выключить ПК?",
    "restart": "Точно перезагрузить ПК?",
    "sleep": "Точно усыпить ПК?",
}


async def ask(update: Update, context: ContextTypes.DEFAULT_TYPE, action: str):
    context.user_data["pending"] = action  # запоминаем, о чём спросили
    await update.message.reply_text(QUESTIONS[action], reply_markup=CONFIRM_KEYBOARD)


async def ask_off(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    await ask(update, context, "off")


async def ask_restart(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    await ask(update, context, "restart")


async def ask_sleep(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    await ask(update, context, "sleep")


async def confirm_yes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    action = context.user_data.pop("pending", None)  # достаём и забываем
    if action == "off":
        subprocess.run(["shutdown", "/s", "/t", str(DELAY)])
        await update.message.reply_text(
            f"ПК выключится через {DELAY} секунд.", reply_markup=KEYBOARD
        )
    elif action == "restart":
        subprocess.run(["shutdown", "/r", "/t", str(DELAY)])
        await update.message.reply_text(
            f"ПК перезагрузится через {DELAY} секунд.", reply_markup=KEYBOARD
        )
    elif action == "sleep":
        await update.message.reply_text(
            "Усыпляю ПК. Разбудить можно только клавишей на ПК.",
            reply_markup=KEYBOARD,
        )
        subprocess.Popen(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"])
    else:
        await update.message.reply_text("Нечего подтверждать.", reply_markup=KEYBOARD)


async def confirm_no(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    context.user_data.pop("pending", None)
    await update.message.reply_text("Отменено.", reply_markup=KEYBOARD)


async def lock(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    subprocess.run(["rundll32.exe", "user32.dll,LockWorkStation"])
    await update.message.reply_text("ПК заблокирован.")


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    cpu = psutil.cpu_percent(interval=1)
    ram = psutil.virtual_memory()
    disk = psutil.disk_usage("C:\\")
    ram_used = ram.used / 1024**3
    ram_total = ram.total / 1024**3
    disk_free = disk.free / 1024**3
    games = running_games()
    games_text = ", ".join(games) if games else "игры не запущены"
    text = (
        "📊 <b>Статус ПК</b>\n"
        f"⏱ <b>Работает:</b> {uptime_text()}\n"
        f"🧠 <b>Процессор:</b> {cpu:.0f}%\n"
        f"💾 <b>Память:</b> {ram.percent:.0f}% ({ram_used:.1f} из {ram_total:.1f} ГБ)\n"
        f"💽 <b>Диск C:</b> занято {disk.percent:.0f}%, свободно {disk_free:.0f} ГБ\n"
        f"🎮 <b>Игра:</b> {html.escape(games_text)}\n"
        f"🪟 <b>Активное окно:</b> {html.escape(active_window_title())}"
    )
    await update.message.reply_text(text, parse_mode="HTML")


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    result = subprocess.run(["shutdown", "/a"])
    if result.returncode == 0:
        await update.message.reply_text("Выключение отменено.")
    else:
        await update.message.reply_text("Нечего отменять.")


async def time_now(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    now = datetime.datetime.now().strftime("%H:%M:%S")
    await update.message.reply_text(f"🕒 Сейчас на ПК: {now}")


def build_app():
    app = ApplicationBuilder().token(TOKEN).post_init(on_start).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.Text([BTN_OFF]), ask_off))
    app.add_handler(MessageHandler(filters.Text([BTN_RESTART]), ask_restart))
    app.add_handler(MessageHandler(filters.Text([BTN_SLEEP]), ask_sleep))
    app.add_handler(MessageHandler(filters.Text([BTN_YES]), confirm_yes))
    app.add_handler(MessageHandler(filters.Text([BTN_NO]), confirm_no))
    app.add_handler(MessageHandler(filters.Text([BTN_LOCK]), lock))
    app.add_handler(MessageHandler(filters.Text([BTN_STATUS]), status))
    app.add_handler(MessageHandler(filters.Text([BTN_CANCEL]), cancel))
    app.add_handler(MessageHandler(filters.Text([BTN_TIME]), time_now))
    return app


while True:
    try:
        asyncio.set_event_loop(asyncio.new_event_loop())
        build_app().run_polling(bootstrap_retries=0)
        break  # нормальная остановка (Ctrl+C)
    except Exception as e:
        logging.warning("Нет связи с Telegram, повтор через 10 секунд: %s", e)
        time.sleep(10)
