
import asyncio
import logging
import os

from aiogram import Bot, Dispatcher, F
from aiogram.enums import ChatMemberStatus
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import CommandStart
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)
from aiogram.client.default import DefaultBotProperties


# ============================================================
# НАСТРОЙКИ
# Все значения берутся из переменных окружения Railway
# ============================================================

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()

CHANNEL_USERNAME = os.getenv("CHANNEL_USERNAME", "").strip()
CHANNEL_URL = os.getenv("CHANNEL_URL", "").strip()

GIFT_URL = os.getenv("GIFT_URL", "").strip()

# Текст приветствия
WELCOME_TEXT = os.getenv(
    "WELCOME_TEXT",
    "Привет! 👋\n\n"
    "Я подготовила для тебя полезный подарок для путешественников.\n\n"
    "Чтобы получить его, подпишись на мой Telegram-канал "
    "и нажми кнопку проверки подписки."
)

# Описание подарка
GIFT_DESCRIPTION = os.getenv(
    "GIFT_DESCRIPTION",
    "🎁 Твой подарок уже готов!\n\n"
    "Нажми на кнопку ниже, чтобы получить его."
)

# Сообщение, если пользователь ещё не подписан
NOT_SUBSCRIBED_TEXT = (
    "Похоже, ты ещё не подписан(а) на канал.\n\n"
    "Подпишись, а затем нажми «Я подписался». "
    "Я проверю подписку и открою подарок."
)

# Сообщение об успешной подписке
SUCCESS_TEXT = (
    "Подписка подтверждена! 🎁\n\n"
    "Спасибо, что присоединился(лась) к каналу. "
    "Твой подарок готов."
)


# ============================================================
# ПРОВЕРКА НАСТРОЕК
# ============================================================

if not BOT_TOKEN:
    raise RuntimeError("Не задан BOT_TOKEN в переменных окружения.")

if not CHANNEL_USERNAME:
    raise RuntimeError("Не задан CHANNEL_USERNAME в переменных окружения.")

if not CHANNEL_URL:
    raise RuntimeError("Не задан CHANNEL_URL в переменных окружения.")

if not GIFT_URL:
    raise RuntimeError("Не задан GIFT_URL в переменных окружения.")


# ============================================================
# СОЗДАНИЕ БОТА
# ============================================================

bot = Bot(
    token=BOT_TOKEN,
    default=DefaultBotProperties(parse_mode=None)
)

dp = Dispatcher()


# ============================================================
# КЛАВИАТУРЫ
# ============================================================

def get_main_keyboard() -> InlineKeyboardMarkup:
    """
    Клавиатура приветствия:
    кнопка подписки и кнопка проверки.
    """

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📢 Подписаться на канал",
                    url=CHANNEL_URL
                )
            ],
            [
                InlineKeyboardButton(
                    text="✅ Я подписался",
                    callback_data="check_subscription"
                )
            ]
        ]
    )


def get_gift_keyboard() -> InlineKeyboardMarkup:
    """
    Клавиатура с подарком.
    """

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🎁 Получить подарок",
                    url=GIFT_URL
                )
            ],
            [
                InlineKeyboardButton(
                    text="📢 Перейти в канал",
                    url=CHANNEL_URL
                )
            ]
        ]
    )


def get_not_subscribed_keyboard() -> InlineKeyboardMarkup:
    """
    Клавиатура для пользователя,
    который ещё не подписан.
    """

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📢 Подписаться на канал",
                    url=CHANNEL_URL
                )
            ],
            [
                InlineKeyboardButton(
                    text="🔄 Проверить подписку",
                    callback_data="check_subscription"
                )
            ]
        ]
    )


# ============================================================
# ПРОВЕРКА ПОДПИСКИ
# ============================================================

async def check_user_subscription(user_id: int) -> bool:
    """
    Проверяет, подписан ли пользователь на канал.

    Возвращает True, если пользователь:
    - подписан;
    - является администратором;
    - является создателем канала.

    Возвращает False, если пользователь не подписан.

    Если Telegram не позволяет проверить подписку,
    возникает исключение, которое обрабатывается отдельно.
    """

    member = await bot.get_chat_member(
        chat_id=CHANNEL_USERNAME,
        user_id=user_id
    )

    if member.status in (
        ChatMemberStatus.MEMBER,
        ChatMemberStatus.ADMINISTRATOR,
        ChatMemberStatus.CREATOR,
    ):
        return True

    # Telegram может возвращать статус RESTRICTED
    # для пользователей, которые остаются участниками канала.
    if member.status == ChatMemberStatus.RESTRICTED:
        return bool(getattr(member, "is_member", False))

    return False


# ============================================================
# КОМАНДА /START
# ============================================================

@dp.message(CommandStart())
async def start_handler(message: Message):
    """
    Начало сценария.
    Пользователь получает приветствие и кнопки.
    """

    await message.answer(
        text=WELCOME_TEXT,
        reply_markup=get_main_keyboard()
    )


# ============================================================
# ПОВТОРНАЯ ПРОВЕРКА ПОДПИСКИ
# ============================================================

@dp.callback_query(F.data == "check_subscription")
async def check_subscription_handler(callback: CallbackQuery):
    """
    Пользователь нажимает кнопку проверки подписки.

    Если подписан:
        отправляем сообщение с подарком.

    Если не подписан:
        предлагаем подписаться повторно.
    """

    if callback.from_user is None:
        await callback.answer(
            "Не удалось определить пользователя.",
            show_alert=True
        )
        return

    user_id = callback.from_user.id

    # Сначала закрываем уведомление о нажатии кнопки,
    # чтобы Telegram не показывал бесконечное ожидание.
    await callback.answer("Проверяю подписку...")

    try:
        is_subscribed = await check_user_subscription(user_id)

    except TelegramAPIError:
        logging.exception(
            "Ошибка Telegram API при проверке подписки пользователя %s",
            user_id
        )

        await callback.message.answer(
            "Не удалось проверить подписку.\n\n"
            "Попробуй ещё раз чуть позже."
        )
        return

    except Exception:
        logging.exception(
            "Неожиданная ошибка при проверке пользователя %s",
            user_id
        )

        await callback.message.answer(
            "Произошла ошибка при проверке подписки.\n\n"
            "Попробуй ещё раз позже."
        )
        return

    # --------------------------------------------------------
    # ПОЛЬЗОВАТЕЛЬ ПОДПИСАН
    # --------------------------------------------------------

    if is_subscribed:
        await callback.message.answer(
            text=SUCCESS_TEXT + "\n\n" + GIFT_DESCRIPTION,
            reply_markup=get_gift_keyboard()
        )

        logging.info(
            "Пользователь %s подтвердил подписку и получил подарок.",
            user_id
        )

        return

    # --------------------------------------------------------
    # ПОЛЬЗОВАТЕЛЬ НЕ ПОДПИСАН
    # --------------------------------------------------------

    await callback.message.answer(
        text=NOT_SUBSCRIBED_TEXT,
        reply_markup=get_not_subscribed_keyboard()
    )

    logging.info(
        "Пользователь %s не подписан на канал.",
        user_id
    )


# ============================================================
# ОБРАБОТКА ОСТАЛЬНЫХ СООБЩЕНИЙ
# ============================================================

@dp.message()
async def fallback_handler(message: Message):
    """
    Если пользователь пишет что-то кроме /start,
    бот предлагает запустить сценарий заново.
    """

    await message.answer(
        "Чтобы получить подарок, нажми /start "
        "и следуй инструкции."
    )


# ============================================================
# ЗАПУСК БОТА
# ============================================================

async def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s"
    )

    logging.info("Бот запускается...")

    try:
        # Удаляем старые накопившиеся обновления
        # перед запуском polling.
        await bot.delete_webhook(drop_pending_updates=True)

        # Запускаем получение сообщений.
        await dp.start_polling(
            bot,
            allowed_updates=dp.resolve_used_update_types()
        )

    finally:
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())

    except KeyboardInterrupt:
        logging.info("Бот остановлен.")
