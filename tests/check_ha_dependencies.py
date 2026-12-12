import http.cookiejar
import re
import shlex
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid


NODES = {f"192.168.56.{10 + index}": f"manager{index}" for index in range(1, 4)}
URL = "http://192.168.56.20:3000"


def ssh(node, command):
    response = subprocess.run(
        ("vagrant", "ssh", node, "-c", command),
        check=True, capture_output=True, text=True, timeout=60,
    )
    return response.stdout.strip()


def eventually(probe, seconds=100):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            if value := probe():
                return value
        except (OSError, subprocess.SubprocessError):
            pass
        time.sleep(2)
    raise RuntimeError(f"Timed out waiting for {probe.__name__}")


def pg_primary():
    candidates = " ".join(NODES)
    address = ssh("manager1", f'for address in {candidates}; do curl -fs --max-time 2 "http://$address:8008/primary" >/dev/null && echo "$address"; done; true')
    return NODES.get(address)


def psql(node, sql):
    return ssh(node, "sudo -u postgres psql -v ON_ERROR_STOP=1 -AtX -d postgres -c " + shlex.quote(sql))


def redis_primary():
    address = ssh("manager1", "sudo docker exec bdz-sentinel redis-cli --raw -h 192.168.56.21 -p 26380 SENTINEL get-master-addr-by-name bdz | head -n1")
    return NODES.get(address)


def browser():
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
    )


def forgejo_healthy():
    with browser().open(URL + "/api/healthz", timeout=5) as reply:
        return reply.status == 200


def signed_in(client):
    with client.open(URL + "/user/settings", timeout=5) as reply:
        return urllib.parse.urlsplit(reply.url).path == "/user/settings"


def login():
    client = browser()
    with client.open(URL + "/user/login", timeout=5) as reply:
        token = re.search(rb'name="_csrf"\s+value="([^"]+)"', reply.read())

    password = ssh("manager1", """
        container=$(sudo docker ps -q --filter label=com.docker.swarm.service.name=forgejo_forgejo)
        sudo docker exec "$container" cat /run/secrets/admin_password
    """)
    fields = {"user_name": "forgejo_admin", "password": password}
    if token:
        fields["_csrf"] = token.group(1).decode()
    request = urllib.request.Request(
        URL + "/user/login",
        urllib.parse.urlencode(fields).encode(),
        headers={"Origin": URL, "Referer": URL + "/user/login"},
    )
    with client.open(request, timeout=10):
        pass
    if not signed_in(client):
        raise RuntimeError("Forgejo administrator login failed")
    return client


def main():
    eventually(forgejo_healthy)
    old_pg = eventually(pg_primary)
    table = "bdz_ha_probe_" + uuid.uuid4().hex
    psql(old_pg, f"CREATE TABLE {table} (id int PRIMARY KEY); INSERT INTO {table} VALUES (1);")
    try:
        ssh(old_pg, "sudo systemctl stop bdz-patroni")
        new_pg = eventually(lambda: (node := pg_primary()) and node != old_pg and node)
        assert psql(new_pg, f"SELECT id FROM {table}") == "1"
        eventually(forgejo_healthy)
        print(f"PostgreSQL: {old_pg} -> {new_pg}, committed write preserved")
    finally:
        ssh(old_pg, "sudo systemctl start bdz-patroni")
        psql(eventually(pg_primary), f"DROP TABLE {table}")

    old_redis = eventually(redis_primary)
    client = login()
    started = time.monotonic()
    try:
        ssh(old_redis, "sudo docker stop -t 0 bdz-redis")
        new_redis = eventually(lambda: (node := redis_primary()) and node != old_redis and node)
        eventually(forgejo_healthy)
        retained = signed_in(client)
        print(f"Redis: {old_redis} -> {new_redis}, Forgejo healthy after {time.monotonic() - started:.1f}s")
        print(f"Session created just before test survived: {retained}")
    finally:
        ssh(old_redis, "sudo docker start bdz-redis")


if __name__ == "__main__":
    main()
