import asyncio
import logging
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.utils.media_group import MediaGroupBuilder
from config import BOT_TOKEN
from database import engine, async_session, Base
from models import User, FishingTrip, Achievement, FishingSpot, CommunityPost
from utils import format_large_number
from datetime import datetime

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Инициализация бота
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# Создание таблиц
async def create_tables():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

# Проверка достижений
async def check_achievements(user_id, session):
    achievements = []
    
    # Получаем статистику пользователя
    result = await session.execute(
        "SELECT COUNT(*), SUM(weight) FROM fishing_trips WHERE user_id = :user_id",
        {"user_id": user_id}
    )
    count, total_weight = result.fetchone()
    
    if count is None:
        count = 0
    if total_weight is None:
        total_weight = 0
    
    # Проверяем достижения
    achievement_checks = [
        ("first_catch", count >= 1, "Первый улов", "Вы сделали свою первую рыбалку!"),
        ("ten_trips", count >= 10, "Десять рыбалок", "Вы сделали 10 рыбалок!"),
        ("fifty_kg", total_weight >= 50, "50 кг улова", "Вы поймали 50 кг рыбы!"),
        ("hundred_trips", count >= 100, "Сотня рыбалок", "Вы сделали 100 рыбалок!"),
        ("ton_fish", total_weight >= 1000, "Тонна рыбы", "Вы поймали 1000 кг рыбы!"),
    ]
    
    # Проверяем и добавляем новые достижения
    for name, condition, title, desc in achievement_checks:
        if condition:
            # Проверяем, есть ли уже такое достижение
            existing = await session.execute(
                "SELECT * FROM achievements WHERE user_id = :user_id AND name = :name",
                {"user_id": user_id, "name": name}
            )
            if not existing.fetchone():
                achievements.append((name, title, desc))
                achievement = Achievement(
                    user_id=user_id,
                    name=name,
                    description=desc
                )
                session.add(achievement)
    
    return achievements

# Команда /start
@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    # Сохраняем пользователя
    async with async_session() as session:
        result = await session.execute(
            "SELECT * FROM users WHERE telegram_id = :telegram_id",
            {"telegram_id": message.from_user.id}
        )
        user = result.fetchone()
        
        if not user:
            new_user = User(
                telegram_id=message.from_user.id,
                username=message.from_user.username,
                first_name=message.from_user.first_name
            )
            session.add(new_user)
            await session.commit()
    
    keyboard = [
        [types.KeyboardButton(text="➕ Добавить рыбалку")],
        [types.KeyboardButton(text="📊 Статистика")],
        [types.KeyboardButton(text="🏆 Рейтинги")],
        [types.KeyboardButton(text="🗺️ Места")],
        [types.KeyboardButton(text="👥 Сообщество")],
        [types.KeyboardButton(text="💡 Советы")],
        [types.KeyboardButton(text="💰 Поддержать")],
        [types.KeyboardButton(text="👤 Профиль")]
    ]
    markup = types.ReplyKeyboardMarkup(
        keyboard=keyboard,
        resize_keyboard=True
    )
    
    welcome_text = """
🎣 Добро пожаловать в FishLove!

Я помогу тебе:
• Вести статистику рыбалок
• Участвовать в соревнованиях
• Находить лучшие места
• Делиться опытом с сообществом
• Получать советы от опытных рыбаков

Выбери действие из меню ниже!
    """
    
    await message.answer(welcome_text, reply_markup=markup)

# Статистика
@dp.message(lambda message: message.text == "📊 Статистика")
async def stats_menu(message: types.Message):
    keyboard = [
        [types.KeyboardButton(text="📈 Моя статистика")],
        [types.KeyboardButton(text="🏅 Мои достижения")],
        [types.KeyboardButton(text="🔙 Назад")]
    ]
    markup = types.ReplyKeyboardMarkup(
        keyboard=keyboard,
        resize_keyboard=True
    )
    await message.answer("📊 Статистика:", reply_markup=markup)

@dp.message(lambda message: message.text == "📈 Моя статистика")
async def my_stats(message: types.Message):
    async with async_session() as session:
        # Получаем статистику пользователя
        result = await session.execute(
            "SELECT COUNT(*), SUM(weight) FROM fishing_trips WHERE user_id = :user_id",
            {"user_id": message.from_user.id}
        )
        count, total_weight = result.fetchone()
        
        if count is None:
            count = 0
        if total_weight is None:
            total_weight = 0
            
        # Получаем любимую рыбу
        result = await session.execute(
            """
            SELECT fish_type, SUM(weight) as total_weight 
            FROM fishing_trips 
            WHERE user_id = :user_id 
            GROUP BY fish_type 
            ORDER BY total_weight DESC 
            LIMIT 1
            """,
            {"user_id": message.from_user.id}
        )
        favorite_fish = result.fetchone()
        favorite_fish_text = favorite_fish[0] if favorite_fish else "Пока нет"
        
        # Получаем последнюю рыбалку
        result = await session.execute(
            """
            SELECT date, fish_type, weight 
            FROM fishing_trips 
            WHERE user_id = :user_id 
            ORDER BY date DESC 
            LIMIT 1
            """,
            {"user_id": message.from_user.id}
        )
        last_trip = result.fetchone()
        last_trip_text = ""
        if last_trip:
            last_trip_text = f"\n\nПоследняя рыбалка: {last_trip[0].strftime('%d.%m.%Y')}\n{last_trip[1]} - {last_trip[2]} кг"
        
        stats_text = f"""
📊 Твоя статистика в FishLove:

🎣 Всего рыбалок: {count}
⚖️ Общий улов: {total_weight:.1f} кг
🐟 Любимая рыба: {favorite_fish_text}{last_trip_text}
        """
        await message.answer(stats_text)

@dp.message(lambda message: message.text == "🏅 Мои достижения")
async def my_achievements(message: types.Message):
    async with async_session() as session:
        result = await session.execute(
            "SELECT name, description, earned_at FROM achievements WHERE user_id = :user_id ORDER BY earned_at DESC",
            {"user_id": message.from_user.id}
        )
        user_achievements = result.fetchall()
        
        if not user_achievements:
            await message.answer("У вас пока нет достижений. Продолжайте рыбачить! 🎣")
            return
        
        achievements_text = "🏅 Ваши достижения в FishLove:\n\n"
        for name, desc, date in user_achievements:
            achievements_text += f"⭐ {desc}\n"
            achievements_text += f"   Получено: {date.strftime('%d.%m.%Y')}\n\n"
        
        await message.answer(achievements_text)

# Рейтинги
@dp.message(lambda message: message.text == "🏆 Рейтинги")
async def ratings_menu(message: types.Message):
    keyboard = [
        [types.KeyboardButton(text="🥇 Топ по весу")],
        [types.KeyboardButton(text="🎣 Топ по рыбалкам")],
        [types.KeyboardButton(text="🌍 Региональные")],
        [types.KeyboardButton(text="🔙 Назад")]
    ]
    markup = types.ReplyKeyboardMarkup(
        keyboard=keyboard,
        resize_keyboard=True
    )
    await message.answer("🏆 Рейтинги FishLove:", reply_markup=markup)

@dp.message(lambda message: message.text == "🥇 Топ по весу")
async def top_weight(message: types.Message):
    async with async_session() as session:
        result = await session.execute(
            """
            SELECT u.first_name, u.total_weight 
            FROM users u 
            WHERE u.total_weight > 0 
            ORDER BY u.total_weight DESC 
            LIMIT 10
            """
        )
        users = result.fetchall()
        
        if not users:
            await message.answer("Пока нет данных для рейтинга")
            return
        
        top_text = "🏆 Топ-10 по весу улова в FishLove:\n\n"
        for i, (name, weight) in enumerate(users, 1):
            medal = ["🥇", "🥈", "🥉"][i-1] if i <= 3 else f"{i}."
            top_text += f"{medal} {name or 'Аноним'} - {weight:.1f} кг\n"
        
        await message.answer(top_text)

@dp.message(lambda message: message.text == "🎣 Топ по рыбалкам")
async def top_catches(message: types.Message):
    async with async_session() as session:
        result = await session.execute(
            """
            SELECT u.first_name, u.total_catches 
            FROM users u 
            WHERE u.total_catches > 0 
            ORDER BY u.total_catches DESC 
            LIMIT 10
            """
        )
        users = result.fetchall()
        
        if not users:
            await message.answer("Пока нет данных для рейтинга")
            return
        
        top_text = "🏆 Топ-10 по количеству рыбалок в FishLove:\n\n"
        for i, (name, catches) in enumerate(users, 1):
            medal = ["🥇", "🥈", "🥉"][i-1] if i <= 3 else f"{i}."
            top_text += f"{medal} {name or 'Аноним'} - {catches} рыбалок\n"
        
        await message.answer(top_text)

@dp.message(lambda message: message.text == "🌍 Региональные")
async def regional_ratings(message: types.Message):
    async with async_session() as session:
        result = await session.execute(
            """
            SELECT region, COUNT(*) as user_count, SUM(total_weight) as total_weight
            FROM users 
            WHERE region != 'Не указан' AND total_weight > 0
            GROUP BY region
            ORDER BY total_weight DESC
            LIMIT 10
            """
        )
        regions = result.fetchall()
        
        if not regions:
            await message.answer("Пока нет данных по регионам")
            return
        
        regional_text = "🏆 Рейтинг регионов по улову в FishLove:\n\n"
        for i, (region, count, weight) in enumerate(regions, 1):
            medal = ["🥇", "🥈", "🥉"][i-1] if i <= 3 else f"{i}."
            regional_text += f"{medal} {region} - {weight:.1f} кг ({count} рыбаков)\n"
        
        await message.answer(regional_text)

# Места
@dp.message(lambda message: message.text == "🗺️ Места")
async def spots_menu(message: types.Message):
    keyboard = [
        [types.KeyboardButton(text="📍 Добавить место")],
        [types.KeyboardButton(text="🔍 Найти места")],
        [types.KeyboardButton(text="📊 Топ мест")],
        [types.KeyboardButton(text="🔙 Назад")]
    ]
    markup = types.ReplyKeyboardMarkup(
        keyboard=keyboard,
        resize_keyboard=True
    )
    await message.answer("🗺️ Места для рыбалки в FishLove:", reply_markup=markup)

@dp.message(lambda message: message.text == "📍 Добавить место")
async def add_spot(message: types.Message):
    await message.answer("📍 Отправь мне название места и геолокацию в одном сообщении!")

@dp.message(lambda message: message.location is not None and message.text)
async def handle_location_with_text(message: types.Message):
    spot_name = message.text.strip()
    
    async with async_session() as session:
        spot = FishingSpot(
            name=spot_name,
            latitude=message.location.latitude,
            longitude=message.location.longitude,
            created_by=message.from_user.id,
            region="Определить автоматически"
        )
        session.add(spot)
        await session.commit()
    
    await message.answer(f"✅ Место '{spot_name}' добавлено в базу FishLove!")

@dp.message(lambda message: message.location is not None and not message.text)
async def handle_location_only(message: types.Message):
    spot_name = f"Место {message.from_user.first_name}"
    
    async with async_session() as session:
        spot = FishingSpot(
            name=spot_name,
            latitude=message.location.latitude,
            longitude=message.location.longitude,
            created_by=message.from_user.id,
            region="Определить автоматически"
        )
        session.add(spot)
        await session.commit()
    
    await message.answer(f"✅ Место '{spot_name}' добавлено в базу FishLove!")

@dp.message(lambda message: message.text == "🔍 Найти места")
async def find_spots(message: types.Message):
    await message.answer("📍 Отправь мне свою геолокацию, чтобы найти ближайшие места для рыбалки!")

@dp.message(lambda message: message.text == "📊 Топ мест")
async def top_spots(message: types.Message):
    async with async_session() as session:
        result = await session.execute(
            """
            SELECT name, rating, reviews_count 
            FROM fishing_spots 
            WHERE reviews_count > 0
            ORDER BY rating DESC, reviews_count DESC
            LIMIT 10
            """
        )
        spots = result.fetchall()
        
        if not spots:
            await message.answer("Пока нет оцененных мест")
            return
        
        spots_text = "📊 Топ мест для рыбалки в FishLove:\n\n"
        for i, (name, rating, reviews) in enumerate(spots, 1):
            stars = "⭐" * int(rating) + "☆" * (5 - int(rating))
            spots_text += f"{i}. {name}\n   {stars} ({rating:.1f}/5.0) - {reviews} отзывов\n\n"
        
        await message.answer(spots_text)

# Сообщество
@dp.message(lambda message: message.text == "👥 Сообщество")
async def community_menu(message: types.Message):
    keyboard = [
        [types.KeyboardButton(text="📰 Лента")],
        [types.KeyboardButton(text="📝 Создать пост")],
        [types.KeyboardButton(text="🔙 Назад")]
    ]
    markup = types.ReplyKeyboardMarkup(
        keyboard=keyboard,
        resize_keyboard=True
    )
    await message.answer("👥 Сообщество FishLove:", reply_markup=markup)

@dp.message(lambda message: message.text == "📰 Лента")
async def community_feed(message: types.Message):
    async with async_session() as session:
        result = await session.execute(
            """
            SELECT cp.*, u.first_name 
            FROM community_posts cp
            JOIN users u ON cp.user_id = u.telegram_id
            ORDER BY cp.created_at DESC
            LIMIT 5
            """
        )
        posts = result.fetchall()
        
        if not posts:
            await message.answer("Пока нет постов в сообществе FishLove. Будьте первым!")
            return
        
        for post in posts:
            post_text = f"👤 {post.first_name}\n\n{post.title}\n\n{post.content}"
            if post.photo_id:
                try:
                    await message.answer_photo(photo=post.photo_id, caption=post_text[:1000])
                except:
                    await message.answer(post_text[:4000])
            else:
                await message.answer(post_text[:4000])

@dp.message(lambda message: message.text == "📝 Создать пост")
async def create_post(message: types.Message):
    await message.answer("📝 Напиши заголовок поста:")

# Советы
@dp.message(lambda message: message.text == "💡 Советы")
async def tips_menu(message: types.Message):
    keyboard = [
        [types.KeyboardButton(text="🎣 Снасти")],
        [types.KeyboardButton(text="🪱 Наживки")],
        [types.KeyboardButton(text="🕐 Время")],
        [types.KeyboardButton(text="📍 Места")],
        [types.KeyboardButton(text="⚠️ Правила")],
        [types.KeyboardButton(text="🔙 Назад")]
    ]
    markup = types.ReplyKeyboardMarkup(
        keyboard=keyboard,
        resize_keyboard=True
    )
    await message.answer("💡 Советы для рыбаков в FishLove:", reply_markup=markup)

tips_content = {
    "🎣 Снасти": """
🎣 Выбор снастей в FishLove:

Поплавочная удочка:
• Для карася, плотвы, леща
• Глубина до 3 метров
• Чувствительность на 1-2 г

Спиннинг:
• Для щуки, судака, окуня
• Различные приманки
• Длина 1.8-2.7 м

Донная снасть:
• Для глубоких мест
• Карп, сом, крупный лещ
• Груз до 100 г

Фидер:
• Для стайной рыбы
• На дальние дистанции
• Разные насадки
    """,
    
    "🪱 Наживки": """
🪱 Лучшие наживки в FishLove:

Живые наживки:
• Червь - универсальная
• Опарыш - для плотвы
• Хукорезка - для карася
• Мотыль - для хищников

Растительные:
• Хлеб - для карася
• Крупа - для леща
• Тесто - универсальное

Искусственные:
• Воблеры - для хищников
• Блесны - для активной рыбы
• Силикон - для окуня
    """,
    
    "🕐 Время": """
🕐 Лучшее время для рыбалки в FishLove:

По времени суток:
• Рассвет (за 1 час до и 2 часа после)
• Сумерки (за 1 час до заката)
• Ночь (для некоторых видов)

По фазам луны:
• Первая четверть
• Полнолуние
• Последняя четверть

По погоде:
• Перед дождем
• При перемене давления
• В тихую погоду
    """,
    
    "📍 Места": """
📍 Лучшие места для рыбалки в FishLove:

Природные особенности:
• У прибрежных кустов
• Возле перепадов глубин
• В местах с течением
• У коряг и затопленных деревьев

Техногенные объекты:
• Мосты и плотины
• Водозаборы
• Причалы и пирсы
• Аэраторы и фонтаны

Глубины:
• Мелководье (0.5-2 м) - для плотвы
• Средняя глубина (2-4 м) - универсально
• Глубокие ямы (4+ м) - для крупной рыбы
    """,
    
    "⚠️ Правила": """
⚠️ Рыболовные правила в FishLove:

Общие положения:
• Разрешение на рыбалку
• Сезонные ограничения
• Минимальные размеры рыбы
• Количество удочек (обычно 1-2)

Запрещено:
• Использование запрещенных снастей
• Ловля в заповедных зонах
• Использование запрещенных наживок
• Загрязнение водоемов

Разрешения:
• Получение разрешений в Рыбнадзоре
• Уплата сборов (если требуется)
• Соблюдение лимитов
• Использование только разрешенных методов
    """
}

@dp.message(lambda message: message.text in tips_content.keys())
async def show_tip(message: types.Message):
    await message.answer(tips_content[message.text])

# Поддержать проект
@dp.message(lambda message: message.text == "💰 Поддержать")
async def support_project(message: types.Message):
    support_text = """
💰 Поддержать FishLove

🎣 FishLove - это некоммерческий проект, созданный для сообщества рыбаков. Все функции бесплатны, но проекту нужна ваша поддержка для развития!

💝 Как вы можете помочь:
• Сделать добровольное пожертвование
• Рассказать друзьям о FishLove
• Добавлять новые места и советы
• Участвовать в сообществе

💳 Способы пожертвований:
• СБП: +7XXXXXXXXXX
• Qiwi: qiwi.com/n/XXXXXXXX
• YooMoney: yoomoney.ru/to/XXXXXXXX

🙏 Спасибо за поддержку проекта FishLove!
    """
    await message.answer(support_text)

# Профиль
@dp.message(lambda message: message.text == "👤 Профиль")
async def profile_menu(message: types.Message):
    keyboard = [
        [types.KeyboardButton(text="📋 Мой профиль")],
        [types.KeyboardButton(text="🔙 Назад")]
    ]
    markup = types.ReplyKeyboardMarkup(
        keyboard=keyboard,
        resize_keyboard=True
    )
    await message.answer("👤 Профиль FishLove:", reply_markup=markup)

@dp.message(lambda message: message.text == "📋 Мой профиль")
async def my_profile(message: types.Message):
    async with async_session() as session:
        result = await session.execute(
            "SELECT * FROM users WHERE telegram_id = :telegram_id",
            {"telegram_id": message.from_user.id}
        )
        user = result.fetchone()
        
        if user:
            # Получаем количество достижений
            result = await session.execute(
                "SELECT COUNT(*) FROM achievements WHERE user_id = :user_id",
                {"user_id": message.from_user.id}
            )
            achievements_count = result.fetchone()[0]
            
            # Получаем количество мест
            result = await session.execute(
                "SELECT COUNT(*) FROM fishing_spots WHERE created_by = :user_id",
                {"user_id": message.from_user.id}
            )
            spots_count = result.fetchone()[0]
            
            profile_text = f"""
👤 Ваш профиль в FishLove:

🆔 ID: {user.telegram_id}
👤 Имя: {user.first_name or 'Не указано'}
📍 Регион: {user.region}
🎣 Рыбалок: {user.total_catches}
⚖️ Улов: {user.total_weight:.1f} кг
🏅 Достижений: {achievements_count}
📍 Добавлено мест: {spots_count}
📅 С нами с: {user.created_at.strftime('%d.%m.%Y')}
            """
            await message.answer(profile_text)

# Добавление рыбалки
@dp.message(lambda message: message.text == "➕ Добавить рыбалку")
async def add_fishing(message: types.Message):
    await message.answer("📍 Напиши название места рыбалки или отправь геолокацию:")

# Назад в главное меню
@dp.message(lambda message: message.text == "🔙 Назад")
async def back_to_main(message: types.Message):
    keyboard = [
        [types.KeyboardButton(text="➕ Добавить рыбалку")],
        [types.KeyboardButton(text="📊 Статистика")],
        [types.KeyboardButton(text="🏆 Рейтинги")],
        [types.KeyboardButton(text="🗺️ Места")],
        [types.KeyboardButton(text="👥 Сообщество")],
        [types.KeyboardButton(text="💡 Советы")],
        [types.KeyboardButton(text="💰 Поддержать")],
        [types.KeyboardButton(text="👤 Профиль")]
    ]
    markup = types.ReplyKeyboardMarkup(
        keyboard=keyboard,
        resize_keyboard=True
    )
    await message.answer("🏠 Главное меню FishLove:", reply_markup=markup)

# Обработка названия места
@dp.message(lambda message: message.text and len(message.text) > 2 and len(message.text) < 100 and not message.text.startswith('/'))
async def handle_location_name(message: types.Message):
    # Сохраняем место во временное хранилище
    location_text = f"""
📍 Место: {message.text}

Что поймал?
Напиши: [вид рыбы] [вес в кг] [количество]
Пример: Карась 2.5 3

Или пришли фото улова!
    """
    await message.answer(location_text)

# Обработка улова
@dp.message(lambda message: len(message.text.split()) == 3 and not message.text.startswith('/') and not message.text.startswith('📍'))
async def handle_catch(message: types.Message):
    try:
        fish_type, weight, quantity = message.text.split()
        weight = float(weight)
        quantity = int(quantity)
        
        if weight <= 0 or quantity <= 0:
            await message.answer("❌ Вес и количество должны быть положительными числами")
            return
        
        # Сохраняем рыбалку
        async with async_session() as session:
            trip = FishingTrip(
                user_id=message.from_user.id,
                fish_type=fish_type,
                weight=weight,
                quantity=quantity
            )
            session.add(trip)
            
            # Обновляем статистику пользователя
            await session.execute(
                """
                UPDATE users 
                SET total_weight = total_weight + :weight, 
                    total_catches = total_catches + 1,
                    last_active = :now
                WHERE telegram_id = :user_id
                """,
                {"weight": weight, "user_id": message.from_user.id, "now": datetime.now()}
            )
            
            await session.commit()
            
            # Проверяем достижения
            new_achievements = await check_achievements(message.from_user.id, session)
        
        success_text = f"✅ Улов сохранен в FishLove!\n{fish_type}: {weight} кг, {quantity} шт."
        
        if new_achievements:
            success_text += "\n\n🎉 Новые достижения!"
            for _, title, _ in new_achievements:
                success_text += f"\n⭐ {title}"
        
        await message.answer(success_text)
        
    except ValueError:
        await message.answer("❌ Неверный формат. Напиши: [вид рыбы] [вес в кг] [количество]\nПример: Карась 2.5 3")
    except Exception as e:
        await message.answer("❌ Ошибка при сохранении. Попробуйте еще раз.")

# Команда помощи
@dp.message(Command("help"))
async def help_command(message: types.Message):
    help_text = """
🎣 Помощь по FishLove:

📌 Основные функции:
/start - Начать работу
/help - Помощь
/stats - Быстрая статистика

📊 Статистика:
/top_weight - Топ по весу улова
/top_catches - Топ по количеству рыбалок
/regional - Рейтинги по регионам

🗺️ Места:
/add_spot - Добавить новое место
/find_spots - Найти места рядом

👥 Сообщество:
/feed - Лента сообщества
/post - Создать пост

💡 Советы:
/tips - Полезные советы

Как добавить рыбалку:
1. Нажми "➕ Добавить рыбалку"
2. Введи название места или отправь геолокацию
3. Введи улов в формате: [рыба] [вес кг] [количество]
4. При желании пришли фото улова

Все данные сохраняются бесплатно в FishLove!
    """
    await message.answer(help_text)

# Команда статистики
@dp.message(Command("stats"))
async def quick_stats(message: types.Message):
    async with async_session() as session:
        # Получаем быструю статистику
        result = await session.execute(
            "SELECT COUNT(*), SUM(weight) FROM fishing_trips WHERE user_id = :user_id",
            {"user_id": message.from_user.id}
        )
        count, total_weight = result.fetchone()
        
        if count is None:
            count = 0
        if total_weight is None:
            total_weight = 0
            
        stats_text = f"""
📊 Ваша статистика в FishLove:

🎣 Рыбалок: {count}
⚖️ Улов: {total_weight:.1f} кг
        """
        await message.answer(stats_text)

# Основная функция запуска
async def main():
    await create_tables()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())