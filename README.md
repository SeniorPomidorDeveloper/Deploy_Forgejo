# БДЗ: Forgejo на Docker Swarm

Запуск (VirtualBox; также `vmware_desktop`, `libvirt`):
```bash
PROVIDER=virtualbox vagrant up          # 3 ВМ → Docker → Swarm (3 manager) → Forgejo
vagrant provision manager3              # повторный прогон Ansible на готовых ВМ
```
Forgejo: http://192.168.56.11:3000 (доступен на любой ноде), пользователь `forgejo_admin`.
Пароль: см. `stage1/06-no-plaintext-secrets.md`.

Структура: `Vagrantfile`, `ansible/` (роли `common`, `docker`, `swarm`, `secrets`, `stack`), `stage1/` (описание пунктов), `PLAN.md`.
