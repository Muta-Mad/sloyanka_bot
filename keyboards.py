from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

from constants import ADD_SHIFT, ADVANCE, MONTH_TOTAL, NEW_MONTH, POSITIONS, RATES, ROLES, WORKSHOPS


def main_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=ADD_SHIFT)],
            [KeyboardButton(text=MONTH_TOTAL), KeyboardButton(text=ADVANCE)],
            [KeyboardButton(text=NEW_MONTH)],
        ],
        resize_keyboard=True,
    )


def date_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text='Сегодня', callback_data='date:today'),
            InlineKeyboardButton(text='Вчера', callback_data='date:yesterday'),
        ]
    ])


def workshops_keyboard():
    buttons = []
    for key, name in WORKSHOPS.items():
        buttons.append([InlineKeyboardButton(text=name, callback_data=f'workshop:{key}')])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def positions_keyboard():
    buttons = []
    for key, name in POSITIONS.items():
        buttons.append([InlineKeyboardButton(text=name, callback_data=f'position:{key}')])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def roles_keyboard(position):
    """Только те должности, для которых есть расценка на позиции."""
    buttons = []
    for key in RATES[position]:
        buttons.append([InlineKeyboardButton(text=ROLES[key], callback_data=f'role:{key}')])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def confirm_new_month_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text='Да', callback_data='new_month:yes'),
            InlineKeyboardButton(text='Отмена', callback_data='new_month:no'),
        ]
    ])
