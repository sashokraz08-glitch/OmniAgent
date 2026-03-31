import asyncio
import sqlite3
import aiohttp
import json
import uuid
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.client.session.aiohttp import AiohttpSession
import ssl

# ========== ПРОКСИ ==========
PROXY = "socks5://127.0.0.1:10808"
session = AiohttpSession(proxy=PROXY)
BOT_TOKEN = "8748071091:AAEbbq7a47QxKkPN8JxVpcWEUwpsp3nbjy8"
bot = Bot(token=BOT_TOKEN, session=session)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# ========== GIGACHAT НАСТРОЙКИ ==========
AUTH_KEY = "MDE5ZDQzYjEtYjFkOC03YjFlLWI2YWItNmNlNTRlOTZmZGE2OjU1ODU0YjI1LWEyY2YtNDY5Ni1hZmRjLTMxY2NhZWEyNGUxZQ=="
SCOPE = "GIGACHAT_API_PERS"

class GigaChatClient:
    def __init__(self):
        self.access_token = None
        self.token_expires = None
    
    async def get_token(self):
        """Получает новый Access Token"""
        try:
            ssl_context = ssl.create_default_context()
            ssl_context.check_hostname = False
            ssl_context.verify_mode = ssl.CERT_NONE
            
            connector = aiohttp.TCPConnector(ssl=ssl_context)
            
            async with aiohttp.ClientSession(connector=connector) as http_session:
                headers = {
                    'Content-Type': 'application/x-www-form-urlencoded',
                    'Accept': 'application/json',
                    'RqUID': str(uuid.uuid4()),
                    'Authorization': f'Basic {AUTH_KEY}'
                }
                data = {'scope': SCOPE}
                
                async with http_session.post(
                    'https://ngw.devices.sberbank.ru:9443/api/v2/oauth',
                    headers=headers,
                    data=data
                ) as response:
                    if response.status == 200:
                        result = await response.json()
                        self.access_token = result.get('access_token')
                        expires_in = result.get('expires_in', 1800)
                        self.token_expires = datetime.now() + timedelta(seconds=expires_in)
                        print("✅ GigaChat токен получен")
                        return True
                    else:
                        print(f"❌ Ошибка получения токена: {response.status}")
                        return False
        except Exception as e:
            print(f"❌ Ошибка подключения: {e}")
            return False
    
    async def chat(self, messages):
        """Отправляет запрос к GigaChat"""
        if not self.access_token or datetime.now() >= self.token_expires:
            success = await self.get_token()
            if not success:
                return "⚠️ Сервис временно недоступен. Пожалуйста, попробуйте позже."
        
        try:
            ssl_context = ssl.create_default_context()
            ssl_context.check_hostname = False
            ssl_context.verify_mode = ssl.CERT_NONE
            
            connector = aiohttp.TCPConnector(ssl=ssl_context)
            
            async with aiohttp.ClientSession(connector=connector) as http_session:
                headers = {
                    'Content-Type': 'application/json',
                    'Accept': 'application/json',
                    'Authorization': f'Bearer {self.access_token}'
                }
                payload = {
                    'model': 'GigaChat',
                    'messages': messages,
                    'temperature': 0.7,
                    'max_tokens': 2000
                }
                
                async with http_session.post(
                    'https://gigachat.devices.sberbank.ru/api/v1/chat/completions',
                    headers=headers,
                    json=payload
                ) as response:
                    if response.status == 200:
                        result = await response.json()
                        return result['choices'][0]['message']['content']
                    else:
                        error_text = await response.text()
                        print(f"❌ Ошибка GigaChat: {response.status} - {error_text}")
                        return f"⚠️ Ошибка сервиса. Попробуйте позже."
        except Exception as e:
            print(f"❌ Ошибка запроса: {e}")
            return f"⚠️ Ошибка подключения. Проверьте интернет."

giga = GigaChatClient()

# ========== БАЗА ДАННЫХ ==========
DB_NAME = "omniagent.db"

def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            first_name TEXT,
            last_name TEXT,
            username TEXT,
            registered_at TEXT,
            last_active TEXT
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS agents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            description TEXT,
            price INTEGER,
            is_active TEXT DEFAULT 'YES'
        )
    ''')
    cursor.execute('SELECT COUNT(*) FROM agents')
    if cursor.fetchone()[0] == 0:
        agents = [
            ('🧠 OMNI-ИИ Агент', 'Мощный ИИ-агент. Отвечает на вопросы, пишет тексты, помогает в задачах. Доступен бесплатно!', 0, 'active'),
            ('🚫 Midjourney Агент', '❌ Временно недоступен. Генерация изображений скоро появится.', 399, 'inactive'),
            ('🚫 Аналитик', '❌ Временно недоступен. Анализ данных скоро появится.', 199, 'inactive'),
            ('🚫 Копирайтер', '❌ Временно недоступен. Написание текстов скоро появится.', 149, 'inactive'),
            ('🚫 Бизнес-агент', '❌ Временно недоступен. Консультации скоро появятся.', 499, 'inactive')
        ]
        for agent in agents:
            cursor.execute('INSERT INTO agents (name, description, price, is_active) VALUES (?, ?, ?, ?)', agent)
    conn.commit()
    conn.close()
    print("✅ База данных готова")

def get_user(user_id):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM users WHERE user_id = ?', (user_id,))
    user = cursor.fetchone()
    conn.close()
    return user

def user_exists(user_id):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('SELECT user_id FROM users WHERE user_id = ?', (user_id,))
    result = cursor.fetchone()
    conn.close()
    return result is not None

def create_user(user_id, first_name, last_name, username):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    now = datetime.now().isoformat()
    try:
        cursor.execute('''
            INSERT INTO users (user_id, first_name, last_name, username, registered_at, last_active)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (user_id, first_name, last_name, username, now, now))
        conn.commit()
        print(f"✅ Новый пользователь: {first_name} {last_name}")
    except:
        pass
    conn.close()

def get_all_agents():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('SELECT id, name, description, price, is_active FROM agents')
    agents = cursor.fetchall()
    conn.close()
    return agents

def get_agent(agent_id):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM agents WHERE id = ?', (agent_id,))
    agent = cursor.fetchone()
    conn.close()
    return agent

init_db()

class RegState(StatesGroup):
    waiting_first_name = State()
    waiting_last_name = State()

class NavState(StatesGroup):
    current_menu = State()

def get_main_keyboard():
    buttons = [
        [KeyboardButton(text="🤖 Выбрать ИИ Агента")],
        [KeyboardButton(text="📋 Информация о боте")],
        [KeyboardButton(text="👤 Мой профиль")],
        [KeyboardButton(text="🚀 Запустить агента")],
        [KeyboardButton(text="❓ Помощь")],
        [KeyboardButton(text="◀️ Назад"), KeyboardButton(text="Вперед ▶️")]
    ]
    return ReplyKeyboardMarkup(keyboard=buttons, resize_keyboard=True)

def get_agents_keyboard():
    agents = get_all_agents()
    buttons = []
    for agent in agents:
        price_text = f"{agent[3]}₽/мес" if agent[3] > 0 else "Бесплатно"
        if agent[4] == 'active':
            buttons.append([InlineKeyboardButton(text=f"{agent[1]} - {price_text} ✅", callback_data=f"use_{agent[0]}")])
        else:
            buttons.append([InlineKeyboardButton(text=f"❌ {agent[1]} - {price_text} (недоступен)", callback_data=f"blocked")])
    buttons.append([InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_menu")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    if user_exists(user_id):
        user = get_user(user_id)
        await message.answer(
            f"🌟 **С возвращением, {user[1]} {user[2]}!**\n\n"
            f"🧠 **OMNI-ИИ Агент** — ваш мощный ИИ-помощник, доступен бесплатно!\n\n"
            f"Выберите действие:",
            reply_markup=get_main_keyboard(),
            parse_mode="Markdown"
        )
    else:
        await message.answer(
            "🌟 **Добро пожаловать в OmniAgent!**\n\n"
            "🧠 **OMNI-ИИ Агент** — ваш бесплатный ИИ-помощник.\n\n"
            "📝 **Как к вам обращаться?**\n\n"
            "Введите **ИМЯ** и **ФАМИЛИЮ** через пробел:\n"
            "Например: Иван Петров",
            parse_mode="Markdown"
        )
        await state.set_state(RegState.waiting_first_name)
    await state.update_data(current_menu='main')

@dp.message(RegState.waiting_first_name)
async def get_first_name(message: types.Message, state: FSMContext):
    await state.update_data(first_name=message.text)
    await message.answer("✅ Теперь введите **ФАМИЛИЮ**:", parse_mode="Markdown")
    await state.set_state(RegState.waiting_last_name)

@dp.message(RegState.waiting_last_name)
async def get_last_name(message: types.Message, state: FSMContext):
    data = await state.get_data()
    first_name = data.get('first_name')
    last_name = message.text
    create_user(message.from_user.id, first_name, last_name, message.from_user.username)
    await message.answer(
        f"✅ **Регистрация завершена!**\n\n"
        f"Добро пожаловать, {first_name} {last_name}!\n\n"
        f"🧠 **OMNI-ИИ Агент** доступен бесплатно — просто нажмите '🚀 Запустить агента'",
        reply_markup=get_main_keyboard(),
        parse_mode="Markdown"
    )
    await state.update_data(current_menu='main')
    await state.clear()

@dp.message(lambda m: m.text == "◀️ Назад")
async def go_back(message: types.Message, state: FSMContext):
    data = await state.get_data()
    current = data.get('current_menu', 'main')
    if current in ['agents', 'profile', 'info']:
        await message.answer("📋 **Главное меню:**", reply_markup=get_main_keyboard(), parse_mode="Markdown")
        await state.update_data(current_menu='main')
    else:
        await message.answer("📋 **Главное меню:**", reply_markup=get_main_keyboard(), parse_mode="Markdown")

@dp.message(lambda m: m.text == "Вперед ▶️")
async def go_forward(message: types.Message, state: FSMContext):
    data = await state.get_data()
    current = data.get('current_menu', 'main')
    if current == 'main':
        await select_agent(message, state)
    else:
        await message.answer("📋 **Вы уже в каталоге агентов**", reply_markup=get_main_keyboard(), parse_mode="Markdown")

@dp.message(lambda m: m.text == "🤖 Выбрать ИИ Агента")
async def select_agent(message: types.Message, state: FSMContext):
    agents = get_all_agents()
    if not agents:
        await message.answer("📭 Сейчас нет доступных агентов")
        return
    text = "🤖 **Доступные ИИ-агенты:**\n\n"
    for agent in agents:
        price_text = f"{agent[3]}₽/мес" if agent[3] > 0 else "Бесплатно"
        if agent[4] == 'active':
            text += f"✅ **{agent[1]}**\n   {agent[2]}\n   💰 {price_text}\n\n"
        else:
            text += f"❌ ~~{agent[1]}~~\n   {agent[2]}\n   💰 {price_text} (недоступен)\n\n"
    await message.answer(text, parse_mode="Markdown", reply_markup=get_agents_keyboard())
    await state.update_data(current_menu='agents')

@dp.callback_query(lambda c: c.data.startswith('use_'))
async def process_use(callback: types.CallbackQuery):
    agent_id = int(callback.data.split('_')[1])
    agent = get_agent(agent_id)
    if agent and agent[4] == 'active':
        await callback.message.answer(
            f"✅ **{agent[1]} активирован!**\n\n"
            f"🧠 Используйте команду /run или кнопку '🚀 Запустить агента'.\n\n"
            f"**Пример:**\n/run Напиши приветствие для клиента",
            parse_mode="Markdown"
        )
    else:
        await callback.message.answer(
            f"❌ **{agent[1]} временно недоступен**\n\n"
            f"Сейчас доступен только **OMNI-ИИ Агент**.\n"
            f"Остальные агенты появятся в следующих обновлениях!",
            parse_mode="Markdown"
        )
    await callback.answer()

@dp.callback_query(lambda c: c.data == "blocked")
async def blocked_agent(callback: types.CallbackQuery):
    await callback.message.answer(
        "❌ **Этот агент временно недоступен**\n\n"
        "Сейчас доступен только **OMNI-ИИ Агент**.\n"
        "Остальные агенты появятся в следующих обновлениях!",
        parse_mode="Markdown"
    )
    await callback.answer()

@dp.callback_query(lambda c: c.data == "back_to_menu")
async def back_to_menu(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.message.answer("📋 **Главное меню:**", reply_markup=get_main_keyboard(), parse_mode="Markdown")
    await state.update_data(current_menu='main')
    await callback.answer()

@dp.message(lambda m: m.text == "📋 Информация о боте")
async def about_bot(message: types.Message):
    await message.answer(
        "🤖 **OmniAgent** — платформа с ИИ-агентами\n\n"
        "📌 **Текущие возможности:**\n"
        "• **OMNI-ИИ Агент** — мощный ИИ-помощник\n"
        "  * Ответы на вопросы\n"
        "  * Написание текстов\n"
        "  * Помощь в задачах\n"
        "  * Программирование\n\n"
        "🚀 **Скоро появится:**\n"
        "• Midjourney — генерация изображений\n"
        "• Аналитик — анализ данных\n"
        "• Копирайтер — статьи и посты\n"
        "• Бизнес-агент — консультации\n\n"
        "💡 **OMNI-ИИ Агент работает бесплатно!**",
        reply_markup=get_main_keyboard(),
        parse_mode="Markdown"
    )

@dp.message(lambda m: m.text == "👤 Мой профиль")
async def profile(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    if not user_exists(user_id):
        await message.answer("❌ Сначала отправьте /start", parse_mode="Markdown")
        return
    user = get_user(user_id)
    text = f"📊 **Ваш профиль:**\n\n"
    text += f"👤 Имя: {user[1]} {user[2]}\n"
    text += f"📅 Регистрация: {user[4][:10]}\n\n"
    text += f"🧠 **Активный агент:** OMNI-ИИ Агент (бесплатно)\n\n"
    text += f"💡 *Все функции доступны без подписки!*"
    await message.answer(text, parse_mode="Markdown", reply_markup=get_main_keyboard())
    await state.update_data(current_menu='profile')

@dp.message(lambda m: m.text == "🚀 Запустить агента")
@dp.message(Command("run"))
async def run_agent(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    if not user_exists(user_id):
        await message.answer("❌ Сначала отправьте /start", parse_mode="Markdown")
        return
    
    query = message.text.replace("/run", "").strip()
    if not query or message.text == "🚀 Запустить агента":
        await message.answer(
            "🧠 **OMNI-ИИ Агент готов!**\n\n"
            "Напишите ваш запрос после команды:\n"
            "/run Напиши стих про весну\n\n"
            "**Примеры запросов:**\n"
            "• /run Объясни квантовую физику простыми словами\n"
            "• /run Напиши код на Python для калькулятора\n"
            "• /run Составь план тренировок на неделю",
            parse_mode="Markdown"
        )
        return
    
    await bot.send_chat_action(message.chat.id, "typing")
    
    try:
        response = await giga.chat([
            {"role": "system", "content": "Ты — OMNI-ИИ Агент, мощный и дружелюбный ИИ-ассистент. Отвечай полезно, понятно и по делу. Используй смайлики где уместно."},
            {"role": "user", "content": query}
        ])
        await message.answer(f"🧠 **OMNI-ИИ Агент отвечает:**\n\n{response}", parse_mode="Markdown")
    except Exception as e:
        await message.answer(f"❌ **Ошибка:**\n\n{str(e)}\n\nПопробуйте позже.", parse_mode="Markdown")

@dp.message(lambda m: m.text == "❓ Помощь")
@dp.message(Command("help"))
async def help_command(message: types.Message, state: FSMContext):
    await message.answer(
        "📋 **Команды OmniAgent:**\n\n"
        "/start — начать работу\n"
        "🤖 Выбрать ИИ Агента — каталог\n"
        "📋 Информация о боте — описание\n"
        "👤 Мой профиль — ваши данные\n"
        "🚀 Запустить агента — выполнить запрос\n"
        "/run <запрос> — запуск с запросом\n"
        "/help — это меню\n\n"
        "🧠 **OMNI-ИИ Агент доступен бесплатно!**\n\n"
        "**Примеры:**\n"
        "/run Напиши рецепт пиццы\n"
        "/run Расскажи шутку\n"
        "/run Объясни теорию относительности",
        reply_markup=get_main_keyboard(),
        parse_mode="Markdown"
    )
    await state.update_data(current_menu='main')

@dp.message(Command("profile"))
async def profile_cmd(message: types.Message, state: FSMContext):
    await profile(message, state)

async def main():
    print("🚀 OmniAgent запущен с OMNI-ИИ Агентом!")
    print("✅ База данных готова")
    await giga.get_token()
    print("🤖 Бот готов к работе")
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
