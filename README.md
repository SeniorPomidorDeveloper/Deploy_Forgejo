# БДЗ: Forgejo на Docker Swarm

Запуск в VirtualBox

```bash
vagrant up --provider=virtualbox
vagrant provision manager3
```

Vagrant создаёт три ВМ с отдельными дисками по 8 ГиБ и запускает Ansible.
Плавающий IP Forgejo — `192.168.56.20`, вход — `http://192.168.56.20:3000`.
Внутренний плавающий IP HAProxy — `192.168.56.21`.
Пользователь Forgejo — `forgejo_admin`. Получение пароля описано в `stage1/06-no-plaintext-secrets.md`.

Если `manager3` выключен, Ansible можно запустить с хоста командой `ansible-playbook -i ansible/inventory.yml ansible/site.yml`. Для первого запуска нужны все три ВМ. При повторном запуске достаточно двух доступных менеджеров с кворумом.

PostgreSQL 16 работает под управлением Patroni и etcd на трёх ВМ. Forgejo подключается к `pg-rw:15432` через HAProxy. На том же внутреннем IP порт `26380` ведёт к Redis Sentinel. Рабочие репозитории Forgejo пока остаются в локальном томе на `manager1`.

При переходе со старого стека с сервисом `forgejo_db` выполнить перенос базы при включённом `manager1`. На время копирования Forgejo будет остановлен. Исходный том PostgreSQL сохраняется.

```bash
ansible-playbook -i ansible/inventory.yml ansible/site.yml -e ha_migrate_legacy=true
```

Проверка переключения члена PostgreSQL и основного Redis по очереди

```bash
python3 tests/check_ha_dependencies.py
```

Пароли PostgreSQL поступают из Docker Secrets в закрытый каталог `/run/bdz-ha` на ВМ. Redis и etcd принимают подключения внутри стенда по правилам `bdz_ha`. Redis реплицируется асинхронно, поэтому проверка выводит результат для сессии, созданной перед отказом, отдельно от проверки восстановления Forgejo.

Проверка выбора менеджера без ВМ

```bash
ansible-playbook -i localhost, tests/swarm_coordinator.yml
```

Структура: `Vagrantfile`, `ansible/` (роли `common`, `docker`, `swarm`, `secrets`, `stack`), `stage1/` (описание пунктов), `PLAN.md`.
