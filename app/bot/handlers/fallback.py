from contextlib import suppress

from aiogram import Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, Message

from app.bot.keyboards import main_keyboard

router = Router()


@router.callback_query()
async def stale_button(callback: CallbackQuery):
    """Кнопка из старого сообщения, шаг которого уже пройден или отменен."""
    await callback.answer('Эта кнопка уже не действует')
    with suppress(TelegramBadRequest):
        await callback.message.edit_reply_markup(reply_markup=None)


@router.message()
async def unexpected_message(message: Message):
    """Сообщение, которого бот не ждет: например, вес после перезапуска, когда шаги диалога потеряны."""
    await message.answer('Не понял. Выберите действие в меню.', reply_markup=main_keyboard())
