# English quickstart

Lab beta, not production-ready. Target hosts Ubuntu 24.04/26.04 LTS with WireGuard kernel support and Docker Engine + Compose v2. Use a dedicated disposable VM; review installer before running as root. Choose a non-overlapping RFC1918 IPv4 network, a valid public DNS name for the panel, and the endpoint. Public ACME mode requires reachable TCP 80/443 and valid DNS. Local CA or own PEM mode uses an alternate HTTPS port (8443 by default), no host 80/443 mapping, Compose >=2.24.4; WireGuard uses the selected UDP port. External proxy mode binds panel HTTP to host loopback, and requires a separately configured HTTPS proxy preserving Host. Keep the firewall enabled and review Docker port publication. Only manage networks you are authorized to administer.

```sh
unzip networld-vpn-0.6.0-beta.7.zip
cd networld-vpn-0.6.0-beta.7
sudo bash install.sh
cd /opt/networld-vpn
sudo bash scripts/verify.sh
```

Choose `en` for English. Set a password of at least 14 characters. Initial username is admin; configure your profile and optional TOTP in Settings. Check HTTPS certificate and login before testing. Peer configuration QR and files include private keys; protect them. Lifetime and historical transfer are recorded in persistent agent storage. Samples are assigned to UTC buckets; unsampled bytes can be lost after abrupt shutdown. IPv6 is not tunneled, and client AllowedIPs is not a server destination ACL. The agent NATs routed IPv4 traffic; restrict access to internal networks and metadata via environment firewall rules. Use only trusted peers in this beta. Suspend/delete actions can be pending on an agent failure; stop the stack if urgent revocation cannot be confirmed. See architecture and Spanish installation guide for details.

Maintenance from `/opt/networld-vpn`: `sudo docker compose ps`, `sudo docker compose run --rm --no-deps panel python app.py create-admin` (password reset), `sudo bash scripts/backup.sh /root/nwv-lab.tar.gz` (cold backup, contains secrets), `sudo bash scripts/restore.sh /root/nwv-lab.tar.gz` (overwrites data, same version/config only), `sudo docker compose down` (stop and preserve volumes). For existing deployments listed in upgrade-compatibility.json, extract the new kit and run `sudo bash upgrade.sh`; retain the printed backup path. It backs up code, exact old images and both data volumes, keeps the existing traffic database and .env and Caddy volumes. Use `sudo bash /opt/networld-vpn/scripts/rollback.sh /root/networld-vpn-upgrade-YYYYMMDDTHHMMSSZ` with the actual printed path to revert (new changes will be lost; a separate recovery copy is saved). Real Docker upgrade and rollback still need testing; take a VM snapshot. Do not delete volumes without verified backup. GitHub bootstrap works only after a release is published.

Cuotas y limitaciones / Quota limitations: [CUOTAS.md](CUOTAS.md).

## Publishing and updates

Create the public repository `networldcu/networld-vpn` (empty, no initial files). Push the clean extracted source kit to main, check CI, then push annotated tag `v0.6.0-beta.7`. The release workflow builds amd64 and arm64 images, pushes to GHCR, pins index digests in the ZIP and publishes a pre-release automatically after tests, archive verification and public registry access checks. Set both package visibilities to Public before tagging. Test installation and rollback in a lab after publication. See [GITHUB.md](GITHUB.md). Source kit builds locally, published kit pulls digest references. After publication, download and review the release bootstrap asset, then run `sudo bash networld-vpn-bootstrap.sh 0.6.0-beta.7 install` or `upgrade` for the supported origins in upgrade-compatibility.json. Updates page checks public releases only; install is console-only. No auto-update, independent signatures or real multi-architecture integration validation yet.

For local TLS, export only the public root certificate using `sudo bash /opt/networld-vpn/scripts/export-ca.sh`; verify its SHA-256 fingerprint independently before trusting it on authorized administration devices. Never disable certificate checks or distribute the CA private key. See [HTTPS.md](HTTPS.md). Custom PEM certificates require administrator renewal.

## Maintenance in beta.7
Run `sudo bash /opt/networld-vpn/scripts/maintenance.sh check` on the host. The admin-only Maintenance page reads sanitized reports; no Docker socket or private paths are exported. Lifetime totals are rebuilt from hourly history at agent startup and maintained atomically. No transfer history deletion. Peers, audit and statistics display 50 rows per page; exports retain existing limits. Security audit workflow produces separate pip-audit/Trivy reports; review before tagging, not a release gate. Backups remain cold and encrypted bundles are checked before publishing.
