from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

from app.bot.callbacks import BACK, CANCEL, ShiftAction
from app.bot.texts import fmt_kg
from app.constants import (
    ADD_SHIFT,
    ADVANCE,
    MONTH_TOTAL,
    MY_SHIFTS,
    NEW_MONTH,
    POSITION_ROLES,
    POSITIONS,
    ROLES,
    WORKSHOPS,
)
from app.db.models import Record


def button(text: str, data: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, callback_data=data)


def back_button(data: str = BACK) -> InlineKeyboardButton:
    return button('◀ Назад', data)


def inline(rows: list[list[InlineKeyboardButton]]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=rows)


def main_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=ADD_SHIFT), KeyboardButton(text=MY_SHIFTS)],
            [KeyboardButton(text=MONTH_TOTAL), KeyboardButton(text=ADVANCE)],
            [KeyboardButton(text=NEW_MONTH)],
        ],
        resize_keyboard=True,
    )


def date_keyboard(last: InlineKeyboardButton | None = None):
    """Сегодня/Вчера и кнопка последней строкой: отмена (новая смена) или назад (редактирование)."""
    return inline([
        [button('Сегодня', 'date:today'), button('Вчера', 'date:yesterday')],
        [last or button('Отмена', CANCEL)],
    ])


def workshops_keyboard():
    rows = [[button(name, f'workshop:{key}')] for key, name in WORKSHOPS.items()]
    return inline(rows + [[back_button()]])


def positions_keyboard(back: str = BACK):
    rows = [[button(name, f'position:{key}')] for key, name in POSITIONS.items()]
    return inline(rows + [[back_button(back)]])


def roles_keyboard(position: str, back: str = BACK):
    """Только те должности, для которых есть расценка или оклад на позиции."""
    rows = [[button(ROLES[key], f'role:{key}')] for key in POSITION_ROLES[position]]
    return inline(rows + [[back_button(back)]])


def back_keyboard(data: str = BACK):
    return inline([[back_button(data)]])


def cancel_keyboard():
    return inline([[button('Отмена', CANCEL)]])


def confirm_new_month_keyboard():
    return inline([[button('Да', 'new_month:yes'), button('Отмена', 'new_month:no')]])


def shifts_keyboard(records: list[Record]):
    return inline([
        [button(
            f'{r.work_date:%d.%m} · {POSITIONS[r.position]} · {fmt_kg(r.weight)} кг · {r.amount:.2f} ₽',
            ShiftAction(action='open', id=r.id).pack(),
        )]
        for r in records
    ])


def shift_actions_keyboard(record_id: int):
    def act(text, action):
        return button(text, ShiftAction(action=action, id=record_id).pack())

    return inline([
        [act('Изменить кг', 'weight'), act('Изменить дату', 'date')],
        [act('Изменить позицию и должность', 'position')],
        [act('Удалить', 'delete')],
        [act('◀ К списку смен', 'list')],
    ])


def confirm_delete_keyboard(record_id: int):
    return inline([[
        button('Да, удалить', ShiftAction(action='delete_yes', id=record_id).pack()),
        button('Отмена', ShiftAction(action='open', id=record_id).pack()),
    ]])
