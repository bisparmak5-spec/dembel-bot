import os
import json
import random
from datetime import date, timedelta, time
from zoneinfo import ZoneInfo
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes, ConversationHandler

TOKEN = os.environ.get("TOKEN")
TOTAL_DAYS = 365
DB_FILE = "users.json"
DIARY_FILE = "diary.json"

DATES_TEMPLATES = [
    {"id": "bday", "name": "🎂 День рождения"},
    {"id": "oath", "name": "🎖 Присяга"},
    {"id": "together", "name": "❤️ Вы уже вместе"},
    {"id": "meet", "name": "💌 День знакомства"}
]

MESSAGES = {
    "🎂 День рождения": "🎂 *С Днем Рождения, {name}!* 🎉\nЖелаем тебе крепкого здоровья, удачи, и скорейшего возвращения домой! Мы очень тобой гордимся!",
    "🎖 Присяга": "🎖 *Сегодня Присяга!*\nЭто очень важный день. Мы гордимся тобой и верим в тебя! Ты справишься! 💪",
    "❤️ Вы уже вместе": "❤️ *С годовщиной ваших отношений!*\nЛюбовь сильнее любых расстояний. Вы обязательно будете вместе! ✨",
    "💌 День знакомства": "💌 *С Днем знакомства вас!*\nПомнишь тот день? Это было начало чего-то прекрасного. Скучаем и ждем! ✨",
}

ASK_NAME, ASK_SERVICE_START, ASK_DAY_NUMBER, ASK_DATES, DIARY_MODE = range(5)

def load_json(filename):
    if os.path.exists(filename):
        with open(filename, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def save_json(data, filename):
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

user_data = load_json(DB_FILE)
diary_data = load_json(DIARY_FILE)

QUOTES = [
    "Каждый день приближает вас друг к другу. Держись! ❤️",
    "Ты сильнее, чем думаешь. Скоро он вернется!",
    "Время летит незаметно, когда ты ждешь его. Осталось совсем немного!",
    "Скучать — это тоже проявление любви.",
    "Пусть каждый новый день будет шагом к вашей встрече!",
    "Ты справляешься лучше, чем думаешь. Я в тебя верю.",
    "Его возвращение будет самым счастливым моментом для вас обоих.",
    "Помни, что ты не одна(один). Мы всегда рядом.",
    "Разлука закаляет чувства. Вы справитесь!",
    "Держи голову высоко. Самое сложное уже позади.",
]

def progress_bar(done, total, length=12):
    filled = int(length * done / total)
    return "█" * filled + "░" * (length - filled)

def parse_date(date_str):
    try:
        parts = date_str.split(".")
        if len(parts) == 3:
            day, month, year = map(int, parts)
            current_year = date.today().year
            if year > current_year: return None
            try: return date(year, month, day)
            except ValueError: return None
    except: pass
    return None

def get_stats(user_id: str) -> str:
    data = user_data.get(user_id)
    if not data or "start" not in data: return "Напиши /start"
    start_date = date.fromisoformat(data["start"])
    today = date.today()
    day_number = (today - start_date).days + 1
    days_left = TOTAL_DAYS - day_number
    if days_left < 0: days_left = 0
    dembel_date = start_date + timedelta(days=TOTAL_DAYS - 1)
    percent = min(100, int(day_number / TOTAL_DAYS * 100))
    bar = progress_bar(day_number, TOTAL_DAYS)
    text = (f"🎖 Солдат: *{data.get('name', 'Боец')}*\n"
            f"📆 День службы: {day_number} из {TOTAL_DAYS}\n"
            f"⏳ Осталось: *{days_left}* дней\n"
            f"📊 Прогресс: {bar} {percent}%\n"
            f"🎉 Дембель: {dembel_date.strftime('%d.%m.%Y')}")
    return text

def get_main_keyboard():
    keyboard = [
        [InlineKeyboardButton("📊 Статистика", callback_data="stats")],
        [InlineKeyboardButton("📅 Важные даты", callback_data="dates")],
        [InlineKeyboardButton("📖 Дневник ожидания", callback_data="diary_menu")],
        [InlineKeyboardButton("💌 Поддержка", callback_data="support")],
        [InlineKeyboardButton("⚙️ Настройки", callback_data="settings")],
    ]
    return InlineKeyboardMarkup(keyboard)

def get_back_keyboard():
    return InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Назад", callback_data="back_to_menu")]])

async def send_new_message(query, text, reply_markup=None):
    try: await query.message.delete()
    except: pass
    await query.message.chat.send_message(text, reply_markup=reply_markup, parse_mode="Markdown")

# --- СБРОС ---
async def reset_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.effective_user.id)
    if user_id in user_data:
        del user_data[user_id]
        save_json(user_data, DB_FILE)
    await update.message.reply_text("🔄 Все данные сброшены. Напиши /start, чтобы начать заново.")
    return ConversationHandler.END

# --- Старт ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message: return
    user_id = str(update.effective_user.id)
    if user_id in user_data and "start" in user_data[user_id]:
        await update.message.reply_text(get_stats(user_id), parse_mode="Markdown", reply_markup=get_main_keyboard())
        return ConversationHandler.END

    msg = await update.message.reply_text("Привет! Я помогу тебе скоротать время ожидания.\n\nКак зовут твоего солдата?")
    context.user_data['last_bot_msg_id'] = msg.message_id
    return ASK_NAME

async def ask_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text: return ASK_NAME
    user_id = str(update.effective_user.id)
    name = update.message.text.strip().capitalize()
    if user_id not in user_data: user_data[user_id] = {}
    user_data[user_id]["name"] = name
    save_json(user_data, DB_FILE)
    
    if 'last_bot_msg_id' in context.user_data:
        try: await context.bot.delete_message(chat_id=user_id, message_id=context.user_data['last_bot_msg_id'])
        except: pass

    keyboard = [[InlineKeyboardButton("🟢 Начало службы", callback_data="begin")],
                [InlineKeyboardButton("🟡 Служба уже идёт", callback_data="ongoing")]]
    msg = await update.message.reply_text(f"Записал! Имя солдата: {name}.\n\nТеперь выбери вариант:", reply_markup=InlineKeyboardMarkup(keyboard))
    context.user_data['last_bot_msg_id'] = msg.message_id
    return ASK_SERVICE_START

async def ask_service_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = str(query.from_user.id)

    if query.data == "begin":
        user_data[user_id]["start"] = date.today().isoformat()
        save_json(user_data, DB_FILE)
        msg = await query.edit_message_text("✅ Отсчёт начат с сегодняшнего дня!")
        context.user_data['last_bot_msg_id'] = msg.message_id
        context.user_data['temp_dates'] = {}
        context.user_data['date_index'] = 0
        await ask_next_date(user_id, context)
        return ASK_DATES
    elif query.data == "ongoing":
        msg = await query.edit_message_text("Введи номер дня службы (например: 30):")
        context.user_data['last_bot_msg_id'] = msg.message_id
        return ASK_DAY_NUMBER

async def ask_day_number(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text: return ASK_DAY_NUMBER
    text = update.message.text.strip()
    user_id = str(update.effective_user.id)
    
    if not text.isdigit(): 
        await update.message.reply_text("Введи число!")
        return ASK_DAY_NUMBER
    day_number = int(text)
    if day_number < 1 or day_number > TOTAL_DAYS:
        await update.message.reply_text(f"От 1 до {TOTAL_DAYS}!")
        return ASK_DAY_NUMBER

    if 'last_bot_msg_id' in context.user_data:
        try: await context.bot.delete_message(chat_id=user_id, message_id=context.user_data['last_bot_msg_id'])
        except: pass

    start_date = date.today() - timedelta(days=day_number - 1)
    user_data[user_id]["start"] = start_date.isoformat()
    save_json(user_data, DB_FILE)

    context.user_data['temp_dates'] = {}
    context.user_data['date_index'] = 0
    await ask_next_date(user_id, context)
    return ASK_DATES

async def ask_next_date(user_id, context):
    index = context.user_data.get('date_index', 0)
    if index < len(DATES_TEMPLATES):
        template = DATES_TEMPLATES[index]
        if 'last_bot_msg_id' in context.user_data:
            try: await context.bot.delete_message(chat_id=user_id, message_id=context.user_data['last_bot_msg_id'])
            except: pass

        msg = await context.bot.send_message(chat_id=user_id, 
                                       text=f"Когда {template['name']}? Напиши в формате **ДД.ММ.ГГГГ** (например, `16.04.2000`):",
                                       reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Пропустить ⏩", callback_data="skip_date")]]),
                                       parse_mode="Markdown")
        context.user_data['last_bot_msg_id'] = msg.message_id
    else:
        user_data[user_id]["dates"] = context.user_data.get('temp_dates', {})
        save_json(user_data, DB_FILE)
        await context.bot.send_message(chat_id=user_id, text="Все даты записаны! Вот твоя статистика:", reply_markup=get_main_keyboard())
        await context.bot.send_message(chat_id=user_id, text=get_stats(user_id), parse_mode="Markdown")
        context.user_data.clear()

async def ask_dates(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text: return ASK_DATES
    user_id = str(update.effective_user.id)
    index = context.user_data.get('date_index', 0)
    template = DATES_TEMPLATES[index]

    text = update.message.text.strip()
    parsed = parse_date(text)
    if not parsed:
        await update.message.reply_text("❌ *Ошибка!* Либо неверный формат (нужно ДД.ММ.ГГГГ, например 16.04.2000), либо год больше текущего, либо дата не существует.\n\nПопробуй снова:", parse_mode="Markdown")
        return ASK_DATES
    
    if 'last_bot_msg_id' in context.user_data:
        try: await context.bot.delete_message(chat_id=user_id, message_id=context.user_data['last_bot_msg_id'])
        except: pass
    
    if 'temp_dates' not in context.user_data: context.user_data['temp_dates'] = {}
    context.user_data['temp_dates'][template['name']] = text
    msg = await context.bot.send_message(chat_id=user_id, text=f"✅ {template['name']}: {text}")
    context.user_data['last_bot_msg_id'] = msg.message_id

    context.user_data['date_index'] = index + 1
    await ask_next_date(user_id, context)
    
    if context.user_data['date_index'] >= len(DATES_TEMPLATES): return ConversationHandler.END
    return ASK_DATES

async def skip_date(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data['date_index'] = context.user_data.get('date_index', 0) + 1
    user_id = str(query.from_user.id)
    
    try: await query.message.delete()
    except: pass
    await ask_next_date(user_id, context)
    
    if context.user_data['date_index'] >= len(DATES_TEMPLATES): return ConversationHandler.END
    return ASK_DATES

# --- Кнопки меню (ЖЕЛЕЗОБЕТОННАЯ ОБРАБОТКА) ---
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = str(query.from_user.id)

    # Жестко сбрасываем состояния, чтобы бот вышел из любых диалогов (ввода дат/имени)
    context.user_data['in_diary_mode'] = False 

    if query.data == "stats":
        await send_new_message(query, get_stats(user_id), reply_markup=get_back_keyboard())
    elif query.data == "dates":
        dates = user_data.get(user_id, {}).get("dates", {})
        text = "📅 *Твои важные даты:*\n\n"
        if not dates: text += "Пока пусто."
        for name, d in dates.items():
            text += f"{name}: *{d}*\n"
        if "start" in user_data.get(user_id, {}):
            start_date = date.fromisoformat(user_data[user_id]["start"])
            equator_date = start_date + timedelta(days=182)
            text += f"🎉 Экватор службы: *{equator_date.strftime('%d.%m.%Y')}* (бот поздравит сам)\n"
        await send_new_message(query, text, reply_markup=get_back_keyboard())
    elif query.data == "support":
        quote = random.choice(QUOTES)
        await send_new_message(query, f"💖 {quote}", reply_markup=get_back_keyboard())
    elif query.data == "diary_menu":
        keyboard = [
            [InlineKeyboardButton("✍️ Написать запись", callback_data="diary_write")],
            [InlineKeyboardButton("📖 Прочитать записи", callback_data="diary_read")],
            [InlineKeyboardButton("⬅️ Назад", callback_data="back_to_menu")]
        ]
        await send_new_message(query, "📖 *Дневник ожидания*\nЧто хочешь сделать?", reply_markup=InlineKeyboardMarkup(keyboard))
    elif query.data == "diary_write":
        context.user_data['in_diary_mode'] = True # Включаем флаг!
        await send_new_message(query, "Напиши свою мысль, и я её сохраню:", reply_markup=get_back_keyboard())
    elif query.data == "diary_read":
        records = diary_data.get(user_id, [])
        if not records:
            await send_new_message(query, "Твой дневник пока пуст.", reply_markup=get_back_keyboard())
        else:
            text = "📖 *Твои записи:*\n\n"
            for rec in records[-10:]:
                text += f"📅 {rec['date']}:\n_{rec['text']}_\n\n"
            await send_new_message(query, text, reply_markup=get_back_keyboard())
    elif query.data == "settings":
        name = user_data.get(user_id, {}).get("name", "не указано")
        keyboard = [
            [InlineKeyboardButton("🔄 Сбросить всё", callback_data="confirm_reset")],
            [InlineKeyboardButton("⬅️ Назад", callback_data="back_to_menu")]
        ]
        await send_new_message(query, f"⚙️ *Настройки*\n\nИмя солдата: {name}\n\nЕсли хочешь начать заново, нажми кнопку ниже.", reply_markup=InlineKeyboardMarkup(keyboard))
    elif query.data == "confirm_reset":
        if user_id in user_data:
            del user_data[user_id]
            save_json(user_data, DB_FILE)
        await send_new_message(query, "🔄 Все данные удалены. Напиши /start, чтобы начать заново.")
    elif query.data == "back_to_menu":
        await send_new_message(query, "Главное меню:", reply_markup=get_main_keyboard())

# Обработчик текста. Он смотрит на флаг, чтобы понять, куда сохранять текст.
async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text: return
    
    # Если бот в режиме дневника - сохраняем запись
    if context.user_data.get('in_diary_mode'):
        user_id = str(update.effective_user.id)
        text = update.message.text.strip()
        
        if text.lower() in ["назад", "⬅️ назад", "back"]:
            return

        if user_id not in diary_data: diary_data[user_id] = []
        diary_data[user_id].append({"date": date.today().strftime("%d.%m.%Y"), "text": text})
        save_json(diary_data, DIARY_FILE)
        
        context.user_data['in_diary_mode'] = False
        quote = random.choice(QUOTES)
        await update.message.reply_text(f"Запись сохранена! 🖋\n\n💖 {quote}", reply_markup=get_main_keyboard())
        return

    # Если это обычный текст и бот не в дневнике, мы ничего не делаем (или можно переспросить)
    # Но диалог настройки мы обрабатываем отдельно, поэтому сюда попадают только случайные сообщения.
    await update.message.reply_text("Я тебя не понял. Воспользуйся кнопками меню ниже или напиши /start", reply_markup=get_main_keyboard())

# --- Ежедневная рассылка ---
async def daily_broadcast(context: ContextTypes.DEFAULT_TYPE):
    today = date.today()
    today_str = today.strftime("%d.%m")
    for user_id, data in list(user_data.items()):
        if "start" not in data: continue
        holiday_text = ""
        for name, d in data.get("dates", {}).items():
            try:
                d_day_month = ".".join(d.split(".")[:2])
                if d_day_month == today_str:
                    template = MESSAGES.get(name, f"❤️ Сегодня важный день: {name}! Поздравляем!")
                    text = template.format(name=data.get('name', 'Боец'))
                    holiday_text += text + "\n\n"
            except: pass
        start_date = date.fromisoformat(data["start"])
        day_number = (today - start_date).days + 1
        if day_number == 183:
            holiday_text += "🎉 *Сегодня ЭКВАТОР твой службы!*\nПоловина пути пройдена! Так держать! 🚀\n\n"
        if 1 <= day_number <= TOTAL_DAYS or holiday_text:
            try:
                quote = random.choice(QUOTES)
                msg = f"☀️ Доброе утро!\n\n{holiday_text}"
                if not holiday_text:
                    msg += get_stats(user_id) + "\n\n"
                msg += f"💖 {quote}"
                await context.bot.send_message(chat_id=int(user_id), text=msg, parse_mode="Markdown")
            except: pass

def main():
    app = Application.builder().token(TOKEN).build()
    moscow_tz = ZoneInfo("Europe/Moscow")
    app.job_queue.run_daily(daily_broadcast, time=time(hour=9, minute=0, tzinfo=moscow_tz))

    # Диалог ТОЛЬКО для настройки (имя, служба, даты)
    conv = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            ASK_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_name)],
            ASK_SERVICE_START: [CallbackQueryHandler(ask_service_start)],
            ASK_DAY_NUMBER: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_day_number)],
            ASK_DATES: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, ask_dates),
                CallbackQueryHandler(skip_date, pattern="skip_date")
            ],
        },
        fallbacks=[CommandHandler("reset", reset_command)],
        allow_reentry=True
    )
    
    # Добавляем обработчики в правильном порядке
    app.add_handler(conv)
    app.add_handler(CommandHandler("reset", reset_command))
    
    # Сначала кнопки (меню), потом текст (дневник)
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    
    print("Бот запущен!")
    app.run_polling()

if __name__ == "__main__":
    main()
