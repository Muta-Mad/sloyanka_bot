# Бот учета заработной платы для ООО "Слоянка"

## Запуск на сервере (Docker)

На сервере нужны Docker и Docker Compose.

```bash
# склонировать проект на сервер
cp .env.example .env   # вписать токен от @BotFather
docker compose up -d --build
docker compose logs -f bot   # посмотреть логи
```

Бот перезапускается сам после падения и после перезагрузки сервера (`restart: unless-stopped`).
База лежит в `data/salary.db` рядом с проектом, при пересборке контейнера не пропадает.
Для бэкапа достаточно скопировать этот файл.

Часовой пояс задан в `docker-compose.yml` (`TZ: Europe/Moscow`), от него зависит, какой день считается «сегодня».

## Локальный запуск

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # вписать токен от @BotFather
python bot.py
```

Данные хранятся в SQLite (`salary.db`), файл создается сам при первом запуске.
