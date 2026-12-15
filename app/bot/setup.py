from aiogram import Dispatcher
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.bot.handlers import router
from app.bot.middlewares import DbSessionMiddleware
from app.db.base import session_maker


def create_dispatcher(sessions: async_sessionmaker = session_maker) -> Dispatcher:
    dp = Dispatcher()
    dp.update.outer_middleware(DbSessionMiddleware(sessions))
    dp.include_router(router)
    return dp
