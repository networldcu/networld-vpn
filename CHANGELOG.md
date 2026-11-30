# 0.7.0-beta.4 R4 (DEV)

- Five separate client portal views with server-rendered pagination (20 records per page within the existing agent window), responsive layout and bilingual labels. Refresh preserves the selected view; logs remain stable until manual refresh.
- Pi-hole password form uses 12–128 allowed ASCII characters, matching validation, optional generation and visibility, and inline-page messages instead of a JSON error for invalid form values. Current admin password, CSRF and 2FA remain required.
- Host socket activation resolves or creates GID 10001, checks systemd status, socket mode and panel access before reporting success. No Docker socket access added.
- Direct R1/R2/R3 → R4 supported; backup engine and images unchanged apart from panel source.

# 0.7.0-beta.4 R3 (DEV)

- Correct SQLite online snapshot on read-only mounted volumes when WAL/SHM do not exist. Stopped panel uses a private copy; live agent/Pi-hole use SQLite read-only connections with filesystem access for WAL coordination and database owner identity. No immutable mode.
- Report volume/database on failure; keep real-container test enabled.
- Allow direct R1 or R2 to R3 revision upgrade; no changes to image dependencies or cold backup defaults.

# 0.7.0-beta.4 R2 (DEV)

- Optional experimental online encrypted backup: quiesce only the panel, snapshot SQLite via backup API, preserve file metadata and reject changing files. Cold mode remains the default.
- Optional retention by age in addition to count, after successful verified encryption.
- Optional host-only TLS leaf certificate monitoring and separate aggregate Pi-hole API sampling with verified TLS, fixed schema and no exported client data or credentials.
- Portal section navigation and mobile browser smoke test; bilingual new labels.
- R1 to R2 revision path; DEV-only real-container online core volume snapshot test added, not run locally.
- Legacy CA signer was discarded; automatic renewal, independent Pi-hole image upgrade and post-switch automatic data rollback remain pending.

# 0.7.0-beta.4 R1 (DEV)

- Distinct static IPs on the Pi-hole bridge, derived from existing configuration; no IPAM recreation or volume deletion.
- Start Pi-hole first in maintenance operations; normal Compose dependency is optional so DNS failure is not a mandatory startup dependency for the core.
- Read-only diagnostics without terminal stdin, bounded process-group cancellation, progress and quick status; retain exclusive maintenance lock in supervisor.
- Preserve existing public CA during upgrades; verify before atomic replacement; reject unexpected CA change.
- Explicit, verified recovery journal entry; no automatic destructive data rollback.
- DEV CI includes real Pi-hole stop/start regression (not executed locally).

# 0.7.0-beta.4 (DEV, initial)

- Strict post-upgrade checks and failure journal; recovery of previous image tags before deployment switch.
- SQL paging for static filters and bounded live-dashboard history cache.
- Cold encrypted backup includes Caddy-managed storage; optional independent backup verification.
- Pi-hole DNS alerts, maintenance status and CA expiry visibility.
- Portal renewal history and layout adjustments.
- DEV real-container smoke test definition and synthetic pagination benchmark.
- Full hot backup, unattended post-switch rollback, certificate renewal and independent Pi-hole upgrades remain pending.

## 0.7.0-beta.3 R2 (DEV)

- DNS privado de Pi-hole configurado y comprobado sin sustituir registros existentes.
- Primer peer administrativo opcional, CA pública descargable desde sesión autenticada y resumen de instalación.
- Migración R1 → R2 conservando datos, exportación CA derivada tras recuperación, instrucciones para instalación nueva DEV con digest publicado de beta.2 y auditoría estricta.
- Preguntas de instalación bilingües. Pruebas Docker reales pendientes.

# 0.7.0-beta.3 — desarrollo

- Dependencias asistidas, Pi-hole persistente en upgrade y copias frías, rotación de contraseña por consola.
- Listado tabla/tarjetas, filtros, iconos, acciones masivas, tema automático, tasas por peer y enlaces de entrega de un uso.
- PSK opcional y ACL IPv4 en el agente.
- Actions Docker actualizadas, SHA-256 TXT adicional, guía DEV/PROD.
- Pendientes: HTTPS privado de Pi-hole, rotación desde web y pruebas reales de red/migración.

## 0.7.0-beta.2 — revisión de seguridad R1 (sin nuevo tag)

- Pi-hole derivado de la imagen oficial fijada por digest; requiere libxml2 >= 2.13.9-r5 en Alpine 3.24.
- Auditorías obligatorias de los cuatro componentes, AMD64 y ARM64, por digest y SBOM.
- Excepciones Debian limitadas a las mismas 53 entradas, beta.7 y la serie 0.7.0-beta, hasta el vencimiento original; no aplican a Pi-hole, RC o estable.
- Activación del addon solo desde release auditado.

## 0.7.0-beta.2 (source candidate, not approved for publication)

- Optional Pi-hole 6 Docker addon, isolated bridge, gateway DNS forwarding TCP/UDP and loopback-only independent administration.
- Per-peer default/custom/Pi-hole selection, split-tunnel DNS route on export, additive migration.
- Automatic recoverable encrypted portal credentials for new peers, revocation retained; legacy hashes unchanged.
- Customizable configuration comments and QR, explicit copy of portal access.
- Statistics background refresh every 30 seconds and Peers refresh selector fix.
- Pi-hole strict independent dual-platform audit; no new core security exceptions.

## 0.7.0-beta.1

- Soporte de versiones RC en bootstrap, actualización e historial. Compatibilidad acumulativa hasta beta.7.
- Publicación: tres trabajos paralelos con caché por componente, reutilización de Caddy por digest condicionado al contexto, preflight manual y trabajo final reintentable. Seis auditorías finales y SBOM CycloneDX.
- Copiar comandos separados, notas de release escapadas, antigüedad del último respaldo correcto, documentación y plantillas de contribución.
- Sin cambios al motor de cuotas, portal, datos ni dependencias de ejecución. Se autoriza para esta beta el conjunto exacto de excepciones de 0.6.0-beta.7, sin prorrogar su vencimiento (11/12/2026 UTC). RC y estable mantienen bloqueo estricto. Pendiente de CI y validación real.

## 0.6.0-beta.7
- Security R5: remove pip and ensurepip after build-time dependency checks; retain patched setuptools and unchanged audit policy.
- Revisión R4: setuptools 84.2.1; imagen Caddy compilada desde el commit upstream #8368 (sin nuevas excepciones); publicación por digest de tres imágenes; CI pendiente.
- Revisión de seguridad R3: pip 26.3 en ambas imágenes; Caddy oficial 2.11.9-alpine en Compose, validación y auditorías preliminares y finales. Se conserva íntegra la política R2. CI pendiente.
- Segunda revisión de seguridad: excepciones HIGH estrictamente delimitadas para esta beta hasta el 11/12/2026 (UTC), auditoría de Caddy y de los digests finales de ambas arquitecturas, informe completo y auditoría retrospectiva opcional. Cualquier hallazgo no autorizado bloquea la publicación. No apta para producción; CI pendiente.
- Revisión de seguridad previa a publicación: actualización propuesta de FastAPI, Starlette, Python Multipart, Cryptography y Pillow; imágenes Python 3.12 sobre Debian 13 Trixie, actualización de paquetes APT y auditoría obligatoria antes del workflow de publicación. Pendiente de resultados de CI.
- Totales acumulados derivados transaccionalmente del histórico original; reconstrucción al iniciar y prueba de igualdad. Índices aditivos y consultas por peer acotadas.
- Paginación de peers, registros y estadísticas (50 filas); se mantienen exportaciones y agregados completos dentro de límites existentes.
- Centro de mantenimiento y exportación JSON administrativos de solo lectura; comprobaciones host de SQLite, permisos y coherencia, historial de actualizaciones completadas.
- Límite de 64 KiB para cuerpos POST, incluidas peticiones fragmentadas; auditoría CI separada de dependencias e imágenes.
- Validación SQLite de nuevas copias cifradas antes de publicar y rotar; mantiene copias frías y avisos existentes.
- Actualización acumulativa desde 0.4.0-beta.1, 0.5.0-beta.1 y 0.6.0-beta.1–6.

## 0.6.0-beta.6

- Actualización acumulativa declarada desde 0.4.0-beta.1, 0.5.0-beta.1 y 0.6.0-beta.1–5; copia fría validada, rollback al origen real, historial de actualización y compatibilidad publicada en notas.
- Bonos de cuota por período, renovación anticipada de calendario, selección masiva de perfiles y umbrales configurables.
- Nombre de servicio, mensaje y soporte del portal; actualización automática cada 15 s.
- Validación de archivos y SQLite antes de restaurar y copia de recuperación del estado previo. Sin auditoría integral ni prueba real de Docker en el entorno de desarrollo.

## 0.6.0-beta.5

- Official NETWORLD branding on admin, login and portal; transparent PNG and multi-resolution ICO; cache versioning and explicit Caddy static paths.
- Quota-first live dashboard with filtered cards, ranking by limiting quota, distribution, upcoming renewals and stale-state handling. Live traffic collapsed by default; expansion persists during refresh.
- Responsive spacing; quota page filters and visual warning/critical/exhausted levels; remaining quota highlighted in peer portal.
- Upgrade/rollback from 0.6.0-beta.4; no new quota mutation operations or database schema changes.

# 0.6.0-beta.2

## 0.6.0-beta.4

- Separate live WireGuard byte counters, sampled rates and lifetime usage; independent agent/history freshness and 12 rate samples. No page reload.
- Rich bilingual audit events with peer labels, actor, local time, category/severity/date filters, CSV and opt-in local retention. Agent quota events include recorded consumption.
- Read-only per-peer portal, independent 256-bit access keys shown once, hashed at rest, revocable server-side sessions, CSRF and global login throttling; no VPN keys used as credentials.
- Persistent observed handshakes (90 days), quota details and filtered usage history. Optional portal-only Caddy CIDRs; admin ACL unchanged.
- Additive migrations; 0.6.0-beta.3 upgrade and rollback. Namespace regression test. See docs/PORTAL.md and docs/REVISION-06.md.

## 0.6.0-beta.3
- Dashboard dinámico cada 5 s, sin recargar la página; pausa, estado y última consulta; endpoint autenticado.
- Favicon SVG con la marca del proyecto.
- Bootstrap sin visor obligatorio, con confirmación PROCEED; extracción por Python y sin dependencia unzip.
- Migración directa desde 0.6.0-beta.2 con configuración y datos existentes.

- Shared Docker preflight for published ports, host routes and Docker networks; conservative Compose-only installation on existing Docker.
- Alternate HTTPS port with Caddy local CA or administrator-provided PEM, optional admin IP/CIDR restriction, CA export and certificate monitoring.
- Automatic release publication after tests, Compose/Caddy checks, multi-platform build and asset verification. Beta tags remain pre-releases.
- Upgrade from 0.6.0-beta.1 preserving configuration and existing TLS mode. 42 Python tests passed locally; real Docker, TLS and rollback tests pending.

# 0.6.0-beta.1

- Oracle Mobile Authenticator como opción recomendada, guía bilingüe de TOTP y parámetros manuales.
- Espaciado de controles, alineación de acciones, ayuda integrada y protección del refresco al modificar filtros.
- Vinculación de la activación TOTP a la solicitud original, cabecera Permissions-Policy, migración desde 0.5.0-beta.1 y namespace oficial networldcu.
- 35 pruebas Python aprobadas; comprobación Chromium de Configuración y 2FA a 1366/390 px. Auditoría integral y pruebas Docker reales pendientes.

# 0.5.0-beta.1

- GitHub Actions: build and push panel and agent for AMD64/ARM64, package digest-pinned release ZIP, SHA-256 and bootstrap; draft prerelease for manual approval.
- Install/upgrade from published release without local rebuild; source kit still builds locally. Upgrade from 0.4.0-beta.1 and rollback preserve existing data.
- Bilingual authenticated Updates page; beta/stable selection, numeric version ordering, release validation and console-only upgrade. No Docker socket in panel.
- Publication, installation, upgrade and rollback guides. No actual publication, Docker integration or security audit in this development environment.

# 0.4.0-beta.1

- Perfil administrativo, usuario o correo, TOTP con QR, diez códigos de recuperación de un solo uso, sesiones en SQLite y revocación real.
- Zona horaria del anfitrión detectada durante instalación/actualización, lista IANA y refresco por consola.
- Vencimientos independientes y categorías/filtro de peers; perfiles de cuotas vinculados; muestreo aproximado de cinco segundos.
- Notificaciones por evento con preferencias y SMTP TLS opcional; diagnóstico y exportación de registros.
- Respaldo cifrado manual/programado por consola, descarga web de archivos cifrados; restauración por consola.
- Actualización y rollback desde 0.3.0-beta.1. 27 pruebas Python superadas; integración real pendiente. Sin límite duro de bytes, edición de red desde web ni ejecución privilegiada desde web.

# 0.3.0-beta.1

- Cuotas de subida, descarga y combinadas, renovación automática y manual, perfiles copiables e historial. Bloqueo por muestreo (no límite duro).
- Configuración de contraseña y zona horaria, revocación de sesiones.
- Estadísticas con filtro, total, CSV, eje y refresco.
- Actualización desde 0.2.0-beta.1 y rollback. 19 pruebas automatizadas; Docker real pendiente.

# NETWORLD VPN — Changelog

## 0.2.0-beta.1

- Persistent transfer ledger in agent SQLite: counter deltas, epoch resets, UTC buckets, import of available legacy counters, peer identity history through rotation/deletion.
- Redesigned bilingual dashboard, independent peer list, historical charts, period filters, resource and verified certificate views, light/dark themes, local refresh and provisional SVG branding.
- Upgrade from 0.1.0-beta.1 preserving environment, keys, database, proxy and volumes; cold backup and rollback scripts; local and DNS-path HTTPS diagnostics, panel healthcheck, installer version fix.
- Twelve local Python tests passed; Docker integration/upgrade, rollback, Ubuntu 26.04 and real TLS checks still pending. No quota enforcement; counters are sampled and not billing-grade.

## 0.1.0-beta.1

- Initial WireGuard agent, panel, Docker Compose, Caddy/external proxy, CRUD, encrypted peer keys, QR/config downloads, current counters and backup/restore.
- Validated by the administrator in an Ubuntu 24.04 lab with custom UDP port and NAT; not a stable release.

### 0.7.0-beta.3 R1 (laboratorio)
- Iconos de acciones compactos, símbolo de cuota propio, tema por icono, separación de filtros y controles de vista.
- HTTPS nativo privado opcional de Pi-hole con autorización de peers por clave pública y CA dedicada.
- Cambio de contraseña desde panel mediante broker local opcional, de operación única y sin Docker socket.
- Actualización explícita de beta.3 original a R1 y rollback de revisión. Pendiente de pruebas reales.
