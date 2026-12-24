"""Мои смены: список смен текущего месяца, исправление и удаление."""
from datetime import date

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.callbacks import BACK, ShiftAction
from app.bot.handlers.add_shift import date_from_button
from app.bot.keyboards import (
    back_button,
    back_keyboard,
    confirm_delete_keyboard,
    date_keyboard,
    positions_keyboard,
    roles_keyboard,
    shift_actions_keyboard,
    shifts_keyboard,
)
from app.bot.parsing import parse_date, parse_number
from app.bot.states import EditShift
from app.bot.texts import shift_card
from app.constants import POSITION_ROLES
from app.db.models import Record
from app.services import salary

router = Router()

NOT_FOUND = 'Смена не найдена: возможно, она удалена или месяц уже закрыт'


def open_data(record_id: int) -> str:
    return ShiftAction(action='open', id=record_id).pack()


async def shifts_list(session: AsyncSession, user_id: int) -> tuple[str, InlineKeyboardMarkup | None]:
    records = await salary.list_records(session, user_id, closed=False)
    if not records:
        return 'В этом месяце смен пока нет.', None
    return 'Смены за текущий месяц. Выберите смену, чтобы исправить или удалить ее:', shifts_keyboard(records)


async def load(callback: CallbackQuery, session: AsyncSession, record_id: int) -> Record | None:
    record = await salary.get_record(session, callback.from_user.id, record_id)
    if record is None:
        await callback.answer(NOT_FOUND, show_alert=True)
    return record


async def show_card(message: Message, record: Record, note: str = '', edit: bool = True):
    text = f'{note}\n\n{shift_card(record)}' if note else shift_card(record)
    send = message.edit_text if edit else message.answer
    await send(text, reply_markup=shift_actions_keyboard(record.id))


# --- список и карточка (кнопки работают из любого состояния) ---

@router.callback_query(ShiftAction.filter(F.action == 'list'))
async def show_list(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    await state.clear()
    text, keyboard = await shifts_list(session, callback.from_user.id)
    await callback.message.edit_text(text, reply_markup=keyboard)
    await callback.answer()


@router.callback_query(ShiftAction.filter(F.action == 'open'))
async def open_shift(callback: CallbackQuery, callback_data: ShiftAction, state: FSMContext, session: AsyncSession):
    await state.clear()
    if record := await load(callback, session, callback_data.id):
        await show_card(callback.message, record)
        await callback.answer()


@router.callback_query(ShiftAction.filter(F.action == 'delete'))
async def ask_delete(callback: CallbackQuery, callback_data: ShiftAction, session: AsyncSession):
    if record := await load(callback, session, callback_data.id):
        await callback.message.edit_text(
            f'{shift_card(record)}\n\nУдалить эту смену?', reply_markup=confirm_delete_keyboard(record.id)
        )
        await callback.answer()


@router.callback_query(ShiftAction.filter(F.action == 'delete_yes'))
async def delete_shift(callback: CallbackQuery, callback_data: ShiftAction, session: AsyncSession):
    if record := await load(callback, session, callback_data.id):
        await salary.delete_record(session, record)
        await session.commit()
        text, keyboard = await shifts_list(session, callback.from_user.id)
        await callback.message.edit_text(f'Смена удалена.\n\n{text}', reply_markup=keyboard)
        await callback.answer()


# --- исправление веса ---

@router.callback_query(ShiftAction.filter(F.action == 'weight'))
async def ask_weight(callback: CallbackQuery, callback_data: ShiftAction, state: FSMContext, session: AsyncSession):
    if record := await load(callback, session, callback_data.id):
        await state.set_state(EditShift.weight)
        await state.set_data({'record_id': record.id})
        await callback.message.edit_text(
            f'{shift_card(record)}\n\nВведите правильное количество в кг:',
            reply_markup=back_keyboard(open_data(record.id)),
        )
        await callback.answer()


@router.message(EditShift.weight)
async def enter_weight(message: Message, state: FSMContext, session: AsyncSession):
    weight = parse_number(message.text, places='0.001')
    if weight is None:
        await message.answer('Введите число больше нуля, например 1000')
        return
    await save(message, state, session, weight=weight)


# --- исправление даты ---

@router.callback_query(ShiftAction.filter(F.action == 'date'))
async def ask_date(callback: CallbackQuery, callback_data: ShiftAction, state: FSMContext, session: AsyncSession):
    if record := await load(callback, session, callback_data.id):
        await state.set_state(EditShift.work_date)
        await state.set_data({'record_id': record.id})
        await callback.message.edit_text(
            f'{shift_card(record)}\n\nВведите правильную дату в формате ДД.ММ.ГГГГ или выберите кнопкой:',
            reply_markup=date_keyboard(back_button(open_data(record.id))),
        )
        await callback.answer()


@router.callback_query(EditShift.work_date, F.data.startswith('date:'))
async def choose_date(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    await save_from_button(callback, state, session, work_date=date_from_button(callback.data))


@router.message(EditShift.work_date)
async def enter_date(message: Message, state: FSMContext, session: AsyncSession):
    work_date = parse_date(message.text)
    if work_date is None:
        await message.answer('Не понял дату. Введите в формате ДД.ММ.ГГГГ, например 01.10.2026')
        return
    if work_date > date.today():
        await message.answer('Дата смены не может быть в будущем')
        return
    await save(message, state, session, work_date=work_date)


# --- исправление позиции и должности ---

@router.callback_query(ShiftAction.filter(F.action == 'position'))
async def ask_position(callback: CallbackQuery, callback_data: ShiftAction, state: FSMContext, session: AsyncSession):
    if record := await load(callback, session, callback_data.id):
        await state.set_state(EditShift.position)
        await state.set_data({'record_id': record.id})
        await callback.message.edit_text(
            f'{shift_card(record)}\n\nВыберите правильную позицию:',
            reply_markup=positions_keyboard(back=open_data(record.id)),
        )
        await callback.answer()


@router.callback_query(EditShift.position, F.data.startswith('position:'))
async def choose_position(callback: CallbackQuery, state: FSMContext):
    position = callback.data.split(':')[1]
    if position not in POSITION_ROLES:
        await callback.answer('Для этой позиции расценки пока не добавлены', show_alert=True)
        return
    await state.update_data(position=position)
    await state.set_state(EditShift.role)
    await callback.message.edit_text('Кем вы работали?', reply_markup=roles_keyboard(position))
    await callback.answer()


@router.callback_query(EditShift.role, F.data == BACK)
async def back_to_position(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    await state.set_state(EditShift.position)
    await callback.message.edit_text(
        'Выберите правильную позицию:', reply_markup=positions_keyboard(back=open_data(data['record_id']))
    )
    await callback.answer()


@router.callback_query(EditShift.role, F.data.startswith('role:'))
async def choose_role(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    role = callback.data.split(':')[1]
    data = await state.get_data()
    if role not in POSITION_ROLES[data['position']]:
        await callback.answer()
        return
    await save_from_button(callback, state, session, position=data['position'], role=role)


async def apply(state: FSMContext, session: AsyncSession, user_id: int, **changes) -> Record | None:
    """Сохранить исправление смены, id которой лежит в состоянии."""
    record_id = (await state.get_data())['record_id']
    record = await salary.get_record(session, user_id, record_id)
    if record is not None:
        await salary.update_record(session, record, **changes)
        await session.commit()
    await state.clear()
    return record


async def save(message: Message, state: FSMContext, session: AsyncSession, **changes):
    """Исправление из текста пользователя: ответ новым сообщением."""
    record = await apply(state, session, message.from_user.id, **changes)
    if record is None:
        await message.answer(NOT_FOUND)
    else:
        await show_card(message, record, note='Смена исправлена.', edit=False)


async def save_from_button(callback: CallbackQuery, state: FSMContext, session: AsyncSession, **changes):
    """Исправление по кнопке: сообщение с кнопками заменяется карточкой."""
    record = await apply(state, session, callback.from_user.id, **changes)
    if record is None:
        await callback.message.edit_text(NOT_FOUND)
    else:
        await show_card(callback.message, record, note='Смена исправлена.')
    await callback.answer()
