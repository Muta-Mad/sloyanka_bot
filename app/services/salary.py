"""Работа с данными о сменах и авансах. Не делает commit - это задача вызывающего кода."""
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import and_, delete, extract, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants import FIXED_PAY, RATES
from app.db.models import Advance, Record

CENT = Decimal('0.01')


@dataclass
class MonthSummary:
    earned: Decimal
    advance: Decimal

    @property
    def remaining(self) -> Decimal:
        return self.earned - self.advance


def calc_amount(position: str, role: str, weight: Decimal) -> Decimal:
    """Заработок за смену: оклад или расценка за кг, поделенная на всех, кто стоит на этой должности."""
    if position in FIXED_PAY:
        return Decimal(FIXED_PAY[position][role]).quantize(CENT)
    people, rate = RATES[position][role]
    return (weight * Decimal(str(rate)) / people).quantize(CENT, ROUND_HALF_UP)


async def add_record(
    session: AsyncSession,
    user_id: int,
    work_date: date,
    workshop: str,
    position: str,
    role: str,
    weight: Decimal,
) -> Record:
    record = Record(
        user_id=user_id,
        work_date=work_date,
        workshop=workshop,
        position=position,
        role=role,
        weight=weight,
        amount=calc_amount(position, role, weight),
    )
    session.add(record)
    await session.flush()
    return record


async def get_record(session: AsyncSession, user_id: int, record_id: int) -> Record | None:
    """Смена текущего месяца, принадлежащая пользователю."""
    return await session.scalar(
        select(Record).where(
            Record.id == record_id, Record.user_id == user_id, Record.closed.is_(False)
        )
    )


async def update_record(session: AsyncSession, record: Record, **changes) -> Record:
    """Изменение смены (work_date, position, role, weight) с пересчетом заработка."""
    for field, value in changes.items():
        setattr(record, field, value)
    record.amount = calc_amount(record.position, record.role, record.weight)
    await session.flush()
    return record


async def delete_record(session: AsyncSession, record: Record) -> None:
    await session.execute(delete(Record).where(Record.id == record.id))


async def shift_number(session: AsyncSession, record: Record) -> int:
    """Какая это по счету смена пользователя в календарном месяце смены."""
    return await session.scalar(
        select(func.count()).where(
            Record.user_id == record.user_id,
            extract('year', Record.work_date) == record.work_date.year,
            extract('month', Record.work_date) == record.work_date.month,
            or_(
                Record.work_date < record.work_date,
                and_(Record.work_date == record.work_date, Record.id <= record.id),
            ),
        )
    )


async def get_month_summary(session: AsyncSession, user_id: int) -> MonthSummary:
    """Заработок и авансы за текущий (не закрытый) месяц."""
    earned = await session.scalar(
        select(func.coalesce(func.sum(Record.amount), 0)).where(
            Record.user_id == user_id, Record.closed.is_(False)
        )
    )
    advance = await session.scalar(
        select(func.coalesce(func.sum(Advance.amount), 0)).where(
            Advance.user_id == user_id, Advance.closed.is_(False)
        )
    )
    return MonthSummary(earned=Decimal(earned), advance=Decimal(advance))


async def add_advance(session: AsyncSession, user_id: int, amount: Decimal) -> Advance:
    advance = Advance(user_id=user_id, amount=amount)
    session.add(advance)
    await session.flush()
    return advance


async def close_month(session: AsyncSession, user_id: int) -> None:
    """Закрытие месяца, подсчет начинается с нуля."""
    await session.execute(
        update(Record).where(Record.user_id == user_id, Record.closed.is_(False)).values(closed=True)
    )
    await session.execute(
        update(Advance).where(Advance.user_id == user_id, Advance.closed.is_(False)).values(closed=True)
    )


async def list_records(
    session: AsyncSession, user_id: int, closed: bool | None = None, limit: int = 100
) -> list[Record]:
    query = select(Record).where(Record.user_id == user_id)
    if closed is not None:
        query = query.where(Record.closed.is_(closed))
    query = query.order_by(Record.work_date.desc(), Record.id.desc()).limit(limit)
    return list(await session.scalars(query))

