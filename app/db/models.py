from datetime import date
from decimal import Decimal

from sqlalchemy import BigInteger, Index, Numeric, String, false
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Record(Base):
    """Смена: сколько сделано и сколько заработано."""

    __tablename__ = 'records'
    __table_args__ = (Index('ix_records_user_open', 'user_id', 'closed'),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger)
    work_date: Mapped[date]
    workshop: Mapped[str] = mapped_column(String(32))
    position: Mapped[str] = mapped_column(String(32))
    role: Mapped[str] = mapped_column(String(32))
    weight: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    closed: Mapped[bool] = mapped_column(default=False, server_default=false())


class Advance(Base):
    """Аванс, вычитается из заработка за месяц."""

    __tablename__ = 'advances'
    __table_args__ = (Index('ix_advances_user_open', 'user_id', 'closed'),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    closed: Mapped[bool] = mapped_column(default=False, server_default=false())
