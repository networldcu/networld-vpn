#!/usr/bin/env bash
# Called after the installer has obtained explicit authorization.
set -Eeuo pipefail
[[ $EUID == 0 ]] || exit 1
. /etc/os-release
[[ ${ID:-} == ubuntu && ( ${VERSION_ID:-} == 24.04 || ${VERSION_ID:-} == 26.04 ) ]] || { echo 'Unsupported Ubuntu version'; exit 1; }
if command -v docker >/dev/null; then
  echo 'Docker already present; refusing replacement / Docker existente: no se reemplaza.'; exit 1
fi
arch=$(dpkg --print-architecture)
[[ $arch == amd64 || $arch == arm64 ]] || { echo 'Unsupported architecture'; exit 1; }
suite=${UBUNTU_CODENAME:-${VERSION_CODENAME:-}}
[[ $suite == noble || $suite == resolute ]] || { echo 'Unknown Ubuntu codename'; exit 1; }
# Do not remove or replace container engines or runtimes already on the host.
for pkg in docker.io docker-compose docker-compose-v2 docker-doc docker-buildx podman-docker containerd runc; do
  if [[ $(dpkg-query -W -f='${Status}' "$pkg" 2>/dev/null || true) == 'install ok installed' ]]; then
    echo "Conflicting package / Paquete incompatible: $pkg. No se eliminará / will not be removed." >&2; exit 1
  fi
done
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install --no-remove -y ca-certificates curl
# Respect existing APT configuration. Never overwrite an existing source or key.
if ! grep -Rsq 'https://download.docker.com/linux/ubuntu' /etc/apt/sources.list /etc/apt/sources.list.d/ 2>/dev/null; then
  [[ ! -e /etc/apt/sources.list.d/docker.sources && ! -L /etc/apt/sources.list.d/docker.sources ]] || { echo 'Existing Docker source needs review'; exit 1; }
  install -d -m 0755 /etc/apt/keyrings
  if [[ ! -e /etc/apt/keyrings/docker.asc && ! -L /etc/apt/keyrings/docker.asc ]]; then
    tmp=$(mktemp); trap 'rm -f -- "$tmp"' EXIT
    curl --proto '=https' --proto-redir '=https' --fail --silent --show-error --location --connect-timeout 15 --max-time 120 https://download.docker.com/linux/ubuntu/gpg -o "$tmp"
    gpg --batch --show-keys "$tmp" >/dev/null 2>&1 || { echo 'Invalid Docker repository key'; exit 1; }
    install -m 0644 "$tmp" /etc/apt/keyrings/docker.asc
  fi
  printf 'Types: deb\nURIs: https://download.docker.com/linux/ubuntu\nSuites: %s\nComponents: stable\nArchitectures: %s\nSigned-By: /etc/apt/keyrings/docker.asc\n' "$suite" "$arch" > /etc/apt/sources.list.d/docker.sources
fi
apt-get update
pkgs=(docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin)
plan=$(LC_ALL=C apt-get -s install "${pkgs[@]}")
printf '%s\n' "$plan"
grep -Eq '^[0-9]+ upgraded, [0-9]+ newly installed, 0 to remove' <<< "$plan" || { echo 'APT plan requires removals or review'; exit 1; }
apt-get install --no-remove -y "${pkgs[@]}"
systemctl enable --now docker.service
docker info >/dev/null
docker compose version
docker buildx version
echo 'Docker instalado y operativo / Docker installed and running.'
