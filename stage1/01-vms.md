# 01. Скрипты автоматизации поднимают ≥3 виртуальные машины

**Пункт чек-листа:** Подготовлены скрипты автоматизации, которые успешно поднимают как минимум 3 виртуальные машины.

## Что делаем
Vagrantfile создаёт 3 ВМ (`manager1`, `manager2`, `manager3`) в VMware с фиксированными IP в приватной сети.

## Предусловия на хосте
- VMware Workstation (Linux) установлен и работает.
- Vagrant (2.4+), плагин и утилита:
  ```bash
  vagrant plugin install vagrant-vmware-desktop
  # Vagrant VMware Utility — отдельный пакет/сервис с сайта HashiCorp, после установки:
  sudo systemctl enable --now vagrant-vmware-utility
  ```
- Ansible на хосте (`ansible-core`, коллекция `community.docker`):
  ```bash
  ansible-galaxy collection install community.docker community.general
  ```
- Бокс с поддержкой `vmware_desktop` (напр. `bento/ubuntu-22.04`). Проверьте на странице бокса в Vagrant Cloud.

## Шаги
1. Описать ВМ циклом, чтобы число узлов менялось одной переменной.
2. Задать ресурсы: 2 vCPU, 3 GB RAM (Forgejo+Postgres+Redis на 3 узлах влезают; позже добавится мониторинг — можно 4 GB).
3. Приватная сеть со статическими IP: `192.168.56.11/12/13`.
4. Вынести провайдер в переменную (`PROVIDER=vmware_desktop` по умолчанию), чтобы проверяющий мог переключить на `libvirt`/`virtualbox`.
5. Ansible-provisioner запускать один раз на последней ВМ (`ansible.limit = "all"`), иначе плейбук выполнится три раза.

## Эскиз Vagrantfile
```ruby
NODES = 3
BOX   = "bento/ubuntu-22.04"
PROVIDER = ENV.fetch("PROVIDER", "vmware_desktop")

Vagrant.configure("2") do |config|
  config.vm.box = BOX
  config.vm.synced_folder ".", "/vagrant", disabled: true

  (1..NODES).each do |i|
    config.vm.define "manager#{i}" do |node|
      node.vm.hostname = "manager#{i}"
      node.vm.network "private_network", ip: "192.168.56.#{10 + i}"
      node.vm.provider PROVIDER do |v|
        v.vmx["memsize"] = "3072"   # для vmware_desktop
        v.vmx["numvcpus"] = "2"
      end

      if i == NODES
        node.vm.provision "ansible" do |a|
          a.playbook = "ansible/site.yml"
          a.limit = "all"
          a.compatibility_mode = "2.0"
        end
      end
    end
  end
end
```
> Параметры памяти/CPU у каждого провайдера свои; для libvirt/VirtualBox нужен свой блок. Проверить при реализации.

## Как проверить
```bash
vagrant up
vagrant status          # 3 машины running
vagrant ssh manager1 -c "ping -c1 192.168.56.12 && ping -c1 192.168.56.13"
```

## Критерий готовности
- `vagrant up` с нуля создаёт 3 работающие ВМ без ручных действий.
- ВМ видят друг друга по IP и по имени (имена прописываются в `/etc/hosts` ролью `common`).

## Типичные проблемы
- Нет Vagrant VMware Utility → ошибка плагина при `up`.
- Конфликт с KVM-модулями при VirtualBox (для VMware не актуально).
- Подсеть `192.168.56.0/24` может пересечься с существующей — поменять префикс.
