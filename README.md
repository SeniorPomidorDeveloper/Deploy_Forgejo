# БДЗ: Forgejo на Docker Swarm

Запуск в VirtualBox

```bash
vagrant up --provider=virtualbox
vagrant provision manager3
```

Vagrant создаёт три ВМ с отдельными дисками по 8 ГиБ и запускает Ansible.
Плавающий IP Forgejo — `192.168.56.20`, вход — `http://192.168.56.20:3000`.
Внутренний плавающий IP для будущих сервисов — `192.168.56.21`.
Пользователь Forgejo — `forgejo_admin`. Получение пароля описано в `stage1/06-no-plaintext-secrets.md`.

Если `manager3` выключен, Ansible можно запустить с хоста командой `ansible-playbook -i ansible/inventory.yml ansible/site.yml`. Для первого запуска нужны все три ВМ. При повторном запуске достаточно двух доступных менеджеров с кворумом.

В базовом стеке тома Forgejo и PostgreSQL находятся на `manager1`. При его отключении можно повторно применить конфигурацию Swarm с другого менеджера, а доступ к данным приложения проверяется после восстановления `manager1`.

Проверка выбора менеджера без ВМ

```bash
ansible-playbook -i localhost, tests/swarm_coordinator.yml
```

Структура: `Vagrantfile`, `ansible/` (роли `common`, `docker`, `swarm`, `secrets`, `stack`), `stage1/` (описание пунктов), `PLAN.md`.
