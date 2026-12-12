# БДЗ: Forgejo на Docker Swarm

Запуск в VirtualBox

```bash
vagrant up --provider=virtualbox
vagrant provision manager3
```

Vagrant создаёт три ВМ с отдельными дисками по 8 ГиБ и запускает Ansible.
Плавающий IP Forgejo — `192.168.56.20`, вход — `https://192.168.56.20`.
Внутренний плавающий IP HAProxy — `192.168.56.21`.
Пользователь Forgejo — `forgejo_admin`. Получение пароля описано в `stage1/06-no-plaintext-secrets.md`.

Если `manager3` выключен, Ansible можно запустить с хоста командой `ansible-playbook -i ansible/inventory.yml ansible/site.yml`. Для первого запуска нужны все три ВМ. При повторном запуске достаточно двух доступных менеджеров с кворумом.

PostgreSQL 16 работает под управлением Patroni и etcd на трёх ВМ. Forgejo подключается к `pg-rw:15432` через HAProxy. На том же внутреннем IP порт `26380` ведёт к Redis Sentinel. На чистом стенде две реплики Forgejo используют JuiceFS для Git-репозиториев и бакет Garage для объектных данных. Traefik принимает HTTPS и Git по SSH на порту 2222. Grafana доступна по пути `/grafana/`.

Конфигурация JuiceFS и Garage рассчитана на чистый стенд. Существующий локальный том Forgejo нужно перенести отдельно, чтобы его репозитории и объекты остались доступны через новые хранилища.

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

## Поэтапное обновление

Перед первым обновлением примените текущую конфигурацию к трём ВМ. Смените версии образов и при необходимости версию клиента JuiceFS в `ansible/group_vars/all/main.yml` или передайте файл с переопределениями через `-e @versions.yml`. Для PostgreSQL требуется явная пара версий пакетов `rolling_postgres_packages` с ключами `postgresql-16` и `patroni`. Без этой пары шаг PostgreSQL пропускается.

```bash
ansible-playbook -i ansible/inventory.yml ansible/rolling-update.yml -e @versions.yml
```

Порядок обновления — etcd, PostgreSQL и Patroni, Redis и Sentinel, Garage, JuiceFS, сервис выдачи секретов, Traefik, Forgejo, сборщики и хранилища наблюдаемости, Grafana. Для систем с кворумом playbook проходит по одной ВМ и ждёт восстановления реплик. Перед обновлением основного узла PostgreSQL или Redis выполняется управляемое переключение. Обновление останавливается при неуспешной проверке. Swarm автоматически откатывает неудачную замену задачи. Откат PostgreSQL, etcd, Redis и Garage зависит от совместимости формата данных и требует отдельной процедуры для выбранных версий.

Для проверки с ноутбука подготовьте демонстрационный репозиторий с коммитом и открытой задачей, SSH-доступ к Git, токен записи в `BDZ_FORGEJO_TOKEN` и AWS CLI с ключом бакета `forgejo`. Передайте публичный сертификат из секрета `bdz_tls_crt`. Оставьте открытым туннель к внутреннему S3 в отдельном терминале.

```bash
vagrant ssh manager1 -- -N -L 127.0.0.1:19000:192.168.56.21:9000
```

```bash
python3 ansible/roles/rolling/files/probe-update.py \
  --git-url ssh://git@192.168.56.20:2222/demo/probe.git \
  --repo demo/probe --issue 1 --ca bdz.pem --report update.jsonl \
  -- -e @versions.yml
```

Проверки выполняются одновременно с обновлением. Рядом с отчётом сохраняется журнал Ansible с отметками времени. В отчёт попадают HTTPS, Git по SSH, запись через API Forgejo и запись с последующим чтением объекта S3. Любая ошибка или тайм-аут дают ненулевой код завершения. Отсутствие ошибок подтверждает результат для записанного прогона и его частоты проверок.
