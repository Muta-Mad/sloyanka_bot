import asyncio
import logging

from aiogram import Bot

from app.bot.setup import create_dispatcher
from app.config import settings
from app.db.base import engine

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


async def main() -> None:
    try:
        await create_dispatcher().start_polling(Bot(settings.bot_token))
    finally:
        await engine.dispose()


if __name__ == '__main__':
    asyncio.run(main())
