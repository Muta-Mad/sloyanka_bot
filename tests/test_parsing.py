from datetime import date
from decimal import Decimal

import pytest

from app.bot import parsing
from app.bot.parsing import parse_date, parse_number


@pytest.mark.parametrize(
    ('text', 'expected'),
    [
        ('1000', Decimal('1000.00')),
        ('1 000,5', Decimal('1000.50')),
        ('0.125', Decimal('0.13')),
        ('15000.999', Decimal('15001.00')),
    ],
)
def test_parse_number_valid(text, expected):
    assert parse_number(text) == expected


def test_parse_number_places():
    assert parse_number('100,5555', places='0.001') == Decimal('100.556')


@pytest.mark.parametrize('text', [None, '', 'abc', '0', '-5', '0.001', 'inf', 'nan', '1e20'])
def test_parse_number_invalid(text):
    assert parse_number(text) is None


@pytest.mark.parametrize(
    ('text', 'expected'),
    [
        ('01.10.2026', date(2026, 10, 1)),
        (' 5.3.26 ', date(2026, 3, 5)),
    ],
)
def test_parse_date_valid(text, expected):
    assert parse_date(text) == expected


@pytest.mark.parametrize('text', [None, '', 'вчера', '32.01.2026', '2026-10-01'])
def test_parse_date_invalid(text):
    assert parse_date(text) is None


@pytest.mark.parametrize(
    ('today', 'text', 'expected'),
    [
        (date(2026, 12, 15), '05.03', date(2026, 3, 5)),
        (date(2027, 1, 2), '31.12', date(2026, 12, 31)),
        (date(2026, 12, 15), '16.12', date(2026, 12, 16)),  # завтра остается будущим, бот его отклонит
    ],
)
def test_parse_date_without_year(monkeypatch, today, text, expected):
    class FakeDate(date):
        @classmethod
        def today(cls):
            return today

    monkeypatch.setattr(parsing, 'date', FakeDate)
    assert parse_date(text) == expected
