# English quickstart

Beta source, not production-ready. Target hosts Ubuntu 24.04/26.04 LTS with WireGuard kernel support and Docker Engine + Compose v2. Use a dedicated disposable VM; review installer before running as root. Choose a non-overlapping RFC1918 IPv4 network, a valid public DNS name for the panel, and the endpoint. Public ACME mode requires reachable TCP 80/443 and valid DNS. Local CA or own PEM mode uses an alternate HTTPS port (8443 by default), no host 80/443 mapping, Compose >=2.24.4; WireGuard uses the selected UDP port. External proxy mode binds panel HTTP to host loopback, and requires a separately configured HTTPS proxy preserving Host. Keep the firewall enabled and review Docker port publication. Only manage networks you are authorized to administer.

```sh
unzip networld-vpn-0.7.0-beta.3.zip
cd networld-vpn-0.7.0-beta.3
sudo bash install.sh
cd /opt/networld-vpn
sudo bash scripts/verify.sh
```

Choose `en` for English. Set a password of at least 14 characters. Initial username is admin; configure your profile and optional TOTP in Settings. Check HTTPS certificate and login before testing. Peer configuration QR and files include private keys; protect them. Lifetime and historical transfer are recorded in persistent agent storage. Samples are assigned to UTC buckets; unsampled bytes can be lost after abrupt shutdown. IPv6 is not tunneled, and client AllowedIPs is not a server destination ACL. The agent NATs routed IPv4 traffic; restrict access to internal networks and metadata via environment firewall rules. Use only trusted peers in this beta. Suspend/delete actions can be pending on an agent failure; stop the stack if urgent revocation cannot be confirmed. See architecture and Spanish installation guide for details.

Maintenance from `/opt/networld-vpn`: `sudo docker compose ps`, `sudo docker compose run --rm --no-deps panel python app.py create-admin` (password reset), `sudo bash scripts/backup.sh /root/nwv-lab.tar.gz` (cold backup, contains secrets), `sudo bash scripts/restore.sh /root/nwv-lab.tar.gz` (overwrites data, same version/config only), `sudo docker compose down` (stop and preserve volumes). For existing deployments listed in upgrade-compatibility.json, extract the new kit and run `sudo bash upgrade.sh`; retain the printed backup path. It backs up code, exact old images and both data volumes, keeps the existing traffic database and .env and Caddy volumes. Use `sudo bash /opt/networld-vpn/scripts/rollback.sh /root/networld-vpn-upgrade-YYYYMMDDTHHMMSSZ` with the actual printed path to revert (new changes will be lost; a separate recovery copy is saved). RC Docker upgrade and rollback still need testing; take a VM snapshot. Do not delete volumes without verified backup. GitHub bootstrap works only after a release is published.

Cuotas y limitaciones / Quota limitations: [CUOTAS.md](CUOTAS.md).

## Publishing and updates

For the existing repository, see [PUBLICAR-07.md](PUBLICAR-07.md). Before tagging, run Tests, Security audit and the full manual preflight (empty release_tag). This beta accepts only the exact previously reviewed beta.7 exceptions until 2026-12-11 UTC (exclusive). RC and stable releases do not accept them. The three multi-architecture images must pass fresh audits and SBOM generation; public registry access and packaging are checked. Only then authorize a prerelease by pushing the annotated tag. Published packages pin image digests. The source kit builds locally and is not an audited release. Older bootstraps do not accept the rc suffix: download the new version-specific bootstrap after publication and review it before using it. Update discovery includes beta, rc and stable, or stable-only. No privileged commands are executed by the web panel. Real RC integration, ARM64, Ubuntu 26.04 and independent security audit are pending.

For local TLS, export only the public root certificate using `sudo bash /opt/networld-vpn/scripts/export-ca.sh`; verify its SHA-256 fingerprint independently before trusting it on authorized administration devices. Never disable certificate checks or distribute the CA private key. See [HTTPS.md](HTTPS.md). Custom PEM certificates require administrator renewal.

## Maintenance in beta.7
Run `sudo bash /opt/networld-vpn/scripts/maintenance.sh check` on the host. The admin-only Maintenance page reads sanitized reports; no Docker socket or private paths are exported. Lifetime totals are rebuilt from hourly history at agent startup and maintained atomically. No transfer history deletion. Peers, audit and statistics display 50 rows per page; exports retain existing limits. Security audit workflow produces separate pip-audit/Trivy reports; review before tagging, the RC release also enforces the final image gates. Backups remain cold and encrypted bundles are checked before publishing.

### Optional Pi-hole addon

See [PIHOLE.md](PIHOLE.md) for Spanish and English instructions. New peers receive a separate portal key automatically, encrypted at rest; old hashed keys remain valid and must be explicitly rotated to export them. Configuration comments can be disabled independently for QR. Treat exports as secrets. Statistics refresh every 30 seconds without full page reload.

R2 first-run setup: once the official release exists, review and run `sudo bash networld-vpn-0.7.0-beta.3.bootstrap.sh 0.7.0-beta.3 install`. Choose optional Pi-hole, private HTTPS, the first administrative peer (only if the list is empty), and password-only panel control. The installer adds and verifies the private DNS record and exports the public CA. Download the peer and CA from the authenticated panel; independently verify the CA fingerprint and import it into the trusted store on your administrative device. No SSH forwarding normally needed. A DEV-only lab install may reuse the published beta.2 Pi-hole manifest copied as `dev-pihole-release.json` from the verified beta.2 ZIP, with fresh strict scans; production manifests take precedence. See INSTALACION.md for details. R1 upgrades use `upgrade.sh --revision`; `pihole.sh setup` completes DNS/CA without changing the existing certificate or permissions. Four images and eight architecture audits remain required for distribution. Not live-tested in this environment.
