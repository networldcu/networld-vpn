#!/usr/bin/env bash
# Explicit destructive reset of this Compose project, never Docker-wide cleanup.
set -Eeuo pipefail
umask 077
[[ $EUID == 0 ]] || { echo 'Run as root'; exit 1; }
exec 9>/run/lock/networld-vpn-install.lock
flock -n 9 || { echo 'Installation running; stop it first'; exit 1; }
exec 8>/run/lock/networld-vpn-maintenance.lock
flock -n 8 || { echo 'Maintenance running; try after it completes'; exit 1; }
docker() { command docker "$@" 8>&- 9>&-; }
label='label=com.docker.compose.project=networld-vpn'
echo 'Use direct SSH, not this VPN. Verify a VM snapshot or independent backup first.'
echo 'This removes NETWORLD VPN containers, named volumes (keys, users, certificates and Pi-hole data), and networks. Other Docker projects are untouched.'
docker ps -a --filter "$label"
docker volume ls --filter "$label"
docker network ls --filter "$label"
echo 'Se eliminarán definitivamente los volúmenes enumerados (claves, usuarios, certificados y DNS). Los archivos privados se retirarán; no son una copia de los volúmenes.'
read -rp 'Confirma eliminación definitiva / Confirm permanent deletion: REMOVE-NETWORLD-VPN: ' answer
[[ $answer == REMOVE-NETWORLD-VPN ]] || { echo 'Cancelled'; exit 1; }
for kind in timer socket; do
  units=$(systemctl list-unit-files --type="$kind" --no-legend --no-pager | awk '$1 ~ /^networld-vpn-/ {print $1}')
  while read -r unit rest; do
    [[ -n $unit ]] || continue
    systemctl disable --now "$unit"
  done <<< "$units"
done
units=$(systemctl list-units --type=service --plain --no-legend --no-pager | awk '$1 ~ /^networld-vpn-/ {print $1}')
while read -r unit rest; do
  [[ -n $unit ]] || continue
  systemctl stop "$unit"
done <<< "$units"
for kind in container volume network; do
  if [[ $kind == container ]]; then ids=$(docker container ls -aq --filter "$label"); else ids=$(docker "$kind" ls -q --filter "$label"); fi
  while read -r id; do
    [[ -n $id ]] || continue
    if [[ $kind == container ]]; then docker container rm -f "$id"; else docker "$kind" rm "$id"; fi
  done <<< "$ids"
done
retired=$(mktemp -d /root/networld-vpn-retired-XXXXXXXX)
install -d -m 0700 "$retired/systemd"
find /etc/systemd/system -maxdepth 1 -name 'networld-vpn-*' -exec mv -t "$retired/systemd" -- {} +
systemctl daemon-reload
cd /root
for dir in /opt/networld-vpn /var/lib/networld-vpn /etc/networld-vpn; do
  if [[ -e $dir || -L $dir ]]; then mv -- "$dir" "$retired/${dir//\//_}"; fi
done
printf 'Retired private files (NOT a volume backup): %s\n' "$retired"
for kind in container volume network; do
  if [[ $kind == container ]]; then ids=$(docker container ls -aq --filter "$label"); else ids=$(docker "$kind" ls -q --filter "$label"); fi
  [[ -z $ids ]] || { echo "Remaining NETWORLD VPN $kind resources; inspect before installing" >&2; exit 1; }
done
printf 'Desinstalación completada / Uninstallation complete.\n'
echo 'Docker, Trivy cache, external DNS/proxy/firewall and other services retained.'
