import asyncio
from aiogram import Bot, Dispatcher, types
from aiogram.types import Message
from aiogram.filters import Command

from models import Knowledge, User, Company, SessionLocal, init_db
from config import BOT_TOKEN

# --- Инициализация ---
init_db()
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# --- Команды ---
@dp.message(Command("start"))
async def cmd_start(message: Message):
    await message.answer(
        "Привет, я Kiri 👋\n"
        "Я сохраняю сообщения в базу знаний и могу по ним искать.\n\n"
        "📌 Просто напиши мне текст — я сохраню его.\n"
        "🔎 Для поиска используй команду:\n"
        "`/search <запрос>`\n"
        "🏢 Чтобы привязать себя к компании:\n"
        "`/setcompany <название>`",
        parse_mode="Markdown"
    )

# --- Регистрация компании ---
@dp.message(Command("setcompany"))
async def cmd_setcompany(message: Message):
    session = SessionLocal()
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Использование: /setcompany <название>")
        return
    name = parts[1].strip()

    company = session.query(Company).filter_by(name=name).first()
    if not company:
        company = Company(name=name)
        session.add(company)
        session.commit()

    user = session.query(User).filter(User.tg_id == message.from_user.id).first()
    if not user:
        user = User(tg_id=message.from_user.id, username=message.from_user.username, company_id=company.id)
        session.add(user)
    else:
        user.company_id = company.id
    session.commit()
    session.close()

    await message.answer(f"✅ Ты привязан к компании: {name}")

# --- Поиск по базе ---
@dp.message(Command("search"))
async def cmd_search(message: Message):
    query = message.text.replace("/search", "").strip()
    session = SessionLocal()

    user = session.query(User).filter(User.tg_id == message.from_user.id).first()
    if not user or not user.company_id:
        await message.answer("⚠️ Сначала зарегистрируй компанию: /setcompany <название>")
        session.close()
        return

    results = session.query(Knowledge).filter(
        Knowledge.company_id == user.company_id,
        Knowledge.text.ilike(f"%{query}%")
    ).limit(3).all()
    session.close()

    if results:
        reply = "\n\n".join([f"💡 {r.text}\n(от @{r.username or r.user_id})" for r in results])
        await message.answer(reply)
    else:
        await message.answer("😔 Ничего не нашёл...")

# --- Сохранение сообщений ---
@dp.message()
async def save_message(message: Message):
    if not message.text:
        return

    session = SessionLocal()
    user = session.query(User).filter(User.tg_id == message.from_user.id).first()
    if not user or not user.company_id:
        await message.answer("⚠️ Сначала зарегистрируй компанию: /setcompany <название>")
        session.close()
        return

    record = Knowledge(
        company_id=user.company_id,
        user_id=message.from_user.id,
        username=message.from_user.username,
        text=message.text
    )
    session.add(record)
    session.commit()
    session.close()
    await message.answer("✅ Сохранил в базе знаний!")

# --- Запуск ---
async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
