from aiogram.filters.callback_data import CallbackData

BACK = 'back'
CANCEL = 'cancel'


class ShiftAction(CallbackData, prefix='shift'):
    """Действия с сохраненной сменой: open, list, weight, date, position, delete, delete_yes."""

    action: str
    id: int = 0
