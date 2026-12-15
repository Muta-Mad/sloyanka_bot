from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

MAX_NUMBER = Decimal('100000000')
HALF_YEAR = timedelta(days=182)


def parse_number(text: str | None, places: str = '0.01') -> Decimal | None:
    """Положительное число из текста пользователя или None."""
    try:
        value = Decimal((text or '').replace(',', '.').replace(' ', ''))
    except InvalidOperation:
        return None
    if not value.is_finite() or not 0 < value < MAX_NUMBER:
        return None
    value = value.quantize(Decimal(places), ROUND_HALF_UP)
    return value if value > 0 else None


def parse_date(text: str | None) -> date | None:
    """Дата в формате ДД.ММ.ГГГГ, ДД.ММ.ГГ или ДД.ММ (ближайший к сегодня год: в январе 31.12 - прошлый)."""
    text = (text or '').strip()
    for fmt in ('%d.%m.%Y', '%d.%m.%y'):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            pass
    today = date.today()
    try:
        value = datetime.strptime(f'{text}.{today.year}', '%d.%m.%Y').date()
    except ValueError:
        return None
    return value.replace(year=today.year - 1) if value - today > HALF_YEAR else value
