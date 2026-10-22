# 08. Сервисы разбиты на подсети по принципу наименьших привилегий

**Пункт чек-листа:** Сервисы разбиты на разные подсети по принципу наименьших привилегий.

## Схема
```mermaid
flowchart LR
  subgraph frontend [overlay: frontend]
    P[proxy / routing mesh]
    F1[forgejo]
  end
  subgraph backend [overlay: backend, internal]
    F2[forgejo]
    DB[(postgres)]
    R[(redis)]
  end
  P --> F1
  F2 --> DB
  F2 --> R
```
`forgejo` подключён к обеим сетям (это один сервис, на схеме показан дважды), БД и Redis — только к `backend`. Внешний мир и proxy до них добраться не могут.

## Шаги
1. Объявить сети в стеке:
   ```yaml
   networks:
     frontend:
       driver: overlay
     backend:
       driver: overlay
       internal: true        # нет выхода наружу и нет внешнего доступа
   ```
2. Привязать сервисы:
   - `forgejo`: `networks: [frontend, backend]`
   - `db`: `networks: [backend]`
   - `cache`: `networks: [backend]`
   - `proxy` (срок #2): `networks: [frontend]`
3. Порты публиковать только у входной точки (на этапе 1 — у `forgejo` 3000; на этапе 2 — у proxy 80/443). У `db` и `cache` нет `ports:`.
4. (Опционально) шифрование overlay-трафика: `driver_opts: { encrypted: "" }` (использует IPsec, нагрузка выше; для `backend` с БД имеет смысл).
5. Задать подсети явно (`ipam`), чтобы не пересечься с `192.168.56.0/24`: например `10.10.1.0/24` и `10.10.2.0/24`.

## Как проверить (пригодится на защите)
```bash
# forgejo → db доступен
docker exec <forgejo> sh -c 'nc -zv db 5432'
# посторонний контейнер в frontend не видит db
docker run --rm --network <stack>_frontend alpine sh -c 'nc -zv -w2 db 5432'   # должно не сработать
# БД не слушает на хосте
ss -ltnp | grep 5432      # пусто
docker network inspect forgejo_backend --format '{{.Internal}}'   # true
```
> `docker run` не может подключиться к overlay-сети без флага `attachable: true`; для теста временно объявить сеть attachable либо проверять из сервиса proxy на этапе 2.

## Критерий готовности
- Postgres и Redis недоступны снаружи и из `frontend`.
- Forgejo работает, подключаясь к БД через `backend`.
- Описано в README: какие сервисы в каких сетях и почему.
