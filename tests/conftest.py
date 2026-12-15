"""Тесты с БД работают в базе из настроек (.env) с примененными миграциями.

Каждый тест выполняется в транзакции, которая откатывается в конце,
поэтому данные в базе не остаются.
"""
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.config import settings


@pytest.fixture
async def connection():
    engine = create_async_engine(settings.database_url, poolclass=NullPool)
    async with engine.connect() as conn:
        transaction = await conn.begin()
        yield conn
        await transaction.rollback()
    await engine.dispose()


@pytest.fixture
def sessions(connection) -> async_sessionmaker:
    # commit внутри кода приложения становится savepoint внешней транзакции
    return async_sessionmaker(
        bind=connection, expire_on_commit=False, join_transaction_mode='create_savepoint'
    )


@pytest.fixture
async def session(sessions) -> AsyncSession:
    async with sessions() as session:
        yield session
