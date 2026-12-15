from aiogram import Router

from app.bot.handlers import add_shift, edit_shift, fallback, menu

router = Router()
# порядок важен: кнопки меню работают из любого шага, устаревшие кнопки и непонятный текст - последними
router.include_routers(menu.router, add_shift.router, edit_shift.router, fallback.router)
