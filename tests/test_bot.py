"""Диалог с ботом целиком: апдейты идут в диспетчер, запросы к Telegram перехватываются."""
from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest
from aiogram import Bot
from aiogram.client.session.base import BaseSession
from aiogram.exceptions import TelegramNetworkError
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.methods import DeleteMessage, EditMessageText, SendMessage
from aiogram.types import CallbackQuery, Chat, Message, Update, User

from app.bot.callbacks import ShiftAction
from app.bot.setup import create_dispatcher
from app.constants import MONTHS_PREPOSITIONAL
from app.services import salary

USER = User(id=7_000_000_001, is_bot=False, first_name='Test')
OTHER_USER = User(id=42, is_bot=False, first_name='Other')
TODAY = date.today()
YESTERDAY = TODAY - timedelta(days=1)


class FakeTelegram(BaseSession):
    """Вместо Telegram API запоминает тексты и клавиатуры, отправленные ботом."""

    def __init__(self):
        super().__init__()
        self.texts = []
        self.markups = []
        self.broken = ()  # методы Telegram, которые завершаются ошибкой

    async def make_request(self, bot, method, timeout=None):
        if isinstance(method, self.broken):
            raise TelegramNetworkError(method=method, message='timeout')
        if text := getattr(method, 'text', None):
            self.texts.append(text)
        if hasattr(method, 'reply_markup'):
            self.markups.append(method.reply_markup)
        if 'Message' in str(method.__returning__):
            return Message(message_id=1, date=datetime.now(), chat=Chat(id=1, type='private'), text='ok')
        return True

    async def stream_content(self, *args, **kwargs):
        yield b''

    async def close(self):
        pass


# роутер бота можно подключить только к одному диспетчеру, поэтому диспетчер общий,
# а фабрика сессий подставляется в каждом тесте своя
current_sessions = {}
dispatcher = create_dispatcher(lambda: current_sessions['maker']())


class Chatter:
    def __init__(self, user=USER):
        self.user = user
        self.chat = Chat(id=user.id, type='private')
        self.telegram = FakeTelegram()
        self.bot = Bot('42:TEST', session=self.telegram)
        self.update_id = 0

    async def _feed(self, **kwargs) -> str:
        self.update_id += 1
        await dispatcher.feed_update(self.bot, Update(update_id=self.update_id, **kwargs))
        return self.telegram.texts[-1]

    def _message(self, text):
        return Message(
            message_id=self.update_id, date=datetime.now(), chat=self.chat, from_user=self.user, text=text
        )

    async def send(self, text: str) -> str:
        """Отправить сообщение, вернуть последний ответ бота."""
        return await self._feed(message=self._message(text))

    async def press(self, data: str) -> str:
        """Нажать inline-кнопку, вернуть последний ответ бота."""
        callback = CallbackQuery(
            id=str(self.update_id), from_user=self.user, chat_instance='c', message=self._message('x'), data=data
        )
        return await self._feed(callback_query=callback)

    def buttons(self) -> list[str]:
        """callback_data кнопок последней inline-клавиатуры."""
        markup = self.telegram.markups[-1]
        return [b.callback_data for row in getattr(markup, 'inline_keyboard', []) for b in row]


@pytest.fixture
def chat(sessions):
    current_sessions['maker'] = sessions
    dispatcher.fsm.storage = MemoryStorage()  # состояние диалога не переходит между тестами
    yield Chatter()
    current_sessions.clear()


async def add_shift(chat, weight='1000', day='date:today'):
    await chat.send('Добавить смену')
    await chat.press(day)
    await chat.press('workshop:pampushki')
    await chat.press('position:pampushki')
    await chat.press('role:assembly')
    return await chat.send(weight)


def open_btn(record_id: int, action: str = 'open') -> str:
    return ShiftAction(action=action, id=record_id).pack()


# --- добавление смены ---

async def test_add_shift(chat, session):
    answer = await add_shift(chat, '1000,5')

    assert answer == (
        'За эту смену вы заработали 1475.74 руб.\n'
        f'{TODAY:%d.%m.%Y} — ваша 1-я смена в {MONTHS_PREPOSITIONAL[TODAY.month]}.'
    )
    [record] = await salary.list_records(session, USER.id)
    assert record.weight == Decimal('1000.500')
    assert (record.position, record.role) == ('pampushki', 'assembly')


async def test_shift_counter_grows(chat):
    await add_shift(chat)
    assert '— ваша 2-я смена' in await add_shift(chat)


async def test_new_positions_available(chat):
    await chat.send('Добавить смену')
    await chat.press('date:today')
    await chat.press('workshop:pampushki')
    assert 'position:gluing' in chat.buttons()

    await chat.press('position:gluing')
    assert chat.buttons() == ['role:assembly', 'role:depositor', 'back']
    await chat.press('role:assembly')
    assert 'вы заработали 4360.00' in await chat.send('1000')


async def test_sensa_fixed_pay(chat, session):
    await chat.send('Добавить смену')
    await chat.press('date:today')
    await chat.press('workshop:pampushki')
    await chat.press('position:sensa')
    assert chat.buttons() == ['role:depositor', 'role:assembly', 'back']
    await chat.press('role:depositor')
    assert 'вы заработали 6500.00' in await chat.send('730')

    [record] = await salary.list_records(session, USER.id)
    assert (record.position, record.weight) == ('sensa', Decimal('730.000'))


async def test_invalid_weight_asks_again(chat, session):
    assert 'больше нуля' in await add_shift(chat, 'много')
    assert 'больше нуля' in await chat.send('-5')
    assert 'вы заработали 1475.00' in await chat.send('1000')
    assert len(await salary.list_records(session, USER.id)) == 1


async def test_future_date_rejected(chat):
    await chat.send('Добавить смену')
    assert 'не может быть в будущем' in await chat.send('01.01.2099')


# --- кнопка "Назад" ---

async def test_back_through_all_steps(chat, session):
    await chat.send('Добавить смену')
    await chat.press('date:today')
    await chat.press('workshop:pampushki')
    await chat.press('position:pampushki')
    await chat.press('role:assembly')

    assert 'Кем вы работали?' in await chat.press('back')
    assert 'role:assembly' in chat.buttons()
    assert 'Выберите позицию' in await chat.press('back')
    assert 'Выберите цех' in await chat.press('back')
    assert 'Укажите дату смены' in await chat.press('back')

    # после возврата можно пройти заново с другими ответами
    await chat.press('date:yesterday')
    await chat.press('workshop:pampushki')
    await chat.press('position:lux')
    await chat.press('role:depositor')
    assert 'вы заработали 540.00' in await chat.send('100')

    [record] = await salary.list_records(session, USER.id)
    assert (record.work_date, record.position) == (YESTERDAY, 'lux')


async def test_cancel_add_shift(chat, session):
    await chat.send('Добавить смену')
    assert await chat.press('cancel') == 'Отменено.'
    await chat.send('1000')  # бот уже не ждет вес
    assert await salary.list_records(session, USER.id) == []


async def test_stale_button(chat):
    await add_shift(chat)
    assert await chat.press('back') == 'Эта кнопка уже не действует'


# --- мои смены: редактирование и удаление ---

async def open_first_shift(chat):
    await chat.send('Мои смены')
    [button] = chat.buttons()
    await chat.press(button)
    return int(button.split(':')[2])


async def test_my_shifts_empty(chat):
    assert await chat.send('Мои смены') == 'В этом месяце смен пока нет.'


async def test_edit_weight(chat, session):
    await add_shift(chat)
    record_id = await open_first_shift(chat)

    assert 'Введите правильное количество' in await chat.press(open_btn(record_id, 'weight'))
    assert 'больше нуля' in await chat.send('ноль')
    answer = await chat.send('2000')

    assert answer.startswith('Смена исправлена.')
    assert 'Вес: 2000 кг' in answer and 'Заработано: 2950.00 руб.' in answer
    assert (await salary.get_month_summary(session, USER.id)).earned == Decimal('2950.00')


async def test_edit_date(chat, session):
    await add_shift(chat)
    record_id = await open_first_shift(chat)

    await chat.press(open_btn(record_id, 'date'))
    assert f'Смена {YESTERDAY:%d.%m.%Y}' in await chat.press('date:yesterday')
    await chat.press(open_btn(record_id, 'date'))
    assert 'не может быть в будущем' in await chat.send('01.01.2099')
    assert 'Смена 01.01.2026' in await chat.send('01.01.2026')


async def test_edit_position_and_role_with_back(chat, session):
    await add_shift(chat)
    record_id = await open_first_shift(chat)

    await chat.press(open_btn(record_id, 'position'))
    await chat.press('position:sugar')
    assert 'Выберите правильную позицию' in await chat.press('back')
    await chat.press('position:lux')
    answer = await chat.press('role:depositor')

    assert 'Позиция: Люкс в кунжуте' in answer and 'Заработано: 5400.00 руб.' in answer
    [record] = await salary.list_records(session, USER.id)
    assert (record.position, record.role, record.amount) == ('lux', 'depositor', Decimal('5400.00'))


async def test_back_from_edit_keeps_shift(chat, session):
    await add_shift(chat)
    record_id = await open_first_shift(chat)

    await chat.press(open_btn(record_id, 'weight'))
    assert (await chat.press(open_btn(record_id))).startswith('Смена ')
    # после "Назад" ввод числа уже не меняет смену
    await chat.send('5')
    [record] = await salary.list_records(session, USER.id)
    assert record.weight == Decimal('1000')


async def test_delete_shift(chat, session):
    await add_shift(chat)
    record_id = await open_first_shift(chat)

    assert 'Удалить эту смену?' in await chat.press(open_btn(record_id, 'delete'))
    assert (await chat.press(open_btn(record_id))).startswith('Смена ')  # отмена
    assert await salary.list_records(session, USER.id) != []

    await chat.press(open_btn(record_id, 'delete'))
    assert await chat.press(open_btn(record_id, 'delete_yes')) == 'Смена удалена.\n\nВ этом месяце смен пока нет.'
    assert await salary.list_records(session, USER.id) == []


async def test_cannot_touch_other_users_shift(chat, session):
    await add_shift(chat)
    [record] = await salary.list_records(session, USER.id)

    other = Chatter(OTHER_USER)
    assert 'Смена не найдена' in await other.press(open_btn(record.id, 'delete_yes'))
    assert await salary.list_records(session, USER.id) != []


async def test_closed_month_shifts_not_editable(chat):
    await add_shift(chat)
    await chat.send('Мои смены')
    [button] = chat.buttons()

    await chat.send('Начать новый месяц')
    await chat.press('new_month:yes')

    assert 'Смена не найдена' in await chat.press(button)
    assert await chat.send('Мои смены') == 'В этом месяце смен пока нет.'


# --- аванс и новый месяц ---

async def test_advance_and_new_month(chat):
    await add_shift(chat)

    await chat.send('Вычесть аванс')
    answer = await chat.send('475')
    assert 'Аванс 475.00 руб. вычтен' in answer
    assert 'Осталось получить: 1000.00 руб.' in answer

    await chat.send('Начать новый месяц')
    assert 'Отменено' in await chat.press('new_month:no')
    assert 'Осталось получить: 1000.00' in await chat.send('Заработок за месяц')

    await chat.send('Начать новый месяц')
    assert 'обнулен' in await chat.press('new_month:yes')
    assert await chat.send('Заработок за месяц') == 'Всего заработано за месяц: 0.00 руб.'


async def test_cancel_advance(chat, session):
    await chat.send('Вычесть аванс')
    assert await chat.press('cancel') == 'Отменено.'
    await chat.send('500')
    assert (await salary.get_month_summary(session, USER.id)).advance == 0


async def test_menu_button_while_entering_advance(chat):
    await chat.send('Вычесть аванс')
    assert 'Начать новый месяц?' in await chat.send('Начать новый месяц')


# --- сбои ---

async def test_unexpected_text_after_restart(chat):
    await chat.send('Добавить смену')
    dispatcher.fsm.storage = MemoryStorage()  # перезапуск: шаги диалога потеряны
    assert 'Выберите действие в меню' in await chat.send('1000')


async def test_date_button_does_not_delete_message(chat):
    """Сообщения старше 48 часов Telegram удалять не дает."""
    await chat.send('Добавить смену')
    chat.telegram.broken = (DeleteMessage,)
    assert 'Выберите цех' in await chat.press('date:today')


async def test_data_saved_even_if_reply_fails(chat, session):
    async def without_reply(action):
        chat.telegram.broken = (SendMessage, EditMessageText)
        with pytest.raises(TelegramNetworkError):
            await action
        chat.telegram.broken = ()

    async def summary():
        result = await salary.get_month_summary(session, USER.id)
        return result.earned, result.advance

    await add_shift(chat, 'не число')  # дошли до шага с весом
    await without_reply(chat.send('1000'))
    assert await summary() == (Decimal('1475.00'), 0)

    record_id = await open_first_shift(chat)
    await chat.press(open_btn(record_id, 'weight'))
    await without_reply(chat.send('2000'))
    assert await summary() == (Decimal('2950.00'), 0)

    await chat.send('Вычесть аванс')
    await without_reply(chat.send('500'))
    assert await summary() == (Decimal('2950.00'), Decimal('500.00'))

    await without_reply(chat.press(open_btn(record_id, 'delete_yes')))
    assert await summary() == (0, Decimal('500.00'))

    await without_reply(chat.press('new_month:yes'))
    assert await summary() == (0, 0)
