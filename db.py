import sqlite3

from config import DB_PATH


def get_connection():
    return sqlite3.connect(DB_PATH)


def create_tables():
    """Создание таблиц смен и авансов."""
    with get_connection() as connection:
        connection.execute('''
            CREATE TABLE IF NOT EXISTS records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                work_date TEXT NOT NULL,
                workshop TEXT NOT NULL,
                position TEXT NOT NULL,
                role TEXT NOT NULL,
                weight REAL NOT NULL,
                amount REAL NOT NULL,
                closed INTEGER NOT NULL DEFAULT 0
            )
        ''')
        connection.execute('''
            CREATE TABLE IF NOT EXISTS advances (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                amount REAL NOT NULL,
                closed INTEGER NOT NULL DEFAULT 0
            )
        ''')


def add_record(user_id, work_date, workshop, position, role, weight, amount):
    """Сохранение смены."""
    with get_connection() as connection:
        connection.execute(
            'INSERT INTO records (user_id, work_date, workshop, position, role, weight, amount) '
            'VALUES (?, ?, ?, ?, ?, ?, ?)',
            (user_id, work_date, workshop, position, role, weight, amount),
        )


def get_day_total(user_id, work_date):
    """Заработок за день в текущем месяце."""
    with get_connection() as connection:
        row = connection.execute(
            'SELECT COALESCE(SUM(amount), 0) FROM records '
            'WHERE user_id = ? AND work_date = ? AND closed = 0',
            (user_id, work_date),
        ).fetchone()
    return row[0]


def get_month_total(user_id):
    """Заработок за текущий месяц."""
    with get_connection() as connection:
        row = connection.execute(
            'SELECT COALESCE(SUM(amount), 0) FROM records WHERE user_id = ? AND closed = 0',
            (user_id,),
        ).fetchone()
    return row[0]


def add_advance(user_id, amount):
    """Сохранение аванса."""
    with get_connection() as connection:
        connection.execute(
            'INSERT INTO advances (user_id, amount) VALUES (?, ?)',
            (user_id, amount),
        )


def get_advance_total(user_id):
    """Сумма авансов за текущий месяц."""
    with get_connection() as connection:
        row = connection.execute(
            'SELECT COALESCE(SUM(amount), 0) FROM advances WHERE user_id = ? AND closed = 0',
            (user_id,),
        ).fetchone()
    return row[0]


def close_month(user_id):
    """Закрытие месяца, подсчет начинается с нуля."""
    with get_connection() as connection:
        connection.execute(
            'UPDATE records SET closed = 1 WHERE user_id = ? AND closed = 0',
            (user_id,),
        )
        connection.execute(
            'UPDATE advances SET closed = 1 WHERE user_id = ? AND closed = 0',
            (user_id,),
        )
