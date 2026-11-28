#!/usr/bin/env bash
set -Eeuo pipefail
if docker compose version >/dev/null 2>&1; then exit 0; fi
if dpkg-query -W -f='${Status}' docker.io 2>/dev/null | grep -q 'install ok installed'; then
  pkg=docker-compose-v2
elif dpkg-query -W -f='${Status}' docker-ce 2>/dev/null | grep -q 'install ok installed'; then
  pkg=docker-compose-plugin
else
  echo 'Unknown Docker installation. Install compatible Compose V2 manually; engine unchanged.'; exit 1
fi
read -rp "¿Instalar solo $pkg? / Install only $pkg using existing APT sources? [y/N]: " ans
[[ $ans == [yYsS] ]] || exit 1
apt-get update
plan=$(LC_ALL=C apt-get -s install "$pkg")
printf '%s\n' "$plan"
# Conservative: only the requested new package is allowed, no upgrades/removals/dependencies.
printf '%s\n' "$plan" | grep -Eq '^0 upgraded, 1 newly installed, 0 to remove'
[[ $(printf '%s\n' "$plan" | awk '/^Inst / {print $2}') == "$pkg" ]] || exit 1
apt-get install --no-remove -y "$pkg"
docker compose version
