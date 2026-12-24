"""Добавление смены: дата -> цех -> позиция -> должность -> вес. На каждом шаге есть "Назад"."""
from datetime import date, timedelta
from typing import Callable

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.callbacks import BACK
from app.bot.keyboards import (
    back_keyboard,
    date_keyboard,
    main_keyboard,
    positions_keyboard,
    roles_keyboard,
    workshops_keyboard,
)
from app.bot.parsing import parse_date, parse_number
from app.bot.states import Shift
from app.bot.texts import shift_saved
from app.constants import POSITION_ROLES, POSITIONS, ROLES, WORKSHOPS
from app.services import salary

router = Router()

DATE_PROMPT = 'Укажите дату смены в формате ДД.ММ.ГГГГ или выберите кнопкой:'


def workshop_prompt(data: dict) -> str:
    return f'Дата: {date.fromisoformat(data["work_date"]):%d.%m.%Y}\n\nВыберите цех, в котором вы работаете:'


def position_prompt(data: dict) -> str:
    return f'Цех: {WORKSHOPS[data["workshop"]]}\n\nВыберите позицию, на которой работали:'


def role_prompt(data: dict) -> str:
    return f'Позиция: {POSITIONS[data["position"]]}\n\nКем вы работали?'


def weight_prompt(data: dict) -> str:
    return (
        f'Дата: {date.fromisoformat(data["work_date"]):%d.%m.%Y}\n'
        f'Цех: {WORKSHOPS[data["workshop"]]}\n'
        f'Позиция: {POSITIONS[data["position"]]}\n'
        f'Должность: {ROLES[data["role"]]}\n\n'
        'Введите количество сделанной продукции в кг:'
    )


def date_from_button(data: str) -> date:
    work_date = date.today()
    if data == 'date:yesterday':
        work_date -= timedelta(days=1)
    return work_date


async def ask_date(message: Message, state: FSMContext):
    await state.clear()
    await state.set_state(Shift.work_date)
    await message.answer(DATE_PROMPT, reply_markup=date_keyboard())


async def ask_workshop(send: Callable, state: FSMContext, work_date: date):
    """send - message.answer (новое сообщение) или message.edit_text (замена текущего)."""
    data = await state.update_data(work_date=work_date.isoformat())
    await state.set_state(Shift.workshop)
    await send(workshop_prompt(data), reply_markup=workshops_keyboard())


# --- шаги вперед ---

@router.callback_query(Shift.work_date, F.data.startswith('date:'))
async def choose_date(callback: CallbackQuery, state: FSMContext):
    await ask_workshop(callback.message.edit_text, state, date_from_button(callback.data))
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
    await ask_workshop(message.answer, state, work_date)


@router.callback_query(Shift.workshop, F.data.startswith('workshop:'))
async def choose_workshop(callback: CallbackQuery, state: FSMContext):
    workshop = callback.data.split(':')[1]
    if workshop in WORKSHOPS:
        data = await state.update_data(workshop=workshop)
        await state.set_state(Shift.position)
        await callback.message.edit_text(position_prompt(data), reply_markup=positions_keyboard())
    await callback.answer()


@router.callback_query(Shift.position, F.data.startswith('position:'))
async def choose_position(callback: CallbackQuery, state: FSMContext):
    position = callback.data.split(':')[1]
    if position not in POSITION_ROLES:
        await callback.answer('Для этой позиции расценки пока не добавлены', show_alert=True)
        return
    data = await state.update_data(position=position)
    await state.set_state(Shift.role)
    await callback.message.edit_text(role_prompt(data), reply_markup=roles_keyboard(position))
    await callback.answer()


@router.callback_query(Shift.role, F.data.startswith('role:'))
async def choose_role(callback: CallbackQuery, state: FSMContext):
    role = callback.data.split(':')[1]
    data = await state.get_data()
    if role in POSITION_ROLES[data['position']]:
        data = await state.update_data(role=role)
        await state.set_state(Shift.weight)
        await callback.message.edit_text(weight_prompt(data), reply_markup=back_keyboard())
    await callback.answer()


@router.message(Shift.weight)
async def enter_weight(message: Message, state: FSMContext, session: AsyncSession):
    weight = parse_number(message.text, places='0.001')
    if weight is None:
        await message.answer('Введите число больше нуля, например 1000')
        return

    data = await state.get_data()
    record = await salary.add_record(
        session,
        message.from_user.id,
        date.fromisoformat(data['work_date']),
        data['workshop'],
        data['position'],
        data['role'],
        weight,
    )
    number = await salary.shift_number(session, record)
    await session.commit()
    await state.clear()
    await message.answer(shift_saved(record, number), reply_markup=main_keyboard())


# --- шаги назад ---

@router.callback_query(Shift.workshop, F.data == BACK)
async def back_to_date(callback: CallbackQuery, state: FSMContext):
    await state.set_state(Shift.work_date)
    await callback.message.edit_text(DATE_PROMPT, reply_markup=date_keyboard())
    await callback.answer()


@router.callback_query(Shift.position, F.data == BACK)
async def back_to_workshop(callback: CallbackQuery, state: FSMContext):
    await state.set_state(Shift.workshop)
    await callback.message.edit_text(workshop_prompt(await state.get_data()), reply_markup=workshops_keyboard())
    await callback.answer()


@router.callback_query(Shift.role, F.data == BACK)
async def back_to_position(callback: CallbackQuery, state: FSMContext):
    await state.set_state(Shift.position)
    await callback.message.edit_text(position_prompt(await state.get_data()), reply_markup=positions_keyboard())
    await callback.answer()


@router.callback_query(Shift.weight, F.data == BACK)
async def back_to_role(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    await state.set_state(Shift.role)
    await callback.message.edit_text(role_prompt(data), reply_markup=roles_keyboard(data['position']))
    await callback.answer()
