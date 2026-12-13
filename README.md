# NETWORLD VPN

<p align="center"><img src="panel/static/mark.png" alt="NETWORLD" width="96"></p>

[![GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue)](LICENSE) [![Releases](https://img.shields.io/github/v/release/networldcu/networld-vpn?include_prereleases)](https://github.com/networldcu/networld-vpn/releases) [![Tests](https://github.com/networldcu/networld-vpn/actions/workflows/test.yml/badge.svg)](https://github.com/networldcu/networld-vpn/actions/workflows/test.yml)

Panel libre y autohospedado para administrar WireGuard. Instálalo en tu propio servidor, sin suscripciones ni servicios externos de NETWORLD. Interfaz en español e inglés.

## Instalación rápida

**Versión pública: 0.7.0-beta.13 · R1 (beta).** Ubuntu 24.04 LTS recomendado; el instalador también admite 26.04 LTS. Necesitas acceso administrativo, conexión a Internet, un dominio apuntando al servidor y el puerto UDP de WireGuard accesible. Si ya tienes NETWORLD VPN, consulta [Actualización](docs/ACTUALIZACION.md) en vez de reinstalar.

```bash
curl -fL https://github.com/networldcu/networld-vpn/releases/download/v0.7.0-beta.13/networld-vpn-0.7.0-beta.13.bootstrap.sh -o networld-vpn-install.sh &&
sudo bash networld-vpn-install.sh 0.7.0-beta.13 install
```

Confirma `PROCEED` y completa el asistente. Si Docker no está instalado, responde `s` para instalarlo automáticamente junto con Compose, Buildx y las dependencias; `n` cancela. Si ya existe, se conserva. En un Ubuntu sin `curl`, instálalo primero con `sudo apt-get update && sudo apt-get install -y curl`. Puedes revisar el script antes de ejecutarlo si lo deseas. El instalador verifica el ZIP y descarga las imágenes oficiales por digest. No se requiere cuenta de GitHub ni token. Al finalizar, abre la URL HTTPS que muestra la consola.

[Guía paso a paso](docs/INSTALACION.md) · [English installation](docs/ENGLISH.md) · [Descargas oficiales](https://github.com/networldcu/networld-vpn/releases/tag/v0.7.0-beta.13)

## Funciones

- Gestión de dispositivos WireGuard, configuraciones y códigos QR.
- Cuotas de transferencia, renovaciones, vencimientos y estadísticas.
- Portal personal de solo lectura para cada dispositivo.
- Pi-hole opcional como DNS, con administración privada por VPN.
- Autenticación de dos factores, registros y respaldos cifrados.
- HTTPS con Caddy automático, Let’s Encrypt DNS-01 manual sin ocupar 80/443, CA privada, certificado propio o proxy existente.

## Capturas de pantalla

Interfaz real de NETWORLD VPN con datos de demostración (no corresponde a un servidor de producción).

### Panel de administración

![Panel de administración de NETWORLD VPN](docs/images/panel.png)

### Portal del cliente

![Portal del cliente de NETWORLD VPN](docs/images/portal.png)

## Documentación

| Guía | Contenido |
|---|---|
| [Instalación](docs/INSTALACION.md) | Requisitos, asistente y desinstalación |
| [HTTPS](docs/HTTPS.md) | Certificados y servidores compartidos |
| [Administración](docs/ADMINISTRACION.md) | Primer acceso, dispositivos, cuotas y portal |
| [Pi-hole](docs/PIHOLE.md) | DNS y acceso privado |
| [Actualización](docs/ACTUALIZACION.md) | Actualización y reversión |
| [Respaldos](docs/RESPALDOS.md) | Copias cifradas y restauración |
| [Mantenimiento](docs/MANTENIMIENTO.md) | Diagnósticos y comprobaciones |
| [English](docs/ENGLISH.md) | Quickstart and documentation |

## Seguridad y limitaciones

Esta publicación conserva la denominación beta. Consulta [SECURITY.md](SECURITY.md) y los informes adjuntos al lanzamiento. Las cuotas son aproximadas por muestreo; no son límites exactos ni aptos para facturación. Un servidor por panel; IPv4. No se garantiza ausencia de vulnerabilidades ni auditoría independiente.

[Notas de versión](CHANGELOG.md) · [Contribuir](CONTRIBUTING.md) · [GPL-3.0](LICENSE)

Creado por [NETWORLD](https://networldcu.com).

[Protección de autenticación y proxies](docs/AUTENTICACION.md).

### Seguridad avanzada

[Claves propias de clientes](docs/CLAVES-PROPIAS.md) · [Respaldos](docs/RESPALDOS.md) · [Firmas independientes](docs/FIRMAS.md).
