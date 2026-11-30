#!/usr/bin/env bash
# Experimental: keep agent, Caddy and DNS running; briefly stop panel to quiesce peer edits.
set -Eeuo pipefail
umask 077
[[ $EUID == 0 ]] || exit 1
cd /opt/networld-vpn
exec 8>/run/lock/networld-vpn-maintenance.lock
flock -n 8 || { echo 'Maintenance already running'; exit 1; }
docker() { command docker "$@" 8>&-; }
OUT=${1:?absolute new output path required}
[[ $OUT = /* && ! -e $OUT ]] || exit 1
# Reject remote Docker contexts: volume paths must belong to this host.
[[ -z ${DOCKER_HOST:-} && $(docker context show) == default ]] || { echo 'Local default Docker context required'; exit 1; }
[[ $(docker compose ps --status running -q panel | wc -l) == 1 && $(docker compose ps --status running -q agent | wc -l) == 1 ]] || { echo 'Core must be running'; exit 1; }
TMP=$(mktemp -d "$(dirname "$OUT")/.hot.XXXXXXXX")
resume=0; helper_name=""
finish() { rc=$?; trap - EXIT; set +e; if [[ -n $helper_name ]]; then docker rm -f "$helper_name" >/dev/null 2>&1 || true; fi; if ((resume)); then docker compose up -d --no-deps --no-build --pull never --wait --wait-timeout 120 panel || rc=1; fi; rm -rf -- "$TMP"; exit "$rc"; }
trap finish EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
volumes=(panel-data agent-data)
if docker compose config --services | grep -qx caddy; then
  [[ $(docker compose ps --status running -q caddy | wc -l) == 1 ]] || exit 1
  volumes+=(caddy-data caddy-config)
fi
if grep -q '^COMPOSE_FILE=.*:compose\.pihole\.yml$' .env; then
  [[ $(docker compose ps --status running -q pihole | wc -l) == 1 ]] || exit 1
  volumes+=(pihole-data)
fi
# Local named volumes only. Existing agent image is an isolated Python helper.
helper=$(docker inspect --format '{{.Image}}' "$(docker compose ps --status running -q agent)")
[[ $helper =~ ^sha256:[0-9a-f]{64}$ ]] || exit 1
for vol in "${volumes[@]}"; do
  docker volume inspect "networld-vpn_$vol" | python3 -c 'import json,sys; v=json.load(sys.stdin)[0]; assert v["Driver"]=="local" and v["Scope"]=="local" and not v.get("Options") and v["Labels"]["com.docker.compose.project"]=="networld-vpn" and v["Labels"]["com.docker.compose.volume"]==sys.argv[1]' "$vol"
done
cp .env VERSION "$TMP/"
# Only the panel is stopped. No automatic fallback to cold mode.
resume=1
printf '%s\n' 'Pausing panel only; VPN and DNS remain running.'
docker compose stop panel
for vol in "${volumes[@]}"; do
  mkdir -m 700 "$TMP/$vol-stage"
  helper_name="networld-vpn-hot-$$-$RANDOM"
  source_mount="type=volume,source=networld-vpn_$vol,target=/source,readonly"
  owner_caps=()
  if [[ $vol == agent-data || $vol == pihole-data ]]; then
    # Live SQLite readers need WAL/SHM coordination on the original filesystem.
    source_mount="${source_mount%,readonly}"
    owner_caps=(--cap-add SETUID --cap-add SETGID)
  fi
  echo "Online snapshot: $vol" >&2
  docker run --name "$helper_name" --rm --pull never --network none --read-only --cap-drop ALL \
    --cap-add DAC_OVERRIDE --cap-add CHOWN --cap-add FOWNER "${owner_caps[@]}" --security-opt no-new-privileges \
    --user 0:0 --mount "$source_mount" \
    --mount "type=bind,source=$PWD/scripts/hot-snapshot.py,target=/snapshot.py,readonly" \
    --mount "type=bind,source=$TMP/$vol-stage,target=/out" --entrypoint python "$helper" \
    /snapshot.py /source "/out/$vol.tar.gz" "$vol"
  helper_name=""
  [[ -f $TMP/$vol-stage/$vol.tar.gz && ! -L $TMP/$vol-stage/$vol.tar.gz ]] || exit 1
  mv "$TMP/$vol-stage/$vol.tar.gz" "$TMP/$vol.tar.gz"
done
if ! cmp -s .env "$TMP/.env" || ! cmp -s VERSION "$TMP/VERSION"; then echo "Deployment changed during backup" >&2; exit 1; fi
# Resume panel before validating or encrypting the archive.
docker compose up -d --no-deps --no-build --pull never --wait --wait-timeout 120 panel
resume=0
tar -czf "$TMP/bundle.tmp" -C "$TMP" .env VERSION "${volumes[@]/%/.tar.gz}"
python3 scripts/validate-backup.py --bundle "$TMP/bundle.tmp"
chmod 600 "$TMP/bundle.tmp"
# Atomic no-clobber publication on the same filesystem.
ln "$TMP/bundle.tmp" "$OUT"
echo "$OUT"
