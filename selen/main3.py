import asyncio
import logging
import sys
import requests
from aiogram import Bot, Dispatcher, html, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart
from aiogram.types import Message, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy import create_engine
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
import time
from selenium.webdriver.common.by import By
from sqlmodel import Field, SQLModel, Session, select

class Users(SQLModel, table=True):
    id: int = Field(default=None, primary_key=True)
    username: str
    referrer_id: int = Field(default=None, foreign_key="users.id")  # ID реферера
    stars_earned: int = Field(default=0)  # Количество звёзд, заработанных через реферальную систему

class Purchases(SQLModel, table=True):
    id: int = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id")
    star_count: int

# Настройка базы данных
sqlite_file_name = "database.db"
sqlite_url = f"sqlite:///{sqlite_file_name}"

engine = create_engine(sqlite_url, echo=True)

SQLModel.metadata.create_all(engine)

def create_ses():
    return Session(engine)

TOKEN = ""  # Замените на токен вашего бота
TON_WALLET_ADDRESS = ""  # Адрес TON-кошелька
TON_API_URL = f""

dp = Dispatcher()
user_data = {}
pending_payments = {}

async def selenchik(asern, zvezda):
    try:
        debugger_address = 'localhost:2618' 
        c_options = Options() 
        c_options.add_experimental_option("debuggerAddress", debugger_address) 
        service = Service(executable_path='chromedriver.exe')
        driver = webdriver.Chrome(options=c_options)

        driver.get('https://fragment.com/stars')

        time.sleep(3)

        elem = driver.find_element(By.LINK_TEXT, "Buy Stars Package")
        elem.click()
        time.sleep(2)
        zv = driver.find_element(By.NAME, "query")
        zv.click()
        zv.send_keys(asern)
        er = driver.find_element(By.NAME, "quantity")
        er.click()
        er.send_keys(zvezda)
        time.sleep(2)
        return True
    except Exception as e:
        return False

# Очередь задач
task_queue = asyncio.Queue()

async def process_tasks():
    while True:
        user_name, star_count, callback_query = await task_queue.get()
        try:
            success = await selenchik(user_name, star_count)
            if success:
                await callback_query.message.answer(f"Покупка {star_count} звёзд завершена успешно.")
            else:
                await callback_query.message.answer("Произошла ошибка при выполнении задачи.")
        except Exception as e:
            await callback_query.message.answer("Произошла ошибка при выполнении задачи.")
        finally:
            task_queue.task_done()

@dp.message(CommandStart())
async def command_start_handler(message: Message) -> None:
    """
    Обработчик команды /start с реферальной системой.
    """
    referrer_id = None
    if message.text and len(message.text.split()) > 1:
        try:
            referrer_id = int(message.text.split()[1])
        except ValueError:
            pass

    with create_ses() as session:
        user = session.get(Users, message.from_user.id)
        if not user:
            user = Users(
                id=message.from_user.id,
                username=message.from_user.username or "unknown_username",
                referrer_id=referrer_id
            )
            session.add(user)
            session.commit()

    builder = InlineKeyboardBuilder()
    builder.button(text="Купить звезды ⭐️", callback_data="buy_stars")
    builder.button(text="Проверить оплату", callback_data="check_payment")
    builder.adjust(1)

    ref_link = f"https://t.me/durov_stars_buy_bot?start={message.from_user.id}"

    await message.answer(
        f"Привет, {html.bold(message.from_user.full_name)}!\n"
        f"Вот ваша реферальная ссылка: {html.quote(ref_link)}\n"
        f"Приглашайте друзей и зарабатывайте звёзды!",
        reply_markup=builder.as_markup()
    )

@dp.callback_query(F.data == "buy_stars")
async def ask_stars(callback_query: CallbackQuery):
    """
    Запрос количества звёзд у пользователя.
    """
    user_id = callback_query.from_user.id
    user_data[user_id] = {'user_name': callback_query.from_user.username or "unknown_username"}

    await callback_query.message.answer("Сколько звёзд вы хотите купить? (Введите количество)")
    await callback_query.answer()

@dp.message(F.text.regexp(r"^\d+$"))
async def receive_star_count(message: Message):
    """
    Обработка ответа пользователя с количеством звёзд и расчёт стоимости.
    """
    user_id = message.from_user.id
    star_count = int(message.text)
    user_data[user_id]['stars'] = star_count

    price_per_star = 0.005  # Цена за одну звезду в TON
    total_price = star_count * price_per_star
    user_data[user_id]['total_price'] = total_price

    await message.answer(
        f"Вы хотите купить {star_count} звёзд. Цена: {total_price} TON.\n"
        f"Отправьте {total_price} TON на адрес {TON_WALLET_ADDRESS}, а затем нажмите 'Проверить оплату'."
    )

@dp.callback_query(F.data == "check_payment")
async def check_payment(callback_query: CallbackQuery):
    """
    Проверка оплаты через TON API.
    """
    user_id = callback_query.from_user.id

    response = requests.get(TON_API_URL)
    if response.status_code == 200:
        data = response.json()
        balance = int(data.get("balance", 0)) / 1e9  # Баланс в TON
        last_checked = pending_payments.get(user_id, 0)
        total_price = user_data.get(user_id, {}).get('total_price', 0)
        user_name = user_data.get(user_id, {}).get('user_name', 'Unknown User')
        star_count = user_data.get(user_id, {}).get('stars', 0)

        if balance >= total_price > last_checked:
            pending_payments[user_id] = balance
            with create_ses() as session:
                user = session.get(Users, user_id)
                if user and user.referrer_id:
                    referrer = session.get(Users, user.referrer_id)
                    if referrer:
                        referrer.stars_earned += star_count // 10  # 10% бонус рефереру
                        session.add(referrer)
                        session.commit()

            await callback_query.message.answer(f"Оплата получена! Покупка {star_count} звёзд начата.")

            await task_queue.put((user_name, star_count, callback_query))
        else:
            await callback_query.message.answer("Оплата не найдена или недостаточно средств. Проверьте, правильно ли вы отправили перевод.")
    else:
        await callback_query.message.answer("Не удалось проверить баланс. Попробуйте позже.")

async def main() -> None:
    """
    Главная функция, запускающая бота.
    """
    bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))

    # Запуск обработки задач
    asyncio.create_task(process_tasks())

    # Запуск обработки событий
    await dp.start_polling(bot)

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, stream=sys.stdout)
    asyncio.run(main())
