require "yaml"
inv   = YAML.load_file(File.join(__dir__, "ansible/inventory.yml"))["all"]
vm    = inv["vars"]
nodes = inv["children"]["managers"]["hosts"]

Vagrant.configure("2") do |config|
  config.vm.box = vm["vm_box"]
  config.vm.box_url = vm["vm_box_url"]
  config.vm.box_download_checksum_type = "sha256"
  config.vm.box_download_checksum = vm["vm_box_sha256"]
  config.vm.boot_timeout = 600
  config.vm.synced_folder ".", "/vagrant", disabled: true

  config.trigger.after :destroy do |t|
    t.run = { inline: "rm -f #{File.join(__dir__, '.vagrant', 'known_hosts')}" }
  end

  nodes.each_with_index do |(name, host), index|
    config.vm.define name do |node|
      node.vm.hostname = name
      node.vm.network "private_network", ip: host["node_ip"]
      node.vm.disk :disk, name: "garage-#{name}", size: vm["vm_garage_disk_size"]
      node.vm.provider "virtualbox" do |vb|
        vb.name = "bdz-#{name}"
        vb.memory = vm["vm_memory"]
        vb.cpus = vm["vm_cpus"]
        vb.linked_clone = true
      end

      if index == nodes.size - 1
        node.vm.provision "ansible" do |a|
          a.playbook = "ansible/site.yml"
          a.inventory_path = "ansible/inventory.yml"
          a.config_file = "ansible/ansible.cfg"
          a.limit = "all"
          a.compatibility_mode = "2.0"
        end
      end
    end
  end
end
