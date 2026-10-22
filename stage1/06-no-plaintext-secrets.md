# 06. Пароли, сертификаты и API-ключи не хранятся в открытом виде

**Пункт чек-листа:** Пароли от баз данных, сертификаты и API-ключи НЕ хранятся в открытом виде в переменных окружения (`environment`) или файлах конфигурации.

## Что считается секретом в нашем проекте
| Секрет | Где нужен |
|---|---|
| пароль PostgreSQL | postgres, forgejo |
| `SECRET_KEY` Forgejo | forgejo |
| `INTERNAL_TOKEN` Forgejo | forgejo |
| пароль администратора Forgejo | создание админа |
| (срок #2) TLS-сертификаты, пароли Grafana | proxy, grafana |

## Правила
1. В `environment` стека — **никаких значений секретов**. Допустимо только `...__FILE=/run/secrets/<имя>` (путь, а не значение).
2. В репозитории нет паролей открытым текстом: `ansible/group_vars/all/vault.yml` зашифрован `ansible-vault`.
3. Пароль vault не коммитится: `--ask-vault-pass` или файл `.vault_pass` в `.gitignore`.
4. Сгенерированные значения (SECRET_KEY, INTERNAL_TOKEN) создаются на `manager1` один раз: `forgejo generate secret SECRET_KEY` или `openssl rand -hex 32`, сразу кладутся в Docker Secret, не пишутся в файлы.
5. В Ansible: `no_log: true` для задач с секретами, чтобы они не попадали в вывод.
6. Файл `.gitignore`: `.vagrant/`, `.vault_pass`, `*.retry`.

## Самопроверка (grep)
```bash
grep -rniE 'password|passwd|secret|token' stack/ ansible/ Vagrantfile
# допустимы только имена переменных/секретов и пути /run/secrets/..., но не значения
ansible-vault view ansible/group_vars/all/vault.yml   # только с паролем
```
Проверка живого кластера:
```bash
docker service inspect forgejo_forgejo --format '{{json .Spec.TaskTemplate.ContainerSpec.Env}}'
docker service inspect forgejo_db --format '{{json .Spec.TaskTemplate.ContainerSpec.Env}}'
```
В выводе не должно быть паролей, только `*_FILE`.

## Что оставляем слабым местом и фиксируем в README
- Redis без пароля, но в `internal`-сети `backend` (см. 08); пароль в строке подключения нельзя вынести в `_FILE`.
- Пароль админа из `vault.yml` на хосте проверяющего расшифровывается в памяти Ansible — приемлемо.

## Критерий готовности
- `grep` по репозиторию и `docker service inspect` не находят значений секретов.
- Объяснимо на защите: где хранится исходник секрета (vault), как попадает в кластер (Docker Secret).

## Как реализовано фактически
Вместо `ansible-vault` секреты **генерируются случайно** ролью `secrets` при первом запуске (`lookup('community.general.random_string')`) и сразу кладутся в Docker Secrets. Они нигде не хранятся в репозитории, повторный запуск существующие секреты не трогает. Пароль админа Forgejo (`forgejo_admin`):
```bash
vagrant ssh manager1 -c 'docker exec $(docker ps -q -f name=forgejo_forgejo) cat /run/secrets/admin_password'
```
