# NETWORLD VPN — installation

Self-hosted WireGuard management. Source version: 0.7.0-beta.15 R1 (beta). Ubuntu 24.04 LTS recommended; installer also accepts 26.04 LTS. Requires administrative SSH, Internet access, a reachable domain/endpoint and suitable UDP and HTTPS ports. No Docker preinstallation is required. If Docker is absent, the installer asks whether to install Engine, Compose, Buildx and required dependencies automatically; declining cancels installation. Existing Docker installations are preserved. Pi-hole additionally requires Docker >=28, Compose >=2.33.1. Both Pi-hole architectures are audited in GitHub Actions before release; the installer pulls the official pinned digest and checks minimum package versions locally. No vulnerability scanner is installed or run on the host.

If `curl` is missing, install it first with `sudo apt-get update && sudo apt-get install -y curl` (omit sudo if already root).

```bash
curl -q -fsSLo networld-vpn-install.sh --proto '=https' --proto-redir '=https' https://github.com/networldcu/networld-vpn/releases/download/v0.7.0-beta.15/networld-vpn-0.7.0-beta.15.bootstrap.sh && bash networld-vpn-install.sh 0.7.0-beta.15 install
```

The bootstrap prepares missing verification dependencies and automatically verifies the pinned signing key, signature and hashes. Quick installation initially trusts the official GitHub HTTPS download. [Optional independent pre-execution authentication](FIRMAS.md).

Enter your own domain, WireGuard endpoint, IPv4 subnet, UDP port and language. Choose whether to enable Pi-hole. Public Caddy ACME is the default if both TCP 80 and 443 are available. If either is occupied, select manual DNS-01 (TXT, alternate HTTPS port) or the private CA. Advanced `custom` and `external` modes are still accessible by explicitly typing their names. Manual DNS-01 requests a contact email and agreement, installs APT Certbot and dnsutils if missing, and displays the public TXT record. Follow the prompt to verify DNS; the previous certificate is retained on failure. Renewal needs a new manual TXT when required by the CA. The host-only certificate control can be enabled on an existing private-CA deployment with `sudo bash /opt/networld-vpn/scripts/certificates.sh enable`, then use VPN server → Let’s Encrypt or `sudo bash /opt/networld-vpn/scripts/certificates.sh issue`. Disable the control before upgrade/rollback with `sudo bash /opt/networld-vpn/scripts/certificates.sh disable`. Confirm `INSTALL` and enter a strong administrator password (minimum 14 characters). Follow the optional Pi-hole prompts and confirmations. No GitHub account or registry token is required.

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

### Network isolation and recoverable HTTPS

Peer IPv4 egress is public Internet only. Private/special destinations, cloud link-local metadata and discovered host/Docker/endpoint addresses are blocked before the public egress rule. ACLs can restrict but cannot override the block. Pi-hole DNS and authorized private HTTPS remain explicit exceptions. See [network isolation](AISLAMIENTO.md) for host inventory limitations and refresh instructions. Full IPv4 tunnel exports now add ::/0 by default, with explicit opt-out; this is not native IPv6 service. Reimport and test each client. Split tunnels do not protect IPv6 outside the tunnel. See IPV6.md and PORTAL.md.

If automatic public TLS cannot be confirmed, choose `RETRY`, `LOCAL`, `TXT` or `PAUSE`. A valid loopback TLS connection with a failed normal DNS route is a connectivity warning; choose `KEEP` or `CHANGE`. The private Pi-hole HTTPS/DNS step can be retried, skipped (DNS and SSH administration retained), or paused.
