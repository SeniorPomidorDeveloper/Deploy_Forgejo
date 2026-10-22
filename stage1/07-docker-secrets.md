# 07. Использован встроенный механизм Docker Secrets

**Пункт чек-листа:** Использован встроенный механизм Docker Secrets или интеграция с внешними инструментами.

## Как работает
Docker Secrets хранятся в Raft-логе Swarm в зашифрованном виде (шифрование at-rest, ключ — autolock опционально) и передаются только тем узлам, где запущены сервисы, которым секрет выдан. Внутрь контейнера секрет монтируется как файл в **tmpfs**: `/run/secrets/<имя>` — на диск узла не пишется.

```mermaid
flowchart LR
  V[ansible-vault] -->|docker_secret| S[(Swarm Raft: secrets)]
  S -->|tmpfs /run/secrets| F[forgejo]
  S -->|tmpfs /run/secrets| DB[postgres]
```

## Шаги
1. Создание секретов Ansible-ролью `secrets` на `manager1` (до деплоя стека):
   ```yaml
   - name: Create docker secrets
     community.docker.docker_secret:
       name: "{{ item.name }}"
       data: "{{ item.value }}"
       state: present
     loop:
       - { name: db_password,            value: "{{ vault_db_password }}" }
       - { name: forgejo_secret_key,     value: "{{ vault_secret_key }}" }
       - { name: forgejo_internal_token, value: "{{ vault_internal_token }}" }
       - { name: admin_password,         value: "{{ vault_admin_password }}" }
     no_log: true
   ```
   Секреты в Swarm неизменяемы: для смены пароля создаётся новый секрет с другим именем (`db_password_v2`) и обновляется сервис.
2. Подключение в стеке:
   ```yaml
   secrets:
     db_password:            { external: true }
     forgejo_secret_key:     { external: true }
     forgejo_internal_token: { external: true }
     admin_password:         { external: true }

   services:
     db:
       environment:
         POSTGRES_USER: forgejo
         POSTGRES_DB: forgejo
         POSTGRES_PASSWORD_FILE: /run/secrets/db_password
       secrets: [db_password]
     forgejo:
       environment:
         FORGEJO__database__PASSWD_URI: file:/run/secrets/db_password
         FORGEJO__security__SECRET_KEY_URI: file:/run/secrets/forgejo_secret_key
         FORGEJO__security__INTERNAL_TOKEN_URI: file:/run/secrets/forgejo_internal_token
         FORGEJO__oauth2__JWT_SECRET_URI: file:/run/secrets/forgejo_oauth2_jwt_secret
         FORGEJO__server__LFS_JWT_SECRET_URI: file:/run/secrets/forgejo_lfs_jwt_secret
       secrets: [db_password, forgejo_secret_key, forgejo_internal_token, admin_password]
   ```
   > Важно: суффикс `__FILE` (environment-to-ini) **записывает значение в `/data/gitea/conf/app.ini`** открытым текстом — это нарушает требование. Поэтому используются настройки `*_URI`: Forgejo сам читает файл на лету, в `app.ini` попадает только путь. Роль `stack` проверяет это после деплоя (задача "Make sure app.ini contains no secret values").
3. (Рекомендуется) включить autolock: `docker swarm init --autolock` / `docker_swarm: autolock_managers: true` — ключ разблокировки тогда нужно сохранить; усложняет перезапуск менеджеров, решить после обсуждения.

## Как проверить
```bash
docker secret ls
docker exec <forgejo-контейнер> ls -l /run/secrets
docker exec <forgejo-контейнер> mount | grep /run/secrets    # tmpfs
docker secret inspect db_password    # значения нет, только метаданные
```

## Критерий готовности
- Секреты созданы автоматически, сервисы запущены и работают.
- В контейнерах секреты в `/run/secrets` (tmpfs), в `docker service inspect` значений нет.

## Альтернатива (не для этого этапа)
HashiCorp Vault — мощнее (ротация, аудит), но требует отдельного HA-кластера и снижает шансы уложиться в 50%. Docker Secrets достаточно по требованиям.
