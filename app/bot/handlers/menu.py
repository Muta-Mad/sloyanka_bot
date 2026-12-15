from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.callbacks import CANCEL
from app.bot.handlers.add_shift import ask_date
from app.bot.handlers.edit_shift import shifts_list
from app.bot.keyboards import cancel_keyboard, confirm_new_month_keyboard, main_keyboard
from app.bot.parsing import parse_number
from app.bot.states import Advance
from app.bot.texts import month_summary
from app.constants import ADD_SHIFT, ADVANCE, MONTH_TOTAL, MY_SHIFTS, NEW_MONTH
from app.services import salary

router = Router()


async def summary_text(session: AsyncSession, user_id: int) -> str:
    return month_summary(await salary.get_month_summary(session, user_id))


@router.message(CommandStart())
async def start(message: Message, state: FSMContext):
    await message.answer('Привет! Я помогу посчитать зарплату.', reply_markup=main_keyboard())
    await ask_date(message, state)


@router.message(F.text == ADD_SHIFT)
async def add_shift(message: Message, state: FSMContext):
    await ask_date(message, state)


@router.message(F.text == MY_SHIFTS)
async def my_shifts(message: Message, state: FSMContext, session: AsyncSession):
    await state.clear()
    text, keyboard = await shifts_list(session, message.from_user.id)
    await message.answer(text, reply_markup=keyboard)


@router.message(F.text == MONTH_TOTAL)
async def month_total(message: Message, state: FSMContext, session: AsyncSession):
    await state.clear()
    await message.answer(await summary_text(session, message.from_user.id))


@router.message(F.text == ADVANCE)
async def advance(message: Message, state: FSMContext):
    await state.clear()
    await state.set_state(Advance.amount)
    await message.answer('Введите сумму аванса в рублях:', reply_markup=cancel_keyboard())


@router.message(F.text == NEW_MONTH)
async def new_month(message: Message, state: FSMContext, session: AsyncSession):
    await state.clear()
    await message.answer(
        f'{await summary_text(session, message.from_user.id)}\n\n'
        'Начать новый месяц? Подсчет и авансы начнутся с нуля.',
        reply_markup=confirm_new_month_keyboard(),
    )


# после всех кнопок меню, иначе их текст будет принят за сумму
@router.message(Advance.amount)
async def enter_advance(message: Message, state: FSMContext, session: AsyncSession):
    amount = parse_number(message.text)
    if amount is None:
        await message.answer('Введите сумму больше нуля, например 15000', reply_markup=cancel_keyboard())
        return

    await salary.add_advance(session, message.from_user.id, amount)
    await session.commit()
    await state.clear()
    await message.answer(
        f'Аванс {amount:.2f} руб. вычтен.\n\n{await summary_text(session, message.from_user.id)}',
        reply_markup=main_keyboard(),
    )


@router.callback_query(F.data.startswith('new_month:'))
async def confirm_new_month(callback: CallbackQuery, session: AsyncSession):
    if callback.data == 'new_month:yes':
        await salary.close_month(session, callback.from_user.id)
        await session.commit()
        await callback.message.edit_text('Новый месяц начат, заработок обнулен.')
    else:
        await callback.message.edit_text('Отменено.')
    await callback.answer()


@router.callback_query(F.data == CANCEL)
async def cancel(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text('Отменено.')
    await callback.answer()
