#!/usr/bin/env bash
set -Eeuo pipefail
[[ $EUID == 0 ]] || exit 1
apt_new() {
  local pkg=$1 plan
  apt-get update
  plan=$(LC_ALL=C apt-get -s install "$pkg")
  printf '%s\n' "$plan"
  grep -Eq '^0 upgraded, [1-9][0-9]* newly installed, 0 to remove' <<< "$plan" || { echo 'APT plan is not additive; stop / APT requiere revisión'; return 1; }
  apt-get install --no-remove -y "$pkg"
}
if ! docker buildx version >/dev/null 2>&1; then
  if dpkg-query -W -f='${Status}' docker.io 2>/dev/null | grep -q 'install ok installed'; then pkg=docker-buildx
  elif dpkg-query -W -f='${Status}' docker-ce 2>/dev/null | grep -q 'install ok installed'; then pkg=docker-buildx-plugin
  else echo 'Unknown Docker origin / Origen desconocido de Docker'; exit 1; fi
  read -rp "Install / Instalar $pkg? [y/N]: " ans; [[ $ans == [yYsS] ]] || exit 1
  apt_new "$pkg"
fi
docker buildx version >/dev/null
docker buildx imagetools inspect --help >/dev/null
if ! command -v trivy >/dev/null; then
  read -rp 'Install Trivy via signed official APT repo / Instalar Trivy por APT oficial firmado? [y/N]: ' ans
  [[ $ans == [yYsS] ]] || exit 1
  command -v gpg >/dev/null && command -v curl >/dev/null || { echo 'Missing curl or gpg'; exit 1; }
  # Do not replace existing repositories or keys. Prefer the configured source.
  apt-get update
  if ! apt-cache show trivy >/dev/null 2>&1; then
    if grep -Rqs 'aquasecurity.github.io/trivy-repo' /etc/apt/sources.list /etc/apt/sources.list.d/ 2>/dev/null; then echo 'Existing Trivy repository needs review'; exit 1; fi
    [[ ! -e /etc/apt/keyrings/nwv-trivy.gpg && ! -e /etc/apt/sources.list.d/nwv-trivy.list ]] || exit 1
    tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
    curl --proto '=https' --proto-redir '=https' -fsSL https://aquasecurity.github.io/trivy-repo/deb/public.key -o "$tmp/key"
    gpg --batch --dearmor -o "$tmp/key.gpg" "$tmp/key"
    install -d -m 0755 /etc/apt/keyrings
    install -m 0644 "$tmp/key.gpg" /etc/apt/keyrings/nwv-trivy.gpg
    printf '%s\n' 'deb [signed-by=/etc/apt/keyrings/nwv-trivy.gpg] https://aquasecurity.github.io/trivy-repo/deb generic main' > /etc/apt/sources.list.d/nwv-trivy.list
  fi
  apt_new trivy
fi
trivy --version
