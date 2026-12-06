# NETWORLD VPN — installation

Self-hosted WireGuard management. Public release: 0.7.0-beta.7 R1 (beta). Ubuntu 24.04 LTS recommended; installer also accepts 26.04 LTS. Requires administrative SSH, Internet access, a reachable domain/endpoint and suitable UDP and HTTPS ports. No Docker preinstallation is required. If Docker is absent, the installer asks whether to install Engine, Compose, Buildx and required dependencies automatically; declining cancels installation. Existing Docker installations are preserved. Pi-hole additionally requires Docker >=28, Compose >=2.33.1, Buildx and Trivy.

If `curl` is missing, install it first with `sudo apt-get update && sudo apt-get install -y curl`.

```bash
curl -fL https://github.com/networldcu/networld-vpn/releases/download/v0.7.0-beta.7/networld-vpn-0.7.0-beta.7.bootstrap.sh -o networld-vpn-install.sh &&
sudo bash networld-vpn-install.sh 0.7.0-beta.7 install
```

Review the release and type `PROCEED`. Enter your own domain, WireGuard endpoint, IPv4 subnet, UDP port and language. Choose whether to enable Pi-hole. Select public Caddy HTTPS if ports 80/443 are available, or the appropriate private CA, custom PEM or existing proxy mode. Confirm `INSTALL` and enter a strong administrator password (minimum 14 characters). Follow the optional Pi-hole prompts and confirmations. No GitHub account or registry token is required.

Open the HTTPS URL printed at the end. For a private CA, verify its fingerprint independently before trusting it. Sign in as `admin`, enable TOTP, create a peer and test WireGuard and DNS from a client.

```bash
sudo -i
cd /opt/networld-vpn
cat VERSION REVISION
docker compose ps
bash scripts/verify.sh --strict
bash scripts/maintenance.sh check
```

If the installer explicitly reports a pending installation, fix the underlying error then run `sudo bash /opt/networld-vpn/install.sh --resume`. For existing deployments, follow [upgrade instructions](ACTUALIZACION.md); do not reinstall over existing data. To remove the application and its volumes, use direct SSH, verify a separate backup and run `sudo bash /opt/networld-vpn/scripts/uninstall.sh`, confirming `REMOVE-NETWORLD-VPN`.

[Spanish full guide](INSTALACION.md) · [HTTPS](HTTPS.md) · [Pi-hole](PIHOLE.md) · [Backups](RESPALDOS.md) · [Security](../SECURITY.md). Beta software; quotas are sampled, not hard byte caps.
