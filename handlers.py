from datetime import date, datetime, timedelta

from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

import db
from constants import ADD_SHIFT, ADVANCE, MONTH_TOTAL, NEW_MONTH, POSITIONS, RATES, ROLES, WORKSHOPS
from keyboards import (
    confirm_new_month_keyboard,
    date_keyboard,
    main_keyboard,
    positions_keyboard,
    roles_keyboard,
    workshops_keyboard,
)

router = Router()


class Shift(StatesGroup):
    """Шаги добавления смены."""

    work_date = State()
    workshop = State()
    position = State()
    role = State()
    weight = State()


class Advance(StatesGroup):
    amount = State()


def parse_amount(text):
    """Положительное число из текста пользователя или None."""
    try:
        value = float((text or '').replace(',', '.').replace(' ', ''))
    except ValueError:
        return None
    return value if value > 0 else None


def parse_date(text):
    """Дата в формате ДД.ММ.ГГГГ или ДД.ММ (текущий год)."""
    text = (text or '').strip()
    for fmt in ('%d.%m.%Y', '%d.%m.%y'):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            pass
    try:
        return datetime.strptime(f'{text}.{date.today().year}', '%d.%m.%Y').date()
    except ValueError:
        return None


def month_summary(user_id):
    earned = db.get_month_total(user_id)
    advance = db.get_advance_total(user_id)
    text = f'Всего заработано за месяц: {earned:.2f} руб.'
    if advance:
        text += f'\nАванс: {advance:.2f} руб.\nОсталось получить: {earned - advance:.2f} руб.'
    return text


async def ask_date(message, state):
    await state.clear()
    await state.set_state(Shift.work_date)
    await message.answer(
        'Укажите дату смены в формате ДД.ММ.ГГГГ или выберите кнопкой:',
        reply_markup=date_keyboard(),
    )


async def ask_workshop(message, state, work_date):
    await state.update_data(work_date=work_date.isoformat())
    await state.set_state(Shift.workshop)
    await message.answer(
        f'Дата: {work_date:%d.%m.%Y}\n\nВыберите цех, в котором вы работаете:',
        reply_markup=workshops_keyboard(),
    )


@router.message(CommandStart())
async def start(message: Message, state: FSMContext):
    await message.answer('Привет! Я помогу посчитать зарплату.', reply_markup=main_keyboard())
    await ask_date(message, state)


@router.message(F.text == ADD_SHIFT)
async def add_shift(message: Message, state: FSMContext):
    await ask_date(message, state)


@router.message(F.text == MONTH_TOTAL)
async def month_total(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(month_summary(message.from_user.id))


@router.message(F.text == ADVANCE)
async def advance(message: Message, state: FSMContext):
    await state.clear()
    await state.set_state(Advance.amount)
    await message.answer('Введите сумму аванса в рублях:')


@router.message(Advance.amount)
async def enter_advance(message: Message, state: FSMContext):
    amount = parse_amount(message.text)
    if amount is None:
        await message.answer('Введите сумму больше нуля, например 15000')
        return

    db.add_advance(message.from_user.id, amount)
    await state.clear()
    await message.answer(
        f'Аванс {amount:.2f} руб. вычтен.\n\n{month_summary(message.from_user.id)}',
        reply_markup=main_keyboard(),
    )


@router.message(F.text == NEW_MONTH)
async def new_month(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        f'{month_summary(message.from_user.id)}\n\n'
        'Начать новый месяц? Подсчет и авансы начнутся с нуля.',
        reply_markup=confirm_new_month_keyboard(),
    )


@router.callback_query(F.data.startswith('new_month:'))
async def confirm_new_month(callback: CallbackQuery):
    if callback.data == 'new_month:yes':
        db.close_month(callback.from_user.id)
        await callback.message.edit_text('Новый месяц начат, заработок обнулен.')
    else:
        await callback.message.edit_text('Отменено.')
    await callback.answer()


@router.callback_query(Shift.work_date, F.data.startswith('date:'))
async def choose_date(callback: CallbackQuery, state: FSMContext):
    work_date = date.today()
    if callback.data == 'date:yesterday':
        work_date -= timedelta(days=1)
    await callback.message.delete()
    await ask_workshop(callback.message, state, work_date)
    await callback.answer()


@router.message(Shift.work_date)
async def enter_date(message: Message, state: FSMContext):
    work_date = parse_date(message.text)
    if work_date is None:
        await message.answer('Не понял дату. Введите в формате ДД.ММ.ГГГГ, например 01.10.2026')
        return
    if work_date > date.today():
        await message.answer('Дата смены не может быть в будущем')
        return
    await ask_workshop(message, state, work_date)


@router.callback_query(Shift.workshop, F.data.startswith('workshop:'))
async def choose_workshop(callback: CallbackQuery, state: FSMContext):
    workshop = callback.data.split(':')[1]
    await state.update_data(workshop=workshop)
    await state.set_state(Shift.position)
    await callback.message.edit_text(
        f'Цех: {WORKSHOPS[workshop]}\n\nВыберите позицию, на которой работали:',
        reply_markup=positions_keyboard(),
    )
    await callback.answer()


@router.callback_query(Shift.position, F.data.startswith('position:'))
async def choose_position(callback: CallbackQuery, state: FSMContext):
    position = callback.data.split(':')[1]
    if position not in RATES:
        await callback.answer('Для этой позиции расценки пока не добавлены', show_alert=True)
        return

    await state.update_data(position=position)
    await state.set_state(Shift.role)
    await callback.message.edit_text(
        f'Позиция: {POSITIONS[position]}\n\nКем вы работали?',
        reply_markup=roles_keyboard(position),
    )
    await callback.answer()


@router.callback_query(Shift.role, F.data.startswith('role:'))
async def choose_role(callback: CallbackQuery, state: FSMContext):
    role = callback.data.split(':')[1]
    data = await state.update_data(role=role)
    await state.set_state(Shift.weight)
    await callback.message.edit_text(
        f'Дата: {date.fromisoformat(data["work_date"]):%d.%m.%Y}\n'
        f'Цех: {WORKSHOPS[data["workshop"]]}\n'
        f'Позиция: {POSITIONS[data["position"]]}\n'
        f'Должность: {ROLES[role]}\n\n'
        'Введите количество сделанной продукции в кг:'
    )
    await callback.answer()


@router.message(Shift.weight)
async def enter_weight(message: Message, state: FSMContext):
    weight = parse_amount(message.text)
    if weight is None:
        await message.answer('Введите число больше нуля, например 1000')
        return

    data = await state.get_data()
    people, rate = RATES[data['position']][data['role']]
    amount = round(weight * rate / people, 2)

    user_id = message.from_user.id
    work_date = date.fromisoformat(data['work_date'])
    db.add_record(
        user_id, data['work_date'], data['workshop'], data['position'], data['role'], weight, amount
    )
    await state.clear()

    day_total = db.get_day_total(user_id, data['work_date'])
    await message.answer(
        f'За эту смену ({work_date:%d.%m.%Y}) заработано {amount:.2f} руб.\n\n'
        f'Всего за {work_date:%d.%m.%Y}: {day_total:.2f} руб.\n'
        f'{month_summary(user_id)}',
        reply_markup=main_keyboard(),
    )
