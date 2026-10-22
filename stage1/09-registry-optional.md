# 09. (Опционально) Локальный Docker Registry

**Пункт чек-листа:** (Опционально): Развернут локальный сервер Docker Registry для дистрибуции собственных образов.

## Нужен ли он нам
Forgejo, Postgres и Redis берутся из публичных реестров, собственных образов нет → registry **не обязателен**. Имеет смысл, если:
- будем собирать кастомный образ (например, Forgejo с entrypoint для секретов, п. 07);
- хотим, чтобы стенд работал без доступа к интернету после первого прогона;
- нужен бонус в глазах проверяющего.

Рекомендация: делать в последнюю очередь, после пунктов 01–08.

## Схема
```mermaid
flowchart LR
  B[manager1: docker build + push] --> R[(registry:5000)]
  R --> N2[manager2 pull]
  R --> N3[manager3 pull]
```

## Шаги
1. Сервис в Swarm (отдельный стек `registry`):
   ```yaml
   services:
     registry:
       image: registry:2
       ports: ["5000:5000"]
       volumes: [registry_data:/var/lib/registry]
       deploy:
         placement:
           constraints: [node.hostname == manager1]
   volumes:
     registry_data:
   ```
2. Доверие к registry: либо insecure — в `/etc/docker/daemon.json` на всех узлах `"insecure-registries": ["192.168.56.11:5000"]` (роль `docker`, handler на рестарт), либо самоподписанный сертификат (правильнее, пригодится для TLS на этапе 2; ключ — через Docker Secret).
3. Сборка и публикация:
   ```bash
   docker build -t 192.168.56.11:5000/forgejo-custom:1 .
   docker push 192.168.56.11:5000/forgejo-custom:1
   ```
4. В стеке использовать `image: 192.168.56.11:5000/forgejo-custom:1`; при деплое с `--with-registry-auth`, если включена аутентификация.
5. Ограничения: данные registry на одном узле (как и остальные volume до этапа 2).

## Как проверить
```bash
curl http://192.168.56.11:5000/v2/_catalog
vagrant ssh manager3 -c "docker pull 192.168.56.11:5000/forgejo-custom:1"
```

## Критерий готовности
- Образ собран, загружен в registry и подтянут на другой узел автоматически при деплое.
- Если решили пропустить — явно записать в README: «registry не используется, т.к. собственных образов нет».
