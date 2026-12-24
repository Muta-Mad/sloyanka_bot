from datetime import date
from decimal import Decimal

import pytest

from app.constants import FIXED_PAY, RATES
from app.services import salary

USER = 7_000_000_001  # больше int32, как бывает у Telegram
OTHER = 42
DAY = date(2026, 12, 1)


@pytest.mark.parametrize(
    ('position', 'role', 'weight', 'expected'),
    [
        ('pampushki', 'assembly', '1000', '1475.00'),  # 1000 * 5.9 / 4
        ('pampushki', 'assembly', '1000.5', '1475.74'),  # 1475.7375 -> вверх
        ('lux', 'depositor', '100.5', '542.70'),  # 100.5 * 5.4 / 1
        ('sugar', 'assembly', '1', '3.33'),  # 10 / 3
        ('milovashka', 'assembly', '1000', '4400.00'),  # 1000 * 8.8 / 2
        ('milovashka', 'trays', '1000', '4400.00'),
        ('milovashka', 'depositor', '1000', '5000.00'),
        ('milovashka', 'glazer', '1000', '5000.00'),
        ('gluing', 'assembly', '1000', '4360.00'),  # 1000 * 21.8 / 5
        ('gluing', 'depositor', '1000', '5400.00'),
        ('sensa', 'depositor', '1000', '6500.00'),  # оклад, кг не влияют
        ('sensa', 'depositor', '1', '6500.00'),
        ('sensa', 'assembly', '250.5', '5000.00'),
    ],
)
def test_calc_amount(position, role, weight, expected):
    assert salary.calc_amount(position, role, Decimal(weight)) == Decimal(expected)


def test_every_role_in_rates_has_people():
    for roles in RATES.values():
        for people, rate in roles.values():
            assert people > 0 and rate > 0


def test_fixed_pay_is_positive():
    for roles in FIXED_PAY.values():
        assert all(pay > 0 for pay in roles.values())


async def add(session, user_id=USER, work_date=DAY, weight='1000'):
    return await salary.add_record(
        session, user_id, work_date, 'pampushki', 'pampushki', 'assembly', Decimal(weight)
    )


async def test_empty_summary(session):
    summary = await salary.get_month_summary(session, USER)
    assert (summary.earned, summary.advance, summary.remaining) == (0, 0, 0)


async def test_month_total(session):
    await add(session)
    await add(session, weight='500')
    await add(session, work_date=date(2026, 12, 2))
    await add(session, user_id=OTHER)

    summary = await salary.get_month_summary(session, USER)
    assert summary.earned == Decimal('3687.50')


async def test_advance_is_subtracted(session):
    await add(session)
    await salary.add_advance(session, USER, Decimal('500'))
    await salary.add_advance(session, USER, Decimal('100.50'))

    summary = await salary.get_month_summary(session, USER)
    assert summary.advance == Decimal('600.50')
    assert summary.remaining == Decimal('874.50')


async def test_close_month_resets_only_this_user(session):
    await add(session)
    await salary.add_advance(session, USER, Decimal('500'))
    await add(session, user_id=OTHER)

    await salary.close_month(session, USER)

    summary = await salary.get_month_summary(session, USER)
    assert (summary.earned, summary.advance) == (0, 0)
    assert (await salary.get_month_summary(session, OTHER)).earned == Decimal('1475.00')

    # закрытые записи остаются в истории
    records = await salary.list_records(session, USER)
    assert len(records) == 1 and records[0].closed
    assert await salary.list_records(session, USER, closed=False) == []


async def test_shift_number_counts_within_calendar_month(session):
    await add(session, work_date=date(2026, 11, 30))
    first = await add(session, work_date=date(2026, 12, 1))
    later = await add(session, work_date=date(2026, 12, 10))
    same_day = await add(session, work_date=date(2026, 12, 1))
    await add(session, user_id=OTHER, work_date=date(2026, 12, 1))

    assert await salary.shift_number(session, first) == 1
    assert await salary.shift_number(session, same_day) == 2
    assert await salary.shift_number(session, later) == 3  # смена задним числом идет по дате


async def test_get_record_only_own_and_open(session):
    record = await add(session)
    assert await salary.get_record(session, USER, record.id) is record
    assert await salary.get_record(session, OTHER, record.id) is None

    await salary.close_month(session, USER)
    assert await salary.get_record(session, USER, record.id) is None


async def test_update_record_recalculates_amount(session):
    record = await add(session)  # пампушки, сборка: 1475.00

    await salary.update_record(session, record, weight=Decimal('2000'))
    assert record.amount == Decimal('2950.00')

    await salary.update_record(session, record, position='lux', role='depositor')
    assert record.amount == Decimal('10800.00')  # 2000 * 5.4
    assert (await salary.get_month_summary(session, USER)).earned == Decimal('10800.00')


async def test_delete_record(session):
    record = await add(session)
    await add(session, weight='500')

    await salary.delete_record(session, record)

    assert (await salary.get_month_summary(session, USER)).earned == Decimal('737.50')
