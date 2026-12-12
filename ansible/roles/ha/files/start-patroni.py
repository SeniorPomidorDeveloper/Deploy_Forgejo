#!/usr/bin/python3
import os
import time
from pathlib import Path

import yaml


runtime = Path("/run/bdz-ha")
credential_names = {"superuser": "pg_superuser_password", "replication": "pg_replication_password"}
for _ in range(120):
    if all((runtime / name).is_file() for name in credential_names.values()):
        break
    time.sleep(2)

config = yaml.safe_load(Path("/etc/bdz-patroni.yml").read_text())
config["postgresql"]["authentication"] = {
    role: {
        "username": "postgres" if role == "superuser" else "replicator",
        "password": (runtime / filename).read_text().strip(),
    }
    for role, filename in credential_names.items()
}
os.umask(0o077)
config_path = runtime / "patroni.yml"
config_path.write_text(yaml.safe_dump(config))
os.execv("/usr/bin/patroni", ["patroni", str(config_path)])
