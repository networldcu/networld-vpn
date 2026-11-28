# NETWORLD VPN · 0.6.0-beta.7

Self-hosted, free and open-source WireGuard administration. Un servidor por panel; interfaz en español e inglés. GPL-3.0-only.

**Beta de laboratorio / Lab beta:** Ubuntu 24.04 y 26.04 LTS son los objetivos de compatibilidad; las versiones 0.1 y 0.2 fueron validadas por el administrador en su laboratorio Ubuntu 24.04; las versiones 0.3 y 0.4 se consideran en pruebas; esta actualización todavía no se ha probado en Docker real. No utilizar para producción ni para información crítica. IPv4 únicamente. Historial persistente incluido; cuotas por muestreo (no límites duros) incluidas.

## Instalación / Installation

Descarga el kit completo, descomprímelo en un Ubuntu de laboratorio y revisa `install.sh` antes de ejecutarlo como administrador. El script solicita dominio, endpoint, red, DNS, idioma y proxy; crea `/opt/networld-vpn`, descarga imágenes por digest si el kit tiene manifiesto de release, o las construye localmente, y solicita la contraseña de administración. No instala clientes ni modifica sus ajustes. Para Docker ya instalado utiliza la instalación existente.

```sh
unzip networld-vpn-0.6.0-beta.7.zip
cd networld-vpn-0.6.0-beta.7
sudo bash install.sh
```

Read [installation and maintenance (ES)](docs/INSTALACION.md), [English quickstart](docs/ENGLISH.md), [architecture](docs/ARQUITECTURA.md), [release notes](CHANGELOG.md), [security](SECURITY.md) and [test plan](docs/PRUEBAS.md).

Official repository: `https://github.com/networldcu/networld-vpn`. `bootstrap.sh` requires a published tag and matching release assets. No hosted dependency on NETWORLD; the link in the footer is attribution only. Build uses public base images and package repositories. No CDN in the panel.

## Features in this beta

Admin authentication, peer create/edit/suspend/reactivate/delete/key rotation, QR and configuration downloads, client-side split/full IPv4 routes, persistent transfer accounting, historical charts, resource and certificate views, light/dark themes, audit log, encrypted peer private keys, Docker Compose with Caddy or external host HTTPS proxy. Backup/restore utilities. Sample-based quotas and reusable profiles; administrator password change, time zone, CSV and peer filter. No IPv6, PresharedKey, speed limits, multi-admin or multi-server support yet.

## Actualización / Upgrade

For an existing deployment listed in `upgrade-compatibility.json`, use `sudo bash upgrade.sh` from the extracted new kit, not `install.sh`. Read [the full upgrade and rollback guide](docs/ACTUALIZACION.md). This beta records WireGuard bytes in UTC hour buckets; historical data is preserved. Abrupt shutdown can lose unsampled traffic.

See [quota behavior and limitations](docs/CUOTAS.md).

## 0.4 administrative features

Username/email + password, TOTP with hashed single-use recovery codes, revocable sessions, host zone detection and IANA selector, peer expiry and categories, dynamically linked quota profiles, 5-second approximate sampling, filtered audit export, diagnostics, notifications with optional SMTP, encrypted cold backup downloads. Backup creation/scheduling/restore remain console-only. The server network parameters remain read-only. See [update guide](docs/ACTUALIZACION.md), [encrypted backups](docs/RESPALDOS.md), and [quota limits](docs/CUOTAS.md). 27 automated Python tests passed; no real Docker integration, real SMTP delivery or actual host backup/restore test was performed in the development environment.

## 0.5 distribution / Distribución

[Publicación en GitHub y GHCR](docs/GITHUB.md) · [Upgrade/rollback](docs/ACTUALIZACION.md). Public release workflow builds AMD64/ARM64 images and publishes a release automatically after validation. Local source ZIP builds locally; the published ZIP pins images by digest. Updates page discovers public beta/stable releases, with explicit console-only install. This beta has not yet been published; real Docker integration and ARM64 runtime validation remain pending.

## 0.6 beta

[Review and limitations](docs/REVISION-06.md) · [Publish into the existing repository](docs/PUBLICAR-06.md) · [Cumulative upgrade](docs/ACTUALIZACION.md).

## 0.6.0-beta.2 — HTTPS and shared Docker

Four HTTPS modes: public ACME, local CA on an alternate port, administrator-provided PEM certificates, or external proxy. Read [HTTPS and shared Docker](docs/HTTPS.md). Read-only port and network preflight, independent Compose installation for supported package sources, and optional admin IP/CIDR restrictions in integrated Caddy. Existing installations retain their HTTPS mode on upgrade. 42 Python tests passed locally; real Compose/Caddy validation is required in CI.

## 0.6.0-beta.3 — Live dashboard

Dashboard data refreshes every five seconds without reloading the page, with pause and connection status. The bootstrap verifies the archive and asks directly for PROCEED; no pager or unzip dependency. Favicon uses the existing project mark. Peer list and statistics retain their 30-second refresh.

## 0.6.0-beta.4 — Telemetry, audit and peer portal

Independent agent rate samples, unrounded current counters, persistent handshake observations, improved audit filters and CSV, and a read-only peer portal using revocable independent high-entropy keys. Portal disabled per peer by default; admin ACL preserved. [Portal guide](docs/PORTAL.md) · [Upgrade and rollback](docs/ACTUALIZACION.md) · [Review](docs/REVISION-06.md). Real Docker/WireGuard validation and security review remain pending.

## 0.6.0-beta.5 — Quota-first dashboard and official branding

Official NETWORLD mark supplied by the project owner, versioned PNG and multi-size ICO; dashboard quota counts, highest utilization, distribution and renewals, read-only snapshot, clickable filters and secondary collapsible live traffic. Portal highlights remaining quota and warnings. Enforcement, renewal, database schema, authentication, and portal session isolation unchanged. Warning at 80%, critical at 90% (presentation), exhausted at 100% or agent blocked. For simultaneous limits the largest utilization is shown; no summation of overlapping quotas. [Upgrade](docs/ACTUALIZACION.md) · [Review](docs/REVISION-06.md).

## 0.6.0-beta.6 — Cumulative upgrades and quota administration

Direct additive schema upgrade from 0.4.0-beta.1, 0.5.0-beta.1 and 0.6.0-beta.1–5; source/target manifest, pre-upgrade validated cold backup, exact-origin rollback and compatibility metadata in release notes. Configurable warning/critical thresholds, temporary direction-specific quota bonuses, early calendar-period renewal and bulk profile assignment; portal service name, support link, message and 15-second refresh. The original quota enforcement remains sample-based. Cold restores validate archives and SQLite integrity and save the current data before replacing it. See [upgrade](docs/ACTUALIZACION.md), [quotas](docs/CUOTAS.md), [portal](docs/PORTAL.md), [review](docs/REVISION-06.md). Real Docker migration and rollback require lab validation.

## 0.6.0-beta.7 — Maintenance, bounded requests and database performance

See [maintenance](docs/MANTENIMIENTO.md), [review and benchmark](docs/REVISION-067.md), [upgrade and rollback](docs/ACTUALIZACION.md). Security scans are independent reports; review before tagging. No deletion of transfer history or hot backups. The web panel never executes Docker.

### Security review (beta.7 R2)
The release gate preserves scanner reports and evaluates exact, temporary beta-only exceptions. Read [the risk review](docs/REVISION-SEGURIDAD-067-R3.md) before tagging. The release archive pins Caddy as well as the two application images; do not deploy unapproved candidate tags. A clean gate is not a claim of zero vulnerabilities.

R4: Caddy se construye desde un commit upstream corregido y se distribuye por digest en GHCR; véase [revisión de seguridad R4](docs/REVISION-SEGURIDAD-067-R4.md).
