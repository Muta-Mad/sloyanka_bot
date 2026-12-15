#!/bin/bash
set -e

# каталог, куда workflow копирует проект
cd ~/salary-bot

run_compose() {
    docker compose -p salary-bot -f docker-compose.yml "$@"
}

echo "Build new bot image"
run_compose build -q bot

echo "Start containers (migrations are applied on bot start)"
run_compose up -d --wait --wait-timeout 120

# show final result
run_compose ps

echo "Remove dangling images"
docker image prune -f
