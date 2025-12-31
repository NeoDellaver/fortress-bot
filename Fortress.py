import asyncio
import httpx
import sqlite3
import os
import random
from datetime import datetime, timezone, timedelta
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from dotenv import load_dotenv

# Загружаем переменные из .env
load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
YANDEX_API_KEY = os.getenv("YANDEX_API_KEY")
ADMIN_USER_ID = int(os.getenv("ADMIN_USER_ID"))
MODEL_URI = os.getenv("MODEL_URI")

if not all([BOT_TOKEN, YANDEX_API_KEY, ADMIN_USER_ID, MODEL_URI]):
    raise ValueError("❌ Отсутствуют переменные в .env!")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
DB_FILE = "krepost.db"

CATEGORIES = ["Тело", "Ум", "Работа", "Общее"]

BUILDER_QUOTES = [
    "Слабость просит. Сила делает.",
    "Ты не ждёшь вдохновения. Ты даёшь ему причину прийти.",
    "Стена не спрашивает, хочешь ли ты класть камень. Она просто стоит — или рушится.",
    "Ты не герой. Ты — тот, кто не ушёл.",
    "Долг — не чувство. Долг — действие.",
    "Крепость не благодарит. Она защищает — тех, кто её строил.",
    "Тишина после дела громче любой похвалы.",
    "Если не сейчас — зачем тогда?",
    "Ты пришёл не за сочувствием. Ты пришёл строить. Строй.",
    "Время решать — не жаловаться."
]

# Активные тревожные сессии
active_distress_sessions = set()

def get_moscow_time():
    return datetime.now(timezone(timedelta(hours=3)))

def get_current_day_of_year():
    return get_moscow_time().timetuple().tm_yday

def get_today_str():
    return get_moscow_time().strftime("%Y-%m-%d")

def init_db():
    if os.path.exists(DB_FILE):
        try:
            conn = sqlite3.connect(DB_FILE)
            c = conn.cursor()
            c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='users'")
            if c.fetchone():
                c.execute("PRAGMA table_info(users)")
                cols = [row[1] for row in c.fetchall()]
                if "admin_current_category_index" in cols:
                    conn.close()
                    return
            conn.close()
        except Exception:
            pass
        os.remove(DB_FILE)

    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE users (
            user_id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            profile_key TEXT NOT NULL,
            current_day INTEGER DEFAULT 1,
            last_reset_date TEXT,
            last_completed_day INTEGER DEFAULT 0,
            admin_current_category_index INTEGER DEFAULT 0,
            total_gold INTEGER DEFAULT 0,
            streak_days INTEGER DEFAULT 0,
            last_active TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    c.execute('''
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY,
            profile_key TEXT NOT NULL,
            category TEXT NOT NULL,
            day_in_category INTEGER NOT NULL,
            phase INTEGER NOT NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            caption TEXT NOT NULL,
            gold_reward INTEGER NOT NULL,
            UNIQUE(profile_key, category, day_in_category)
        )
    ''')
    conn.commit()
    conn.close()
    generate_tasks()

def generate_tasks():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    profiles = ["teen_male", "teen_female", "adult_male", "adult_female"]
    
    for profile in profiles:
        is_teen = "teen" in profile
        is_male = "male" in profile
        
        for category in CATEGORIES:
            for day_in_cat in range(1, 93):
                if day_in_cat <= 23:
                    phase, gold = 1, 10
                elif day_in_cat <= 46:
                    phase, gold = 2, 25
                elif day_in_cat <= 69:
                    phase, gold = 3, 40
                else:
                    phase, gold = 4, 60
                
                if category == "Тело":
                    if is_teen:
                        if is_male:
                            title = "Активное утро"
                            desc = "Сделайте 15 прыжков на месте и 10 минут растяжки." if phase == 1 else \
                                   "3 подхода по 15 приседаний + 10 минут йоги." if phase == 2 else \
                                   "Комплекс: 50 прыжков, 30 отжиманий от стола." if phase == 3 else \
                                   "Интенсив: 100 прыжков, 50 отжиманий, 20 минут йоги."
                            caption = "Твоя энергия — как солнце над крепостью." if phase == 1 else \
                                      "Гибкость — твоя суперсила." if phase == 2 else \
                                      "Сила и гибкость — твои башни." if phase == 3 else \
                                      "Ты — мастер своего тела."
                        else:
                            title = "Гибкость и сила"
                            desc = "Сделайте 10 минут растяжки и 15 приседаний." if phase == 1 else \
                                   "3 подхода по 20 приседаний + 15 минут йоги." if phase == 2 else \
                                   "Комплекс: 60 приседаний, 30 минут йоги." if phase == 3 else \
                                   "Марафон: 120 приседаний, 45 минут йоги."
                            caption = "Гибкость — основа твоей крепости." if phase == 1 else \
                                      "Твоя выносливость — как стены крепости." if phase == 2 else \
                                      "Сила в мягкости — твоя философия." if phase == 3 else \
                                      "Ты — гармония тела и духа."
                    else:
                        if is_male:
                            title = "Силовая тренировка"
                            desc = "Сделайте 10 приседаний и 10 отжиманий." if phase == 1 else \
                                   "3 подхода по 20 приседаний с паузой." if phase == 2 else \
                                   "50 приседаний, 30 отжиманий, 20 выпадов." if phase == 3 else \
                                   "4 раунда: 25 прыжков, 20 отжиманий, бёрпи."
                            caption = "Фундамент крепости — в первом движении." if phase == 1 else \
                                      "Сила растёт в повторении." if phase == 2 else \
                                      "Твоя дисциплина — сталь в стенах." if phase == 3 else \
                                      "Ты — кузнец своей силы."
                        else:
                            title = "Комплексная тренировка"
                            desc = "Сделайте 15 приседаний и 10 минут растяжки." if phase == 1 else \
                                   "3 подхода по 25 приседаний + 20 минут йоги." if phase == 2 else \
                                   "60 приседаний, 40 минут йоги, 1.5 мин планки." if phase == 3 else \
                                   "Интенсив: 100 приседаний, 60 минут йоги, 3 мин планки."
                            caption = "Твоя сила — основа крепости." if phase == 1 else \
                                      "Выносливость — твой щит." if phase == 2 else \
                                      "Гармония — твоя суперсила." if phase == 3 else \
                                      "Ты — архитектор своего тела!"
                
                elif category == "Ум":
                    if is_teen:
                        title = "Развитие разума"
                        desc = "Прочитайте 5 страниц книги." if phase == 1 else \
                               "Выучите 10 новых слов на иностранном языке." if phase == 2 else \
                               "Решите 3 логические задачи." if phase == 3 else \
                               "Напишите эссе на 300 слов."
                        caption = "Каждая страница — кирпичик в башне знаний." if phase == 1 else \
                                  "Слова — мосты между крепостями." if phase == 2 else \
                                  "Разум — фонарь над цитаделью." if phase == 3 else \
                                  "Твои мысли — летопись великой крепости."
                    else:
                        title = "Интеллектуальный рост"
                        desc = "Напишите 3 страницы потоком сознания." if phase == 1 else \
                               "Прочитайте главу сложной книги." if phase == 2 else \
                               "Пройдите модуль онлайн-курса." if phase == 3 else \
                               "Напишите философское эссе."
                        caption = "Ясность рождается в движении пера." if phase == 1 else \
                                  "Знания без размышления — пустой чердак." if phase == 2 else \
                                  "Практика — лучший учитель." if phase == 3 else \
                                  "Твоя мудрость — украсит крепость."
                
                elif category == "Работа":
                    if is_teen:
                        title = "Профессиональные навыки"
                        desc = "Помогите родителям с делами 30 минут." if phase == 1 else \
                               "Научитесь новому навыку из YouTube." if phase == 2 else \
                               "Создайте проект и покажите другу." if phase == 3 else \
                               "Проведите презентацию проекта."
                        caption = "Труд — школа для строителей." if phase == 1 else \
                                  "Навыки — инструменты мастера." if phase == 2 else \
                                  "Проект — твой вклад в крепость." if phase == 3 else \
                                  "Ты — строитель будущего!"
                    else:
                        title = "Карьерное развитие"
                        desc = "Запишите 1 цель на день." if phase == 1 else \
                               "Проанализируйте свой доход/расход." if phase == 2 else \
                               "Проведите встречу с ментором." if phase == 3 else \
                               "Запустите свой мини-проект."
                        caption = "Цели — карты для строителей." if phase == 1 else \
                                  "Финансовая ясность — крепкие ворота." if phase == 2 else \
                                  "Мудрость других — укрепляет стены." if phase == 3 else \
                                  "Творение — венец мастерства."
                
                else:  # Общее
                    if is_teen:
                        title = "Эмоциональное развитие"
                        desc = "Поблагодарите маму или папу." if phase == 1 else \
                               "Сделайте комплимент 3 людям." if phase == 2 else \
                               "Проведите 1 час без гаджетов с семьёй." if phase == 3 else \
                               "Организуйте встречу друзей."
                        caption = "Слово 'спасибо' — колокол на башне." if phase == 1 else \
                                  "Доброта — лучший цемент для связей." if phase == 2 else \
                                  "Связи — крепче любого камня." if phase == 3 else \
                                  "Ты — центр своей крепости."
                    else:
                        if phase == 1:
                            title = "Личностный рост"
                            desc = "Поблагодарите одного человека."
                            caption = "Доброта — цемент для связей."
                        elif phase == 2:
                            title = "Личностный рост"
                            desc = "Проведите 15 минут на природе."
                            caption = "Природа — лучший лекарь для стен."
                        elif phase == 3:
                            title = "Личностный рост"
                            desc = "Напишите письмо благодарности себе."
                            caption = "Самоуважение — флаг над цитаделью."
                        else:
                            phase4_tasks = [
                                ("Ритуал заботы", "Создайте утренний ритуал: 5 минут тишины, стакан воды, благодарность.", "Ты — хранитель своей крепости."),
                                ("Цифровая гигиена", "Удалите 10 ненужных приложений и отпишитесь от 5 спам-рассылок.", "Освобождение — начало ясности."),
                                ("Финансовый аудит", "Проверьте все подписки и отмените ненужные.", "Свобода начинается с контроля."),
                                ("Пространство", "Сделайте генеральную уборку одного ящика или полки.", "Порядок снаружи — порядок внутри."),
                                ("Отношения", "Напишите человеку, которого давно не видели, простое «Как ты?»", "Связи — крепче камня."),
                                ("Мечта", "Опишите в деталях свою жизнь через 5 лет.", "Мечта — компас твоей крепости."),
                                ("Прощение", "Напишите письмо (не отправляя) тому, кого не можете простить.", "Освобождение — твой долг перед собой."),
                                ("Тишина", "Проведите 20 минут в полной тишине без гаджетов.", "В тишине рождаются решения."),
                                ("Сила", "Составьте список из 10 своих сильных сторон и перечитайте его.", "Ты сильнее, чем думаешь."),
                                ("Поток", "Займитесь тем, что приносит состояние потока (рисование, код, музыка).", "Поток — источник твоей энергии."),
                                ("Письмо будущему", "Напишите письмо себе через год. Сохраните и запечатайте.", "Ты — мост между сегодня и завтра."),
                                ("Ресурсы", "Составьте список из 5 источников вдохновения (книги, люди, места).", "Знай, где брать силы."),
                                ("Границы", "Определите одну зону, где вы говорите «нет» чаще.", "Границы — стены твоей крепости."),
                                ("Здоровье", "Запишитесь на профилактический осмотр или чек-ап.", "Забота о теле — долг строителя."),
                                ("Время", "Проанализируйте, как вы тратите время. Уберите один пожиратель.", "Время — твой главный ресурс."),
                                ("Учитель", "Найдите одного человека, у которого вы можете учиться в новом году.", "Мудрость — дар тех, кто идёт впереди."),
                                ("Благодарность", "Напишите 10 вещей, за которые вы благодарны в этом году.", "Благодарность — свет в башне."),
                                ("Отпуск", "Спланируйте хотя бы один выходной день «никуда».", "Покой — твой союзник."),
                                ("Цель", "Сформулируйте одну большую цель на следующий год.", "Цель — звезда над крепостью."),
                                ("Прощание", "Мысленно попрощайтесь с одним привычным ярлыком («я неудачник», «я слабый»).", "Ты — не твои ярлыки."),
                                ("Поддержка", "Свяжитесь с человеком, который вам дорог, без повода.", "Забота — двусторонняя дорога."),
                                ("Рефлексия", "Ответьте: «Что я узнал о себе в этом году?»", "Самопознание — основа роста."),
                                ("Символ", "Выберите символ года и носите его (браслет, обои, записка).", "Символ — напоминание о силе.")
                            ]
                            idx = day_in_cat - 70
                            title, desc, caption = phase4_tasks[idx % len(phase4_tasks)]

                c.execute('''
                    INSERT OR REPLACE INTO tasks 
                    (profile_key, category, day_in_category, phase, title, description, caption, gold_reward)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (profile, category, day_in_category, phase, title, desc, caption, gold))

    conn.commit()
    conn.close()

def get_user(user_id):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    row = c.fetchone()
    conn.close()
    if row:
        return {
            "user_id": row[0], "name": row[1], "profile_key": row[2],
            "current_day": row[3],
            "last_reset_date": row[4],
            "last_completed_day": row[5],
            "admin_current_category_index": row[6],
            "total_gold": row[7], "streak_days": row[8],
            "last_active": row[9]
        }
    return None

def create_user(user_id, name, profile_key):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    today = get_today_str()
    c.execute('''
        INSERT INTO users (
            user_id, name, profile_key, current_day, last_reset_date, 
            last_completed_day, admin_current_category_index, last_active
        ) VALUES (?, ?, ?, 1, ?, 0, 0, ?)
    ''', (user_id, name, profile_key, today, today))
    conn.commit()
    conn.close()

def update_user(user_id, **kwargs):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    set_clause = []
    values = []
    for key, value in kwargs.items():
        set_clause.append(f"{key} = ?")
        values.append(value)
    values.append(user_id)
    c.execute(f"UPDATE users SET {', '.join(set_clause)} WHERE user_id = ?", values)
    conn.commit()
    conn.close()

def get_task_for_calendar_day(profile_key, calendar_day):
    category_index = (calendar_day - 1) % 4
    category = CATEGORIES[category_index]
    
    if calendar_day <= 90:
        phase_range = (1, 23)
        gold = 10
    elif calendar_day <= 180:
        phase_range = (24, 46)
        gold = 25
    elif calendar_day <= 270:
        phase_range = (47, 69)
        gold = 40
    else:
        phase_range = (70, 92)
        gold = 60
    
    day_in_category = random.randint(phase_range[0], phase_range[1])
    
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT title, description, caption FROM tasks WHERE profile_key = ? AND category = ? AND day_in_category = ?", 
              (profile_key, category, day_in_category))
    row = c.fetchone()
    conn.close()
    
    if row:
        return {
            "category": category,
            "title": row[0],
            "description": row[1],
            "caption": row[2],
            "gold_reward": gold
        }
    else:
        return {
            "category": category,
            "title": "Задание дня",
            "description": "Сделайте шаг к развитию.",
            "caption": "Каждый день — камень в стене.",
            "gold_reward": gold
        }

def should_reset_today(user):
    if not user["last_reset_date"]:
        return True
    return get_today_str() > user["last_reset_date"]

def get_age_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="До 16 лет", callback_data="age_teen")],
        [InlineKeyboardButton(text="16 лет и старше", callback_data="age_adult")]
    ])

def get_gender_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Мужчина", callback_data="gender_male")],
        [InlineKeyboardButton(text="Женщина", callback_data="gender_female")]
    ])

def get_task_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Выполнено", callback_data="done")],
        [InlineKeyboardButton(text="🔄 Нужна адаптация", callback_data="adapt")]
    ])

def is_distress_message(text: str) -> bool:
    if not text:
        return False
    text = text.lower()
    distress_keywords = {
        "бьют", "удар", "побили", "избили", "толкнул", "ударили", "насилие",
        "обижают", "обидел", "обидно", "ненавидят", "ругают", "оскорбляют",
        "не могу", "бессилен", "устал жить", "хочу умереть", "лучше бы я умер",
        "депрессия", "суицид", "конец", "сдаюсь", "нет сил",
        "никто не любит", "один", "всё плохо", "помогите", "спасите",
        "боюсь", "страшно", "никто не понимает", "не вынесу", "давит", "душит",
        "угрожают", "шантаж", "травят", "издеваются", "паника", "кризис"
    }
    return any(word in text for word in distress_keywords)

async def notify_admin_about_distress(user: dict, message_text: str):
    try:
        warning_text = (
            "🚨 **КРИТИЧЕСКОЕ СООБЩЕНИЕ**\n"
            f"❗ *ID:* `{user['user_id']}`\n"
            f"👤 *Имя:* {user['name']}\n"
            f"📅 День: {user['current_day']} | 💰 Золото: {user['total_gold']}\n\n"
            f"💬 *Текст:*\n> {message_text}\n\n"
            "👉 *Ответь пользователю напрямую.*\n"
            "📌 Формат: `ID: Твой ответ`"
        )
        await bot.send_message(chat_id=ADMIN_USER_ID, text=warning_text, parse_mode="Markdown")
        active_distress_sessions.add(user["user_id"])
    except Exception as e:
        print(f"Ошибка уведомления: {e}")

@dp.message(Command("start"))
async def start(message: types.Message):
    init_db()
    user_id = message.from_user.id
    user = get_user(user_id)
    if not user:
        name = message.from_user.first_name or "Друг"
        await message.answer(
            f"Привет, {name}.\n"
            "Я — тренер бота «Крепость».\n"
            "Каждый день — одно задание: Тело → Ум → Работа → Общее.\n"
            "Сложность растёт. Награда — золото.\n"
            "Сначала — твой профиль:",
            reply_markup=get_age_keyboard()
        )
    else:
        await send_current_task(message, user)

@dp.callback_query(lambda c: c.data.startswith("age_"))
async def age_callback(callback: types.CallbackQuery):
    await callback.message.edit_text("Пол:", reply_markup=get_gender_keyboard())
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("gender_"))
async def gender_callback(callback: types.CallbackQuery):
    age_group = "teen" if "До 16 лет" in callback.message.text else "adult"
    gender = "male" if callback.data == "gender_male" else "female"
    profile_key = f"{age_group}_{gender}"
    
    user_id = callback.from_user.id
    name = callback.from_user.first_name or "Друг"
    create_user(user_id, name, profile_key)
    
    await callback.message.edit_text("Готов. Пиши /task")
    await callback.answer()

@dp.message(Command("task"))
async def task_command(message: types.Message):
    user = get_user(message.from_user.id)
    if not user:
        await message.answer("Сначала /start")
        return
    await send_current_task(message, user)

@dp.message(Command("next"))
async def next_task(message: types.Message):
    if message.from_user.id != ADMIN_USER_ID:
        return
    user = get_user(ADMIN_USER_ID)
    if not user:
        await message.answer("Сначала /start")
        return
    current_index = user["admin_current_category_index"]
    category = CATEGORIES[current_index]
    current_day = get_current_day_of_year()
    if current_day <= 90:
        phase_range = (1, 23)
        gold = 10
    elif current_day <= 180:
        phase_range = (24, 46)
        gold = 25
    elif current_day <= 270:
        phase_range = (47, 69)
        gold = 40
    else:
        phase_range = (70, 92)
        gold = 60
    day_in_category = random.randint(phase_range[0], phase_range[1])
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT title, description, caption FROM tasks WHERE profile_key = ? AND category = ? AND day_in_category = ?", 
              (user["profile_key"], category, day_in_category))
    row = c.fetchone()
    conn.close()
    if not row:
        title, desc, caption = "Задание дня", "Сделайте шаг к развитию.", "Каждый день — камень в стене."
    else:
        title, desc, caption = row[0], row[1], row[2]
    next_index = (current_index + 1) % 4
    update_user(ADMIN_USER_ID, admin_current_category_index=next_index)
    await message.answer(
        f"⏭️ **НОВОЕ задание (админ-режим)**\n"
        f"🪨 **Категория: {category}**\n"
        f"**{title}**\n\n"
        f"{desc}\n\n"
        f"_{caption}_\n\n"
        f"💰 Награда: {gold} золота",
        parse_mode="Markdown",
        reply_markup=get_task_keyboard()
    )

@dp.message(Command("force"))
async def force_task(message: types.Message):
    if message.from_user.id != ADMIN_USER_ID:
        await message.answer("Команда только для админа.")
        return
    user = get_user(ADMIN_USER_ID)
    if not user:
        await message.answer("Сначала зарегистрируйся через /start")
        return
    current_day = get_current_day_of_year()
    today = get_today_str()
    update_user(ADMIN_USER_ID, current_day=current_day, last_reset_date=today, last_completed_day=0)
    await send_current_task(message, user)

async def send_current_task(message: types.Message, user: dict):
    user_id = user["user_id"]
    today = get_today_str()
    if user_id == ADMIN_USER_ID:
        current_day = get_current_day_of_year()
        task = get_task_for_calendar_day(user["profile_key"], current_day)
        await message.answer(
            f"👑 **АДМИН-РЕЖИМ**\n"
            f"🪨 **День {current_day} | {task['category']}**\n"
            f"**{task['title']}**\n\n"
            f"{task['description']}\n\n"
            f"_{task['caption']}_\n\n"
            f"💰 Награда: {task['gold_reward']} золота\n"
            f"📆 Сегодня: {today}",
            parse_mode="Markdown",
            reply_markup=get_task_keyboard()
        )
        return
    if should_reset_today(user):
        new_day = get_current_day_of_year()
        update_user(
            user["user_id"],
            current_day=new_day,
            last_reset_date=today,
            last_active=today
        )
        user["current_day"] = new_day
        user["last_reset_date"] = today
    task = get_task_for_calendar_day(user["profile_key"], user["current_day"])
    await message.answer(
        f"🪨 **День {user['current_day']} | {task['category']}**\n"
        f"**{task['title']}**\n\n"
        f"{task['description']}\n\n"
        f"_{task['caption']}_\n\n"
        f"💰 Награда: {task['gold_reward']} золота",
        parse_mode="Markdown",
        reply_markup=get_task_keyboard()
    )

@dp.callback_query(lambda c: c.data == "done")
async def done_callback(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    user = get_user(user_id)
    today = get_today_str()
    current_day = get_current_day_of_year()
    if user_id == ADMIN_USER_ID:
        task = get_task_for_calendar_day(user["profile_key"], current_day)
        update_user(user_id, total_gold=user["total_gold"] + task["gold_reward"], last_active=today)
        quote = random.choice(BUILDER_QUOTES)
        await callback.message.edit_text(
            f"👑 **АДМИН: задание выполнено принудительно!**\n"
            f"✅ **{task['category']}** — выполнено!\n"
            f"💰 +{task['gold_reward']} золота\n\n"
            f"_{quote}_",
            parse_mode="Markdown"
        )
        await callback.answer("Админ-режим: задание выполнено!")
        return
    if user["last_completed_day"] == current_day:
        await callback.answer("Задание уже выполнено! Жди завтра.", show_alert=True)
        return
    if user["last_reset_date"] != today:
        await callback.answer("Сначала получи сегодняшнее задание через /task")
        return
    task = get_task_for_calendar_day(user["profile_key"], current_day)
    update_user(
        user_id,
        total_gold=user["total_gold"] + task["gold_reward"],
        last_active=today,
        last_completed_day=current_day
    )
    quote = random.choice(BUILDER_QUOTES)
    await callback.message.edit_text(
        f"✅ **{task['category']}** — выполнено!\n"
        f"💰 +{task['gold_reward']} золота\n\n"
        f"Твоя крепость растёт! Завтра — новое задание.\n\n"
        f"_{quote}_",
        parse_mode="Markdown"
    )
    await callback.answer()

@dp.callback_query(lambda c: c.data == "adapt")
async def adapt_callback(callback: types.CallbackQuery):
    await callback.message.edit_text(
        "Даже крепость ждёт рассвета. Завтра — новое задание."
    )
    await callback.answer()

@dp.message(Command("progress"))
async def progress_command(message: types.Message):
    user = get_user(message.from_user.id)
    if not user:
        await message.answer("Сначала зарегистрируйся через /start")
        return
    current_day = user["current_day"]
    category = CATEGORIES[(current_day - 1) % 4]
    next_category = CATEGORIES[current_day % 4]
    if message.from_user.id == ADMIN_USER_ID:
        await message.answer(
            f"👑 **АДМИН-ПАНЕЛЬ**\n"
            f"📊 **Твоя крепость**\n"
            f"Сегодня: **День {current_day} | {category}**\n"
            f"Завтра: **{next_category}**\n"
            f"Всего золота: {user['total_gold']}\n"
            f"Уровень: {get_level(user['total_gold'])}\n"
            f"Последнее выполнение: {user['last_completed_day']}"
        )
        return
    await message.answer(
        f"📊 **Твоя крепость**\n"
        f"Сегодня: **День {current_day} | {category}**\n"
        f"Завтра: **{next_category}**\n"
        f"Всего золота: {user['total_gold']}\n"
        f"Уровень: {get_level(user['total_gold'])}"
    )

def get_level(gold):
    if gold >= 6001: return "Легенда"
    elif gold >= 3001: return "Архитектор"
    elif gold >= 1501: return "Мастер"
    elif gold >= 501: return "Строитель"
    else: return "Новичок"

@dp.message()
async def handle_message(message: types.Message):
    # === АДМИН ОТВЕЧАЕТ ПОЛЬЗОВАТЕЛЮ ===
    if message.from_user.id == ADMIN_USER_ID:
        text = message.text.strip()
        if ":" in text and text.count(":") == 1:
            try:
                target_id_str, reply_text = text.split(":", 1)
                target_id = int(target_id_str.strip())
                if target_id in active_distress_sessions:
                    await bot.send_message(
                        chat_id=target_id,
                        text=f"👤 *Поддержка:*\n{reply_text.strip()}",
                        parse_mode="Markdown"
                    )
                    await message.answer("✅ Сообщение отправлено пользователю.")
                    return
            except (ValueError, KeyError):
                pass

    # === ОБРАБОТКА ОБЫЧНОГО ПОЛЬЗОВАТЕЛЯ ===
    user = get_user(message.from_user.id)
    if not user:
        user = {
            "user_id": message.from_user.id,
            "name": message.from_user.first_name or "Аноним",
            "current_day": 0,
            "total_gold": 0
        }
        if is_distress_message(message.text):
            await notify_admin_about_distress(user, message.text)
            await message.answer(
                "⚠️ Ты не один.\n"
                "Я уже сообщил человеку, который может помочь.\n"
                "Он увидел твоё сообщение и ответит лично.\n"
                "Держись."
            )
            return
        await start(message)
        return

    if is_distress_message(message.text):
        await notify_admin_about_distress(user, message.text)
        await message.answer(
            "⚠️ Ты не один.\n"
            "Я уже сообщил человеку, который может помочь.\n"
            "Он увидел твоё сообщение и ответит лично.\n"
            "Держись."
        )
        return

    prompt = (
        f"Ты — тренер бота «Крепость». Пользователь на дне {user['current_day']}. "
        f"Всего золота: {user['total_gold']}. "
        f"Используй метафору строительства крепости. Коротко. Сдержанно. Без пафоса. Без 'люблю', 'обнимаю'.\n\n"
        f"Сообщение: {message.text}"
    )
    
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                "https://llm.api.cloud.yandex.net/foundationModels/v1/completion",
                headers={"Authorization": f"Api-Key {YANDEX_API_KEY}"},
                json={
                    "modelUri": MODEL_URI,
                    "completionOptions": {"temperature": 0.7, "maxTokens": 120},
                    "messages": [{"role": "user", "text": prompt}]
                }
            )
            reply = resp.json()["result"]["alternatives"][0]["message"]["text"].strip()
    except Exception as e:
        reply = random.choice([
            "Говорить больно. Но молчать — опасно. Напиши, что происходит.",
            "Ты имеешь право на безопасность. Я сообщил тому, кто может помочь.",
            "Это не твоя вина. Помощь возможна. Жди — за тобой уже идут.",
            "Если тебя бьют — это насилие. Ты не обязан(а) терпеть. Я уже позвал поддержку.",
            "Обида — не наказание. Ты достоин уважения. Я передал сигнал."
        ])
    
    await message.answer(reply)

if __name__ == "__main__":
    init_db()
    print("👑 🏰 Бот «Крепость» запущен — с живой поддержкой")
    asyncio.run(dp.start_polling(bot))