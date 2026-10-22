# 05. Мультисервисное приложение (Forgejo) развёрнуто на Swarm в базовой конфигурации

**Пункт чек-листа:** Выбранное мультисервисное приложение развернуто на кластере Docker Swarm (в базовой конфигурации).

## Состав приложения
| Сервис | Образ | Роль |
|---|---|---|
| forgejo | `codeberg.org/forgejo/forgejo:<фиксированная версия>` | веб + git по HTTP/SSH |
| db | `postgres:16` | база данных |
| cache | `redis:7` | кэш, сессии, очереди |

Версии фиксируем (не `latest`) — воспроизводимый деплой и безопасный rolling update потом.

## Схема
```mermaid
flowchart LR
  U[Клиент :3000] --> F[forgejo]
  F --> DB[(postgres)]
  F --> R[(redis)]
```

## Шаги
1. Написать `stack/forgejo.yml` (Compose v3.8+ для `docker stack deploy`).
2. Настройка Forgejo через переменные `FORGEJO__секция__КЛЮЧ` (не секретные):
   - `FORGEJO__database__DB_TYPE=postgres`, `__HOST=db:5432`, `__NAME=forgejo`, `__USER=forgejo`
   - `FORGEJO__server__ROOT_URL=http://192.168.56.11:3000/`
   - `FORGEJO__security__INSTALL_LOCK=true` — пропустить веб-мастер установки
   - `FORGEJO__cache__ADAPTER=redis`, `__HOST=redis://cache:6379/0`
   - секретные значения — только через файлы (см. 06 и 07).
3. Volumes (на этом этапе локальные, фиксируем сервисы на узле через `placement.constraints: node.hostname == manager1` для db и forgejo). Это упрощение осознанное: общее хранилище — задача срока #2.
4. Публикация порта: `3000:3000` (routing mesh Swarm — доступен на IP любой ноды). SSH-порт 2222 — по желанию.
5. Деплой Ansible-ролью `stack`: скопировать файл на `manager1`, выполнить
   ```bash
   docker stack deploy -c /opt/stack/forgejo.yml forgejo
   ```
   (модуль `community.docker.docker_stack`).
6. Первый администратор: после запуска создать командой внутри контейнера, пароль брать из Docker Secret, а не из аргумента в явном виде:
   ```bash
   docker exec $(docker ps -qf name=forgejo_forgejo) sh -c \
     'forgejo admin user create --admin --username admin --email admin@example.local --password "$(cat /run/secrets/admin_password)"'
   ```
   Выполнять из Ansible с `no_log`, один раз (проверять, что пользователя ещё нет).
7. Healthcheck для forgejo и postgres (`pg_isready`) — понадобится для rolling update.

## Как проверить
```bash
docker stack services forgejo      # все 1/1
docker stack ps forgejo --no-trunc # нет Rejected/Failed
curl -I http://192.168.56.12:3000  # отвечает с любой ноды
```
В браузере: войти админом, создать репозиторий, `git clone`/`git push` по HTTP.

## Критерий готовности
- Все три сервиса запущены, UI доступен по IP любой ноды.
- Создание репозитория и push работают, данные переживают перезапуск сервиса (`docker service update --force`).

## Типичные проблемы
- Forgejo стартует раньше БД → использовать `restart_policy` и healthcheck.
- Права на volume `/data` (пользователь `git`, UID 1000).
- Неверный `ROOT_URL` → битые ссылки clone.
