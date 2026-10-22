# 02. На ВМ автоматически устанавливается Docker

**Пункт чек-листа:** На виртуальные машины автоматически устанавливается Docker.

## Что делаем
Ansible-роли `common` и `docker` подготавливают узлы и ставят Docker Engine из официального репозитория Docker.

## Роль `common`
- `apt update`, базовые пакеты: `ca-certificates`, `curl`, `gnupg`, `python3-pip` (нужен модулям Docker для Ansible).
- Прописать `/etc/hosts` для `manager1..3` (по `inventory`).
- Включить синхронизацию времени (`chrony`/`systemd-timesyncd`) — важно для TLS-сертификатов Swarm.
- Отключить swap не обязательно, но желательно для предсказуемости.
- Открыть порты Swarm, если включён файрвол: `2377/tcp`, `7946/tcp+udp`, `4789/udp`. Проще оставить ufw выключенным в учебной среде и отметить это в README.

## Роль `docker`
Задачи по порядку:
1. Скачать ключ GPG Docker в `/etc/apt/keyrings/docker.asc`.
2. Добавить репозиторий `https://download.docker.com/linux/ubuntu` (`apt_repository`).
3. Установить `docker-ce`, `docker-ce-cli`, `containerd.io`, `docker-buildx-plugin`, `docker-compose-plugin`.
4. Установить Python-модуль `docker` (`pip` или пакет `python3-docker`) для модулей `community.docker`.
5. Добавить пользователя `vagrant` в группу `docker`.
6. `/etc/docker/daemon.json`: ротация логов (`"log-driver": "json-file", "log-opts": {"max-size": "10m", "max-file": "3"}`); позже сюда же добавится insecure-registry.
7. `systemd`: `enabled: true`, `state: started`; handler на рестарт при изменении `daemon.json`.

## Как проверить
```bash
ansible all -i .vagrant/provisioners/ansible/inventory -m command -a "docker --version"
vagrant ssh manager2 -c "docker run --rm hello-world"
```

## Критерий готовности
- На всех трёх ВМ `docker info` работает без `sudo` у пользователя `vagrant`.
- Повторный запуск плейбука ничего не меняет (идемпотентность: `changed=0`).

## Типичные проблемы
- Не перезапущен демон после правки `daemon.json`.
- Группа `docker` применится только после нового логина — для Ansible использовать `become: true`.
