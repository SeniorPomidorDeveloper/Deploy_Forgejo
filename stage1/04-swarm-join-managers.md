# 04. Ноды объединяются в кластер, ≥3 Manager

**Пункт чек-листа:** Ноды успешно объединяются в кластер. Как минимум 3 виртуальные машины должны быть в роли Manager.

## Почему именно 3 Manager
Swarm использует Raft: для работы нужен кворум (большинство). При 3 менеджерах кворум = 2, поэтому кластер переживает падение одного узла. С 2 менеджерами падение любого — потеря кворума.

## Шаги
1. Группа `managers` в inventory содержит `manager1..3`.
2. На `manager2` и `manager3` присоединиться как менеджеры:
   ```yaml
   - name: Join as manager
     community.docker.docker_swarm:
       state: join
       join_token: "{{ hostvars[groups['managers'][0]].swarm_manager_token }}"
       remote_addrs: ["{{ hostvars[groups['managers'][0]].private_ip }}:2377"]
       advertise_addr: "{{ private_ip }}"
     when: inventory_hostname != groups['managers'][0]
     no_log: true
   ```
3. Присоединять последовательно (`serial: 1` или `throttle: 1`) — одновременный join нескольких менеджеров может дать гонку Raft.
4. Явно проверить итог: `docker node ls` показывает 3 узла `Ready`, `MANAGER STATUS` — один `Leader` и два `Reachable`.
5. Добавить assert в плейбук: количество менеджеров == 3.

## Как проверить
```bash
vagrant ssh manager1 -c "docker node ls"
# manager1 Leader, manager2 Reachable, manager3 Reachable, все Active/Ready
vagrant ssh manager2 -c "docker node ls"   # менеджер видит то же
```
Бонус-проверка кворума (понадобится на этапе 2): остановить `manager1`, убедиться, что на `manager2` команды `docker node ls` работают.

## Критерий готовности
- 3 узла Ready, 3 из них Manager, выбран Leader.
- Плейбук повторно запускается без ошибок и изменений.

## Типичные проблемы
- Порты 2377/7946/4789 закрыты → join висит по таймауту.
- Join через NAT-адрес вместо приватного.
- Сильное расхождение часов на ВМ → ошибки сертификатов.
