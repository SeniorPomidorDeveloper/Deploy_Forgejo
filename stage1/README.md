# Срок #1 — подробные шаги по пунктам чек-листа

Общий план: [../PLAN.md](../PLAN.md). Источник пунктов: `../BDZ_Checklists.html`.

| № | Пункт | Файл |
|---|---|---|
| 1 | Скрипты поднимают ≥3 ВМ | [01-vms.md](01-vms.md) |
| 2 | Docker ставится автоматически | [02-docker.md](02-docker.md) |
| 3 | Автоматическая инициализация Swarm | [03-swarm-init.md](03-swarm-init.md) |
| 4 | Ноды в кластере, ≥3 Manager | [04-swarm-join-managers.md](04-swarm-join-managers.md) |
| 5 | Forgejo развёрнут на Swarm | [05-deploy-forgejo.md](05-deploy-forgejo.md) |
| 6 | Нет паролей/ключей в открытом виде | [06-no-plaintext-secrets.md](06-no-plaintext-secrets.md) |
| 7 | Docker Secrets | [07-docker-secrets.md](07-docker-secrets.md) |
| 8 | Сети по принципу наименьших привилегий | [08-network-isolation.md](08-network-isolation.md) |
| 9 | (Опц.) Docker Registry | [09-registry-optional.md](09-registry-optional.md) |

Порядок выполнения: 1 → 2 → 3 → 4 → (7 + 6) → 8 → 5 → 9. Секреты и сети нужно готовить до деплоя приложения, поэтому пункт 5 по факту собирается из 6–8.
