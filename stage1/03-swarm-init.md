# 03. Скрипты автоматически инициализируют Swarm-кластер

**Пункт чек-листа:** Скрипты автоматически инициализируют Swarm-кластер.

## Что делаем
Роль `swarm` на первом узле (`manager1`) выполняет `docker swarm init` и сохраняет токены для присоединения остальных.

## Шаги
1. Определить, что узел ещё не в Swarm (идемпотентность) — это делает сам модуль `docker_swarm`.
2. Инициализировать Swarm, явно указав адрес приватной сети (иначе Docker выберет NAT-интерфейс Vagrant):
   ```yaml
   - name: Init swarm on first manager
     community.docker.docker_swarm:
       state: present
       advertise_addr: "{{ ansible_host_private_ip }}"   # 192.168.56.11
       listen_addr: "{{ ansible_host_private_ip }}:2377"
     when: inventory_hostname == groups['managers'][0]
     register: swarm_init
   ```
3. Получить токены:
   ```yaml
   - name: Get swarm info
     community.docker.docker_swarm_info:
     register: swarm_info
     when: inventory_hostname == groups['managers'][0]
   ```
   `swarm_info.swarm_facts.JoinTokens.Manager` — токен для manager.
4. Сделать токен доступным другим хостам: `set_fact` с `delegate_to`/`hostvars['manager1']`.
5. (По желанию) задать лейблы узлам, понадобятся на этапе 2: `docker node update --label-add zone=a manager1`.

## Нюансы
- `advertise_addr` обязателен: у ВМ есть минимум два интерфейса (NAT и приватная сеть).
- Токены — секретные данные: в Ansible использовать `no_log: true`, не печатать в вывод и не писать в файлы репозитория.

## Как проверить
```bash
vagrant ssh manager1 -c "docker info --format '{{.Swarm.LocalNodeState}} {{.Swarm.ControlAvailable}}'"
# active true
vagrant ssh manager1 -c "docker node ls"
```

## Критерий готовности
- После плейбука `manager1` в состоянии `active`, `ControlAvailable=true`.
- Повторный запуск плейбука не пересоздаёт кластер.
