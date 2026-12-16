#!/bin/sh
set -eu
awk -v mount="$BDZ_REPOSITORY_MOUNT" '$5 == mount && / - fuse\.juicefs / { found = 1 } END { exit !found }' /proc/self/mountinfo
probe=$(su-exec git mktemp "$BDZ_REPOSITORY_MOUNT/repositories/.start.XXXXXX")
trap 'rm -f "$probe"' EXIT
su-exec git sh -ec 'printf bdz > "$1"; test "$(cat "$1")" = bdz' sh "$probe"
rm -f "$probe"
trap - EXIT
install -d -o git -g git /data/git /data/gitea /run/forgejo
umask 077
export FORGEJO__storage__MINIO_ACCESS_KEY_ID="$(cat /run/secrets/forgejo_s3_id)"
export FORGEJO__storage__MINIO_SECRET_ACCESS_KEY="$(cat /run/secrets/forgejo_s3_secret)"
touch /run/forgejo/app.ini
environment-to-ini -o /run/forgejo/app.ini
unset FORGEJO__storage__MINIO_ACCESS_KEY_ID FORGEJO__storage__MINIO_SECRET_ACCESS_KEY
chown git:git /run/forgejo/app.ini
export HOME=/data/git
exec su-exec git /app/gitea/forgejo-cli --work-path /data/gitea --config /run/forgejo/app.ini web
