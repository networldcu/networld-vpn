# Instalación de NETWORLD VPN

## 1. Requisitos

- Servidor Ubuntu 24.04 LTS (recomendado); el instalador admite también 26.04 LTS. Imágenes oficiales AMD64 y ARM64; valida la conectividad en tu plataforma.
- Acceso SSH administrativo independiente de la VPN, conexión a Internet y espacio para imágenes y datos.
- Dominio propio con DNS que apunte al servidor y endpoint WireGuard alcanzable desde tus clientes. Permitir en tu firewall el puerto UDP elegido (51820 por defecto) y el acceso HTTPS que decidas.
- Docker Engine y Compose (plugin). No necesitas instalarlos previamente: si Docker no existe, acepta la instalación automática o cancela. Si ya está instalado, se conserva y se comprueba su funcionamiento. Pi-hole requiere además Docker >=28 y Compose >=2.33.1; sus imágenes se auditan en GitHub Actions antes de publicar. El servidor comprueba el digest y las versiones mínimas de paquetes de Pi-hole, sin escáner de vulnerabilidades.

No necesitas cuenta de GitHub, token, compilar imágenes ni preparar manifiestos. Si existe una instalación, usa [Actualización](ACTUALIZACION.md). Guarda un snapshot si compartes el servidor con otros servicios.

## Aislamiento IPv4

Los peers tienen salida a Internet público únicamente. Se bloquean destinos RFC1918, loopback, link-local, CGNAT, multicast, otros rangos especiales y los destinos del host y Docker conocidos al desplegar. Una ACL del peer restringe aún más el acceso, no habilita LAN. Pi-hole mantiene DNS y HTTPS privado autorizado. Las IP públicas adicionales detrás de NAT, cambios de DNS o nuevas redes del host requieren revisar/actualizar el inventario (véase [Aislamiento de red](AISLAMIENTO.md)). Para túnel completo se añade ::/0 por defecto; revisa las limitaciones en [Protección IPv6](IPV6.md).

## 2. Instalar

Desde SSH directo, ejecuta este único comando (como root o usuario con sudo):

```bash
curl -q -fsSLo networld-vpn-install.sh --proto '=https' --proto-redir '=https' https://github.com/networldcu/networld-vpn/releases/download/v0.7.0-beta.15/networld-vpn-0.7.0-beta.15.bootstrap.sh && bash networld-vpn-install.sh 0.7.0-beta.15 install
```

El bootstrap prepara las dependencias de verificación que falten, comprueba la huella GPG, la firma y los hashes automáticamente, y abre el asistente. No necesitas GPG manual, cuenta de GitHub ni archivos adicionales. Si `curl` no está instalado: `sudo apt-get update && sudo apt-get install -y curl` (como root, omite sudo).

La instalación rápida confía inicialmente en el bootstrap de GitHub por HTTPS. Para autenticarlo antes de ejecutarlo por un canal independiente, consulta [Firmas — modalidad avanzada opcional](FIRMAS.md). Puedes añadir `--verbose` antes de la versión para ver los detalles de verificación inicial.

Si Docker no existe, responde `s` a la pregunta de instalación automática. Se instala desde el repositorio oficial de Docker, se inicia el servicio y se verifica Compose; si respondes `n` o pulsas Enter se cancela sin desplegar NETWORLD VPN. Si hay conflictos de paquetes o el servicio no responde, se detiene con un error; no elimina paquetes ni reemplaza instalaciones Docker existentes. El asistente conserva las confirmaciones de configuración y Pi-hole opcional.

## 3. Completar el asistente

| Pregunta | Qué introducir |
|---|---|
| Dominio | Tu nombre DNS, por ejemplo `vpn.example.org` (sustituir por el tuyo) |
| Endpoint | Dirección pública o nombre alcanzable por WireGuard |
| Idioma | `es` o `en` |
| Red VPN | Una subred IPv4 sin conflictos; por ejemplo `10.66.66.0/24` |
| Puerto UDP | `51820` o un puerto libre |
| Pi-hole | Sí para filtrado DNS; no para DNS externo |
| HTTPS | `caddy` automático por defecto si 80/443 están libres; si alguno está ocupado, `manual` (TXT) o `local` (CA privada) |
| Contraseña | Una contraseña administrativa fuerte, mínimo 14 caracteres; confirmar |

Revisa el resumen y confirma `INSTALL`. Si seleccionaste DNS-01 manual, completa el registro TXT público y la comprobación del certificado según [HTTPS](HTTPS.md). Si seleccionaste Pi-hole, completa sus parámetros y las confirmaciones de activación `ENABLE`, HTTPS privado `HTTPS` y control de contraseña `CONTROL` según las opciones elegidas. Consulta [Pi-hole](PIHOLE.md). Si la imagen no supera las comprobaciones locales, detén la instalación y revisa el informe.

## 4. Primer acceso

Abre la dirección HTTPS que muestra el instalador. En modo `local`, verifica e importa la CA pública según [HTTPS](HTTPS.md) antes de ingresar credenciales. Inicia sesión con `admin` y la contraseña creada; configura TOTP y crea tu primer dispositivo desde Peers. Importa su configuración WireGuard en el cliente y comprueba conexión y DNS.

## 5. Comprobar el servicio

```bash
sudo -i
cd /opt/networld-vpn
cat VERSION REVISION
docker compose ps
bash scripts/verify.sh --strict
bash scripts/maintenance.sh check
```

Si instalaste Pi-hole: `bash scripts/pihole.sh status`. Comprueba el acceso desde un cliente externo y no solo desde el servidor.

## 6. Si se interrumpe la instalación

Si aparece el aviso de instalación pendiente, resuelve primero el error que lo causó y ejecuta desde SSH directo:

```bash
sudo bash /opt/networld-vpn/install.sh --resume
```

Confirma `RESUME` cuando corresponda. No borres datos ni repitas el instalador inicial sobre la instancia existente.

## 7. Desinstalar

**Esta acción elimina los datos y volúmenes de NETWORLD VPN.** Antes, verifica un snapshot o respaldo independiente y entra por SSH directo, no por la propia VPN.

```bash
sudo bash /opt/networld-vpn/scripts/uninstall.sh
```

Confirma `REMOVE-NETWORLD-VPN`. Conserva Docker y otros servicios; el script retira archivos privados a un directorio que indica en consola. Protege o elimina esas copias únicamente después de verificar que no las necesitas. No ejecutes una limpieza global de Docker. Retira la confianza de la CA local en clientes cuando abandones definitivamente la instalación.
