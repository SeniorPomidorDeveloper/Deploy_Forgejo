# План БДЗ (вариант: Forgejo) — Срок #1, до 8-й недели

## Context
БДЗ: автоматизированный Docker Swarm (≥3 Manager) + мультисервисное приложение. Тема — **Forgejo** (git-хостинг). К сроку #1 нужно ≥50% работы по чек-листу (`BDZ_Checklists.html`): ВМ → Docker → Swarm → базовый деплой → секреты → сети (+ опционально registry). Нужно согласовать тему с преподавателем (после согласования менять нельзя).
Сегодня 2026-10-14; сколько недель осталось до 8-й — уточнить, план разбит на этапы без привязки к датам.

## Решения
- Провайдер: **VMware** (Vagrant + `vagrant-vmware-desktop` + Vagrant VMware Utility; нужен VMware Workstation на Linux). Бокс с `vmware_desktop` (напр. `bento/ubuntu-22.04` или `generic/ubuntu2204`). Риск: если проверяющий без VMware — вынести провайдер в одну переменную в Vagrantfile, чтобы легко переключить на libvirt/VirtualBox.
- Автоматизация: Vagrant создаёт ВМ → Ansible provisioner ставит всё остальное. Один `vagrant up` = результат.
- Прокси: Traefik (или Nginx) — на срок #2, но порт/сеть закладываем сразу.

## Архитектура Forgejo-стека
```mermaid
flowchart LR
  U[Клиент] --> P[proxy: Traefik/Nginx]
  P --> F[forgejo x N]
  F --> DB[(PostgreSQL)]
  F --> R[(Redis: cache/session/queue)]
  F --> S[(shared storage /data)]
```
Сети overlay: `frontend` (proxy↔forgejo), `backend` (forgejo↔postgres, redis; `internal: true`). Postgres/Redis не подключены к `frontend` → принцип наименьших привилегий.

## Структура репозитория
```
bdz/
  Vagrantfile              # 3 ВМ manager1..3, private network, VMware
  ansible/
    ansible.cfg, inventory (генерируется Vagrant)
    site.yml
    roles/common/   # apt, hostname, /etc/hosts, ntp, ufw/порты Swarm
    roles/docker/   # docker-ce из репозитория Docker, группа, daemon.json
    roles/swarm/    # init на manager1, join остальных как manager
    roles/secrets/  # docker secret create из ansible-vault
    roles/stack/    # копирует и деплоит stack-файл
  stack/forgejo.yml        # docker stack
  group_vars/all/vault.yml # зашифрован ansible-vault
```

## Этапы
1. **ВМ (чек: 3 ВМ).** Vagrantfile: 3 узла (2 CPU/2–3 GB RAM), статические IP приватной сети, общий Ansible-provisioner, запускающийся один раз (на последней ВМ с `ansible.limit="all"`). Проверка: `vagrant status`, ssh между ВМ.
2. **Docker (чек: Docker ставится автоматически).** Роль `docker`: репозиторий Docker, `docker-ce`, `docker-compose-plugin`, enable service. Проверка: `docker info` на всех.
3. **Swarm (чек: init + 3 Manager).** Роль `swarm`: `docker_swarm` (community.docker) на manager1 с `advertise_addr`; токены manager через `register`, join manager2/3. Порты: 2377/tcp, 7946/tcp+udp, 4789/udp. Проверка: `docker node ls` — 3 Manager, один Leader (кворум Raft 3 узла переживает падение 1).
4. **Секреты (чек: нет паролей в environment/файлах).** Роль `secrets`: `docker_secret` из ansible-vault: `db_password`, `forgejo_secret_key`, `forgejo_internal_token`, `admin_password`. В stack-файле — секция `secrets:` (external). Forgejo читает через `FORGEJO__database__PASSWD__FILE=/run/secrets/db_password` (суффикс `__FILE`; проверить в доке Forgejo для установки в Docker), Postgres — `POSTGRES_PASSWORD_FILE`. Vault-пароль не коммитить. Проверка: `docker service inspect` не показывает паролей; `grep -r` по репо чисто.
5. **Сети (чек: подсети).** Две overlay-сети (см. выше), `backend` internal; опубликован только порт proxy/Forgejo. Проверка: из контейнера forgejo доступен postgres, из proxy — нет.
6. **Базовый деплой Forgejo (чек: приложение развёрнуто).** `stack/forgejo.yml`: forgejo (codeberg.org/forgejo/forgejo:<версия, не latest>), postgres:16, redis. Пока 1 реплика, данные в локальных volume (закреплено placement-constraint) — осознанное упрощение до срока #2. Проверка: Web UI на :3000 с любой ноды (routing mesh), создать репозиторий, push по HTTP.
7. **(Опционально) Registry.** `registry:2` как stack-сервис на :5000 (insecure/self-signed TLS в `daemon.json`), нужен только если будут свои образы — для чистого Forgejo можно пропустить или отметить как «задел».
8. **Репетиция сдачи.** `vagrant destroy -f && vagrant up` с нуля, засечь время; пройти чек-лист срока #1; подготовить схему + список команд демонстрации.

## Недельный график (подстроить под остаток времени)
| Нед. | Что |
|---|---|
| 1 | Согласовать тему; поставить Vagrant+VMware plugin, тест-бокс; шаги 1–2 |
| 2 | Шаг 3 (Swarm), идемпотентность повторного запуска |
| 3 | Шаги 4–5 (секреты, сети) |
| 4 | Шаг 6 (деплой Forgejo), отладка |
| 5 | Буфер, шаг 7, README, репетиция (шаг 8) |

## Задел под срок #2 (не делаем сейчас, но не мешаем)
- Stateful: репо Forgejo на общем хранилище (NFS/Ceph/Linstor); БД — Postgres с репликацией (Patroni) или хранилище с репликацией, т.к. одиночный NFS = SPOF.
- Traefik + TLS, ≥2–3 реплики Forgejo (требует Redis для сессий/очередей и общий `/data`).
- Rolling update: `update_config: parallelism, delay, order: start-first`, healthcheck.
- Prometheus+Grafana (node-exporter, cAdvisor), Loki+Promtail; демонстрация отказа ноды.

## Проверка (end-to-end для срока #1)
`vagrant up` с нуля → `docker node ls` (3 Manager) → `docker stack services forgejo` (все реплики 1/1) → открыть UI → `docker secret ls` и `docker service inspect` без открытых паролей → тест изоляции сетей → пройти пункты 1–8 из «Срок #1» в `BDZ_Checklists.html`.
