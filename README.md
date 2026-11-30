# NETWORLD VPN

<p align="center"><img src="panel/static/mark.png" alt="NETWORLD" width="96"></p>

[![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue)](LICENSE) [![Tests](https://github.com/networldcu/networld-vpn/actions/workflows/test.yml/badge.svg)](https://github.com/networldcu/networld-vpn/actions/workflows/test.yml) [![Security audit](https://github.com/networldcu/networld-vpn/actions/workflows/security.yml/badge.svg)](https://github.com/networldcu/networld-vpn/actions/workflows/security.yml) [![Releases](https://img.shields.io/github/v/release/networldcu/networld-vpn?include_prereleases)](https://github.com/networldcu/networld-vpn/releases)

Panel autohospedado, libre y de código abierto para administrar WireGuard, con especial atención a cuotas de transferencia y autoservicio. **0.7.0-beta.4 R4: kit DEV de consolidación; no apto para producción hasta completar validación.** No se requiere un servicio alojado de NETWORLD. Un servidor VPN por panel; IPv4; interfaz en español e inglés.

Self-hosted WireGuard administration with transfer quotas and a read-only peer portal. See [English quickstart](docs/ENGLISH.md). Beta source, not a production recommendation or a claim of independent security certification.

## Funcionalidades / Features

- Gestión de peers, suspensiones, vencimientos, QR y configuraciones WireGuard.
- Cuotas por subida, descarga o transferencia combinada; perfiles, renovaciones, bonificaciones, avisos y operaciones masivas.
- Portal de usuario de solo lectura con clave independiente y revocable.
- Estadísticas persistentes, dashboard centrado en cuotas y actualización dinámica.
- Administración con TOTP, auditoría, notificaciones y copias cifradas.
- Docker Compose, HTTPS con Caddy, CA local, certificado propio o proxy externo.
- Actualizaciones acumulativas, rollback desde respaldo y mantenimiento desde consola autorizada.

## Captura del panel

![Dashboard de NETWORLD VPN](docs/images/dashboard-beta5.png)

Captura de la beta.5 con datos de prueba, no de la beta actual. Se conserva su diseño general.

## Instalación rápida / Quickstart

Ubuntu 24.04 LTS validado por el administrador en la beta.7. Ubuntu 26.04 LTS y ARM64 son objetivos pendientes de validación real. Docker Compose v2, módulo WireGuard y acceso autorizado al host. Consultar los requisitos de red, certificados y seguridad antes de comenzar. Utilizar una VM aislada para esta beta.

Descargar un **release publicado** desde [Releases](https://github.com/networldcu/networld-vpn/releases), verificar su SHA-256 y procedencia. Leer el bootstrap antes de ejecutarlo. Para instalación limpia desde ZIP extraído, usar `sudo bash install.sh`; para instalación existente, `sudo bash upgrade.sh` desde el nuevo ZIP, solo si el manifiesto admite el origen. Nunca usar el instalador inicial para actualizar. El kit fuente de beta.3 construye imágenes locales y no constituye un release auditado. No usar imágenes candidate en producción.

## Documentación / Documentation

| Tema | Guía |
|---|---|
| Instalación y desinstalación | [INSTALACION.md](docs/INSTALACION.md) |
| HTTPS y Docker compartido | [HTTPS.md](docs/HTTPS.md) |
| Administración | [ADMINISTRACION.md](docs/ADMINISTRACION.md) |
| Cuotas y límites | [CUOTAS.md](docs/CUOTAS.md) |
| Portal de usuario | [PORTAL.md](docs/PORTAL.md) |
| Actualización y rollback | [ACTUALIZACION.md](docs/ACTUALIZACION.md) |
| Copias cifradas y restauración | [RESPALDOS.md](docs/RESPALDOS.md) |
| Mantenimiento | [MANTENIMIENTO.md](docs/MANTENIMIENTO.md) |
| Publicación y auditorías | [PUBLICAR-07.md](docs/PUBLICAR-07.md) |
| Pruebas de la beta | [REVISION-073.md](docs/REVISION-073.md) |
| English | [ENGLISH.md](docs/ENGLISH.md) |

## Seguridad / Security

Leer [SECURITY.md](SECURITY.md). La beta.7 fue validada funcionalmente por el administrador en dos entornos Ubuntu 24.04, uno compartido con RouterOS. La política temporal autoriza las 53 entradas exactas ya evaluadas para 0.6.0-beta.7 y las betas 0.7.0 hasta el 11/12/2026 UTC (fecha excluida); no se amplían paquetes, CVE ni vencimiento. Pi-hole no admite excepciones y se publica como imagen derivada auditada. Las RC y estables no las admiten. El flujo de publicación exige pip-audit y Trivy por digest y plataforma, además de inventarios SBOM. No se garantiza la ausencia de vulnerabilidades desconocidas; aún falta auditoría independiente. No enviar claves, tokens, QR ni datos de peers al reportar problemas.

Cuotas aproximadas por muestreo, no límites exactos ni sistema de facturación. IPv6, límites de velocidad, multiadministrador, multiserver y respaldos en caliente no están disponibles. Los controles de acceso a redes privadas corresponden al administrador.

[Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [GPL-3.0](LICENSE) · Creado por [NETWORLD](https://networldcu.com).

## Pi-hole y entrega de configuraciones

- Complemento opcional: [PIHOLE.md](docs/PIHOLE.md), con DNS por peer, administración local y auditoría independiente.
- Portal automático para peers nuevos, comentarios y QR personalizables. Las claves históricas no recuperables siguen funcionando.
- Estadísticas con refresco parcial cada 30 s.

## Novedades beta.3 (código de desarrollo)

Búsqueda, filtros, vista tabla/tarjetas, acciones masivas, enlaces de entrega de un uso, PSK y ACL IPv4, estadísticas individuales, dependencia asistida de Pi-hole y respaldos fríos del addon. Pendientes HTTPS privado de Pi-hole y cambio de contraseña desde web. Ver [REVISION-073.md](docs/REVISION-073.md).
