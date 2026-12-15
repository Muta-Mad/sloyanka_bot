#!/bin/sh
# Проверки внутри контейнера бота (БД уже поднята docker compose).
set -e

echo "Compile sources"
python -m compileall -q app migrations tests

echo "Apply migrations to empty database"
alembic upgrade head

echo "Check that models match migrations"
alembic check

echo "Check downgrade/upgrade"
alembic downgrade base
alembic upgrade head

echo "Run tests"
pip install -q --root-user-action=ignore -r requirements-dev.txt
python -m pytest -q
