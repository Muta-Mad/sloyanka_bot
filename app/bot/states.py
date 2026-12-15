from aiogram.fsm.state import State, StatesGroup


class Shift(StatesGroup):
    """Шаги добавления смены."""

    work_date = State()
    workshop = State()
    position = State()
    role = State()
    weight = State()


class EditShift(StatesGroup):
    """Исправление сохраненной смены, id смены лежит в данных состояния."""

    work_date = State()
    position = State()
    role = State()
    weight = State()


class Advance(StatesGroup):
    amount = State()
