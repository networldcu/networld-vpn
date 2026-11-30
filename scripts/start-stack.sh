#!/usr/bin/env bash
# Run from deployment directory. Never remove networks or volumes.
set -Eeuo pipefail
if grep -q '^COMPOSE_FILE=.*:compose\.pihole\.yml$' .env; then
  echo 'Starting Pi-hole before core services...'
  docker compose up -d --no-deps --no-build --pull never --wait --wait-timeout 120 pihole 8>&-
fi
# Keep the first Pi-hole container intact if caller requested forced recreation.
args=(); force=0
for arg in "$@"; do
  if [[ $arg == --force-recreate ]]; then force=1; else args+=("$arg"); fi
done
if ((force)); then
  for svc in agent panel; do docker compose up -d --no-deps --force-recreate "${args[@]}" "$svc" 8>&-; done
  if docker compose config --services 8>&- | grep -qx caddy; then
    docker compose up -d --no-deps --force-recreate "${args[@]}" caddy 8>&-
  fi
fi
docker compose up -d "${args[@]}" 8>&-
