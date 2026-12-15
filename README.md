# Бот учета заработной платы для ООО "Слоянка"

Telegram-бот (aiogram, long polling) + PostgreSQL.

## Структура

```
app/
  main.py            запуск бота
  config.py          настройки из .env (pydantic-settings)
  constants.py       цеха, позиции, должности, расценки
  db/base.py         engine и фабрика сессий SQLAlchemy (asyncpg)
  db/models.py       таблицы records (смены) и advances (авансы)
  services/salary.py расчет заработка и запросы к БД
  bot/               хендлеры, клавиатуры, middleware с сессией БД
migrations/          миграции Alembic
tests/               pytest: разбор ввода, расчет, диалог бота
```

## Запуск на сервере (Docker)

```bash
cp .env.example .env   # вписать BOT_TOKEN и POSTGRES_PASSWORD
docker compose up -d --build
docker compose logs -f bot
```

Поднимаются два контейнера: `db` (PostgreSQL 17, данные в volume `pgdata`) и `bot`.
При старте `bot` сам применяет миграции (`alembic upgrade head`).
Часовой пояс задан в `docker-compose.yml` (`TZ: Europe/Moscow`), от него зависит, какой день считается «сегодня».

Бэкап базы:

```bash
docker compose exec db pg_dump -U salary salary > backup.sql
```

## CI/CD (GitHub Actions)

- `.github/workflows/codecheck.yaml`: на каждый PR в `master` проверяет, что старые миграции не изменены,
  собирает образ и запускает `docker/ci.sh` (миграции на чистой БД, `alembic check`, downgrade/upgrade, pytest).
- `.github/workflows/deploy_master.yaml`: на push в `master` (или вручную) повторяет проверки,
  собирает `.env` из `.env.example` и секретов, копирует проект на сервер в `~/salary-bot`
  и запускает `docker/deploy_server.sh` (сборка, `docker compose up -d --wait`, очистка старых образов).

Настройка в GitHub, Settings → Environments → создать окружение `prod`:

| Тип | Имя | Значение |
|---|---|---|
| secret | `BOT_TOKEN` | токен от @BotFather |
| secret | `POSTGRES_PASSWORD` | пароль PostgreSQL |
| secret | `SSH_DEPLOY_USER` | пользователь на сервере |
| secret | `SSH_DEPLOY_KEY` | приватный SSH-ключ этого пользователя |
| variable | `SSH_DEPLOY_HOST` | адрес сервера |

На сервере нужны Docker с Compose v2, а пользователь должен состоять в группе `docker`.
Каталог `~/salary-bot` при каждом деплое перезаписывается целиком (`rm: true`), база в нем не хранится:
она лежит в Docker volume `salary-bot_pgdata`. Пароль PostgreSQL задается только при первом создании volume,
поэтому секрет `POSTGRES_PASSWORD` потом менять нельзя без смены пароля в самой базе.

## Локальный запуск

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
docker compose up -d db   # или свой PostgreSQL, параметры в .env
alembic upgrade head
python -m app.main
```

Тесты (нужен PostgreSQL из `.env` с примененными миграциями; каждый тест откатывает свои изменения):

```bash
pip install -r requirements-dev.txt
pytest
```

Новая миграция после изменения моделей:

```bash
alembic revision --autogenerate -m "описание"
```
