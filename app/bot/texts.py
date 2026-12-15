from decimal import Decimal

from app.constants import MONTHS_PREPOSITIONAL, POSITIONS, ROLES, WORKSHOPS
from app.db.models import Record
from app.services.salary import MonthSummary


def fmt_kg(weight: Decimal) -> str:
    """1000.500 -> 1000.5"""
    return format(weight.normalize(), 'f')


def month_summary(summary: MonthSummary) -> str:
    text = f'Всего заработано за месяц: {summary.earned:.2f} руб.'
    if summary.advance:
        text += (
            f'\nАванс: {summary.advance:.2f} руб.'
            f'\nОсталось получить: {summary.remaining:.2f} руб.'
        )
    return text


def shift_saved(record: Record, number: int) -> str:
    return (
        f'За эту смену вы заработали {record.amount:.2f} руб.\n'
        f'{record.work_date:%d.%m.%Y} — ваша {number}-я смена '
        f'в {MONTHS_PREPOSITIONAL[record.work_date.month]}.'
    )


def shift_card(record: Record) -> str:
    return (
        f'Смена {record.work_date:%d.%m.%Y}\n'
        f'Цех: {WORKSHOPS[record.workshop]}\n'
        f'Позиция: {POSITIONS[record.position]}\n'
        f'Должность: {ROLES[record.role]}\n'
        f'Вес: {fmt_kg(record.weight)} кг\n'
        f'Заработано: {record.amount:.2f} руб.'
    )
