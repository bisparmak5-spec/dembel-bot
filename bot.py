import os
import json
from datetime import date, timedelta, time
from zoneinfo import ZoneInfo
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes, ConversationHandler

TOKEN = os.environ.get("TOKEN")
TOTAL_DAYS = 365
CHOOSING, ASKING_DAY = range(2)
DB_FILE = "users.json"

# --- Сохранение данных ---
def load_users():
    if os.path.exists(DB_FILE):
        with open(DB_FILE, "r") as f:
            return json.load(f)
    return {}

def save_users():
    with open(DB_FILE, "w") as f:
        json.dump(user_start, f)

user_start = load_users()

# --- Логика ---
def progress_bar(done, total, length=12):
    filled = int(length * done / total)
    return "█" * filled + "░" * (length - filled)

def make_countdown_text(start_date_str: str) -> str:
    start_date = date.fromisoformat(start_date_str)
    today = date.today()
    day_number = (today - start_date).days + 1
    
    # Правильный подсчет оставшихся дней (без +1)
    days_left = TOTAL_DAYS - day_number 
    if days_left < 0: days_left = 0
    
    dembel_date = start_date + timedelta(days=TOTAL_DAYS - 1)
    percent = min(100, int(day_number / TOTAL_DAYS * 100))
    bar = progress_bar(day_number, TOTAL_DAYS)
    
    if day_number > TOTAL_DAYS:
        return f"🎉 Служба завершена!\n🎖 Дембель был {dembel_date.strftime('%d.%m.%Y')}"
    
    text = (f"🎖 Дембель: {dembel_date.strftime('%d.%m.%Y')}\n"
            f"📆 День службы: {day_number} из {TOTAL_DAYS}\n"
            f"⏳ Осталось дней: {days_left}\n"
            f"📊 Прогресс: {bar} {percent}%\n")
    if day_number == TOTAL_DAYS: 
        text += "\n🎉 Сегодня твой последний день службы!"
    return text

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.effective_user.id)
    if user_id in user_start:
        await update.message.reply_text(make_countdown_text(user_start[user_id]) + "\n\nСбросить: /reset")
        return ConversationHandler.END
    keyboard = [[InlineKeyboardButton("🟢 Начало службы", callback_data="begin")],
                [InlineKeyboardButton("🟡 Служба уже идёт", callback_data="ongoing")]]
    await update.message.reply_text("Привет! Я считаю дни до дембеля (365 дней).\n\nВыбери вариант:", reply_markup=InlineKeyboardMarkup(keyboard))
    return CHOOSING

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = str(query.from_user.id)
    if query.data == "begin":
        user_start[user_id] = date.today().isoformat()
        save_users()
        await query.edit_message_text("✅ Отсчёт начат с сегодняшнего дня.\n\n" + make_countdown_text(user_start[user_id]))
        return ConversationHandler.END
    elif query.data == "ongoing":
        await query.edit_message_text("Введи номер дня службы (например: 30):\nОтменить: /cancel")
        return ASKING_DAY

async def ask_day(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    if not text.isdigit(): 
        await update.message.reply_text("Введи число!")
        return ASKING_DAY
    day_number = int(text)
    if day_number < 1 or day_number > TOTAL_DAYS:
        await update.message.reply_text(f"От 1 до {TOTAL_DAYS}!")
        return ASKING_DAY
    start_date = date.today() - timedelta(days=day_number - 1)
    user_id = str(update.effective_user.id)
    user_start[user_id] = start_date.isoformat()
    save_users()
    await update.message.reply_text(f"✅ Принято!\n\n" + make_countdown_text(user_start[user_id]))
    return ConversationHandler.END

async def days(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.effective_user.id)
    if user_id in user_start:
        await update.message.reply_text(make_countdown_text(user_start[user_id]))
    else:
        await update.message.reply_text("Напиши /start")

async def reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.effective_user.id)
    if user_id in user_start:
        del user_start[user_id]
        save_users()
    await update.message.reply_text("Сброшено. Напиши /start")
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Отменено. Напиши /start")
    return ConversationHandler.END

# --- РАССЫЛКА В 6 УТРА ---
async def daily_broadcast(context: ContextTypes.DEFAULT_TYPE):
    today = date.today()
    for user_id, start_date_str in list(user_start.items()):
        start_date = date.fromisoformat(start_date_str)
        day_number = (today - start_date).days + 1
        if 1 <= day_number <= TOTAL_DAYS:
            try:
                await context.bot.send_message(
                    chat_id=int(user_id), 
                    text="☀️ Доброе утро! Сводка на сегодня:\n\n" + make_countdown_text(start_date_str)
                )
            except Exception:
                pass

def main():
    app = Application.builder().token(TOKEN).build()

    # Ставим будильник на 06:00 по Москве
    moscow_tz = ZoneInfo("Europe/Moscow")
    app.job_queue.run_daily(daily_broadcast, time=time(hour=6, minute=0, tzinfo=moscow_tz))

    conv = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={CHOOSING: [CallbackQueryHandler(button_handler)], ASKING_DAY: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_day)]},
        fallbacks=[CommandHandler("cancel", cancel), CommandHandler("reset", reset)],
    )
    app.add_handler(conv)
    app.add_handler(CommandHandler("days", days))
    app.add_handler(CommandHandler("reset", reset))
    
    print("Бот запущен! Ждем 6 утра по МСК.")
    app.run_polling()

if __name__ == "__main__":
    main()
