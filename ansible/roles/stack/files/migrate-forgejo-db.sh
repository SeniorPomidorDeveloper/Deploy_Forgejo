set -euo pipefail

stack=$1
endpoint=$2
umask 077
work=$(mktemp -d /var/lib/postgresql/bdz-migrate.XXXXXX)
paused=false
pgpass=$(mktemp /run/bdz-ha/migration.XXXXXX)
cleanup() {
    result=$?
    if [ "$result" -ne 0 ] && [ "$paused" = true ]; then
        docker service scale --detach "${stack}_forgejo=1" >/dev/null || true
    fi
    rm -f "$pgpass" "$work/dump.sql"
    rmdir "$work"
}
trap cleanup EXIT

printf '%s:15432:forgejo:forgejo:%s\n' "$endpoint" "$(cat /run/bdz-ha/db_password)" > "$pgpass"
export PGPASSFILE="$pgpass"
target=(psql -X -v ON_ERROR_STOP=1 -h "$endpoint" -p 15432 -U forgejo -d forgejo)
state=$("${target[@]}" -Atc "SELECT CASE WHEN to_regclass('bdz_migration.legacy_forgejo') IS NOT NULL THEN 'migrated' WHEN EXISTS (SELECT 1 FROM pg_tables WHERE schemaname = 'public') THEN 'occupied' ELSE 'empty' END")
if [ "$state" = migrated ]; then
    exit 0
fi
if [ "$state" != empty ]; then
    exit 1
fi

source_container=$(docker ps -q --filter "label=com.docker.swarm.service.name=${stack}_db")
test -n "$source_container"
paused=true
docker service scale --detach=false "${stack}_forgejo=0" >/dev/null
docker exec "$source_container" pg_dump --no-owner --no-acl -U forgejo forgejo > "$work/dump.sql"
printf '\nCREATE SCHEMA bdz_migration;\nCREATE TABLE bdz_migration.legacy_forgejo (copied_at timestamptz DEFAULT now());\n' >> "$work/dump.sql"
"${target[@]}" --single-transaction -f "$work/dump.sql" >/dev/null
paused=false
echo migrated
