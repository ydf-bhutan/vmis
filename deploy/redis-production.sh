#!/bin/sh
set -eu
umask 077

fail() {
    printf '%s\n' "$1" >&2
    exit 1
}

case "${NOTIFICATION_NAMESPACE}" in
    ''|*[!A-Za-z0-9_-]*) fail 'NOTIFICATION_NAMESPACE must use letters, numbers, underscores or hyphens' ;;
esac
case "${VIMO_STREAM_NAMESPACE}" in
    ''|*[!A-Za-z0-9_-]*) fail 'VIMO_STREAM_NAMESPACE must use letters, numbers, underscores or hyphens' ;;
esac
case "${REDIS_PASSWORD}" in
    ''|*[!a-fA-F0-9]*) fail 'REDIS_PASSWORD must be hexadecimal' ;;
esac
case "${RATE_LIMIT_REDIS_PASSWORD}" in
    ''|*[!a-fA-F0-9]*) fail 'RATE_LIMIT_REDIS_PASSWORD must be hexadecimal' ;;
esac
if [ "${#REDIS_PASSWORD}" -lt 32 ] || [ "${#RATE_LIMIT_REDIS_PASSWORD}" -lt 32 ] ||
   [ "$REDIS_PASSWORD" = "$RATE_LIMIT_REDIS_PASSWORD" ]; then
    fail 'Redis passwords must be distinct and at least 32 hexadecimal characters each'
fi

shared_hash=$(printf %s "$REDIS_PASSWORD" | sha256sum | cut -d ' ' -f 1)
limiter_hash=$(printf %s "$RATE_LIMIT_REDIS_PASSWORD" | sha256sum | cut -d ' ' -f 1)
namespace=$NOTIFICATION_NAMESPACE
vimo=$VIMO_STREAM_NAMESPACE
acl=/tmp/vmis-users.acl

shared_keys="~${namespace}:celery:* ~${namespace}:tick-* ~vmis:read-cache:{production:${namespace}:* ~${vimo}:{vimo-streams}:*"
# Beat and the workers coordinate each scheduled task through these keys. Keep the
# queues in step with SCHEDULED_QUEUES in the notification scheduler.
for queue in notifications maintenance audit audit_ingest email_critical email; do
    shared_keys="$shared_keys ~${namespace}:${queue}:running ~${namespace}:${queue}:scheduled"
done
shared_keys="$shared_keys ~${namespace}:maintenance-healthy ~${namespace}:audit-cleanup-healthy ~${namespace}:audit-ingest-healthy ~${namespace}:email:backlog-check"
channels="&${namespace}:notifications:* &${namespace}:celery:/0.celery.pidbox &${namespace}:celery:/0.celeryev/* &${namespace}:celery:/0.celeryev/worker.*"
# Kombu's queue existence probe (EXISTS) uses an unprefixed queue name.
# Other broker keys and fanout channels retain the original global prefix.
broker_probe="(+exists %R~${namespace}.* %R~celeryev.* %R~*.celery.pidbox)"
legacy_recovery="(+eval +incr +expire +set ~${namespace}:auth:password-recovery:*)"
redis_commands="+ping +info +client|setinfo +client|setname +get +set +del +exists +expire +time +eval +evalsha +script|load"
broker_commands="+multi +exec +discard +watch +unwatch +hget +hset +hdel +hlen +llen +lpush +rpush +rpop +brpop +sadd +srem +smembers +zrevrangebyscore"
stream_commands="+zadd +zrem +zcard +zscore +zremrangebyscore +publish +subscribe +unsubscribe +psubscribe +punsubscribe"
limit_commands="+ping +eval +evalsha +time +get +mset +pexpire +zadd +zcard +zrange +zscore +zremrangebyscore +zrem"

{
    printf 'user default on #%s %s %s %s %s %s %s %s\n' \
        "$shared_hash" "$shared_keys" "$channels" "$broker_probe" "$legacy_recovery" \
        "$redis_commands" "$broker_commands" "$stream_commands"
    printf 'user limiter on #%s ~%s:rate-limit:v1:* %s\n' \
        "$limiter_hash" "$namespace" "$limit_commands"
} > "$acl"
chown redis:redis "$acl"

exec docker-entrypoint.sh redis-server --aclfile "$acl" --databases 1 \
    --appendonly yes --maxmemory "$REDIS_MAXMEMORY" --maxmemory-policy noeviction \
    --maxclients "$REDIS_MAXCLIENTS"
