#!/bin/sh
# Map the NAS owner to the unprivileged runtime user, then exec the server.
set -eu

if [ "$(id -u)" != "0" ]; then
    exec "$@"
fi

PUID="${PUID:-1000}"
PGID="${PGID:-1000}"
case "$PUID:$PGID" in
    *[!0-9:]*|:*|*:) echo "PUID/PGID must be positive integers" >&2; exit 64 ;;
esac
if [ "$PUID" -lt 1 ] || [ "$PUID" -gt 60000 ] || [ "$PGID" -lt 1 ] || [ "$PGID" -gt 60000 ]; then
    echo "PUID/PGID must be between 1 and 60000" >&2
    exit 64
fi

# The application writes only to these two mounts. /data is small and private;
# /recordings can be huge, so only its mount root is adjusted on startup.
groupmod --non-unique --gid "$PGID" streamvault
usermod --non-unique --uid "$PUID" --gid "$PGID" streamvault
mkdir -p /data /recordings
chown -R "$PUID:$PGID" /data
chown "$PUID:$PGID" /recordings 2>/dev/null || true

if ! gosu "$PUID:$PGID" sh -c 'test -r /data && test -w /data && test -x /data && test -w /recordings && test -x /recordings'; then
    echo "StreamVault cannot write /data or /recordings as ${PUID}:${PGID}." >&2
    echo "Set PUID/PGID to the NAS owner of the mounted folders and restart." >&2
    exit 73
fi

exec gosu "$PUID:$PGID" "$@"
