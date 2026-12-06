#!/usr/bin/env bash
# Run from the reviewed kit/staged deployment. Release assets pin the manifest-list digests.
set -Eeuo pipefail
umask 077
[[ -f VERSION && -f .env ]] || exit 1
if [[ -f release-images.json ]]; then
  images=$(python3 - <<'PY'
import json,re,pathlib,sys
v=pathlib.Path('VERSION').read_text().strip()
m=json.loads(pathlib.Path('release-images.json').read_text())
if m.get('version')!=v or m.get('repository')!='networldcu/networld-vpn': sys.exit('Release manifest mismatch')
for svc in ('agent','panel','caddy'):
    ref=m['images'][svc]
    if not re.fullmatch(r'ghcr\.io/networldcu/networld-vpn-'+svc+r'@sha256:[0-9a-f]{64}',ref): sys.exit('Invalid image reference')
    print(ref)
PY
)
  mapfile -t refs <<< "$images"
  [[ ${#refs[@]} == 3 ]] || exit 1
  for ref in "${refs[@]}"; do docker pull "$ref"; done
  sed -i '/^NWV_AGENT_IMAGE=/d; /^NWV_PANEL_IMAGE=/d; /^NWV_CADDY_IMAGE=/d' .env
  printf 'NWV_AGENT_IMAGE=%s\nNWV_PANEL_IMAGE=%s\nNWV_CADDY_IMAGE=%s\n' "${refs[0]}" "${refs[1]}" "${refs[2]}" >> .env
  echo 'Using prebuilt GHCR images pinned by digest.'
else
  [[ ${NWV_RELEASE_REQUIRED:-0} != 1 ]] || { echo 'Published release manifest missing'; exit 1; }
  echo 'Source kit: building locally; no GHCR manifest present.'
  sed -i '/^NWV_AGENT_IMAGE=/d; /^NWV_PANEL_IMAGE=/d; /^NWV_CADDY_IMAGE=/d' .env
  docker compose build --pull --no-cache
fi
