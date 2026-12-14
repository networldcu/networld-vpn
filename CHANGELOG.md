# 0.7.0-beta.15 · R1 (candidato)

- Instalación y actualización desde GitHub mediante un comando, con verificación automática obligatoria de firmas y hashes.
- Clave pública disponible en el tag oficial; huella fijada sin cambios.
- Preparación automática de las dependencias de verificación que falten; el asistente conserva sus confirmaciones de instalación y Docker.
- Verificación independiente previa opcional, documentación de publicación separada.
- Sin ampliación de las excepciones de seguridad previamente autorizadas.

# 0.7.0-beta.14 · R1

- Firma OpenPGP obligatoria y huella fijada para los kits oficiales.
- Comprobación de todos los assets y del árbol extraído antes de instalación/actualización.
- Rechazo de downgrade en actualizaciones normales; rollback local existente conservado.
- Releases en borrador sin reemplazo automático de assets; publicación manual tras firma.
- Panel solo anuncia candidatos con los seis assets; no ejecuta código descargado.

# NETWORLD VPN — notas de versión

## 0.7.0-beta.13 R1

- Add optional client-owned WireGuard public keys; never export a client private key from the server.
- Add opt-in offline-recipient OpenPGP backup encryption, preserving symmetric backups.
- Limit Caddy capabilities and extend HSTS to custom/manual TLS modes.
- Surface accounting fail-closed alerts in the dashboard.
- Add offline signed release manifest procedure; signing requires the NETWORLD operator's independent key.

## 0.7.0-beta.12 R1

- Authenticated public portal by default; optional CIDR policy in Settings, independent of admin access.

- Full-tunnel IPv6 capture by default (IPv4 service only); explicit opt-out.
- Rotate portal credentials and revoke sessions on WireGuard key rotation; preserve peer identity and Pi-hole authorization.
- Omit portal secrets from configuration exports by default.
- Enforce exclusive Caddy portal CIDR policy; preserve shared assets and temporary delivery access.
- Reuse immutable existing agent image for cold backup, restore, upgrade and rollback; no additional registry pull.
- Panel read-only root filesystem with bounded /tmp; Caddy no-new-privileges.

## 0.7.0-beta.11 R1

- Isolate login, TOTP, reauthentication and portal rate limits; trust only verified proxy addresses.
- Add SSH recovery for temporary administrator rate limits.
- Carry forward the exact temporary security exceptions, pending explicit authorization.

## 0.7.0-beta.10 · R1

- Recarga explícita del DNS de Pi-hole tras guardar el registro privado, incluso si ya existe; también después de restaurar los registros en caso de fallo.

- Aislamiento IPv4 de los peers: Internet público únicamente, bloqueo de redes privadas, destinos especiales, metadatos y direcciones de host/Docker inventariadas. Pi-hole conserva sus excepciones limitadas por servicio y autorización. Las ACL solo restringen; no permiten saltarse el aislamiento.
- Recuperación interactiva de HTTPS automático con reintento, CA privada o TXT manual. Verificación local independiente de la ruta DNS pública.
- Recuperación del HTTPS/DNS privado de Pi-hole sin perder su servicio DNS: reintentar, omitir HTTPS privado o pausar.
- Sin escáner en el host; auditorías CI sin cambios. Propuesta de alcance de excepciones exclusivamente para beta.10, sin ampliar los hallazgos ni el vencimiento.

## 0.7.0-beta.9 · R1

- Auditoría de vulnerabilidades y SBOM centralizadas en GitHub Actions para ambas arquitecturas antes de publicar.
- Instalación, reanudación, activación y actualización de Pi-hole sin escáner local ni repositorio APT adicional. Se conservan los digests oficiales y la comprobación de versiones mínimas de paquetes.
- Actualización compatible desde beta.8 R1/R2; sin cambios funcionales en WireGuard, panel, certificados o Pi-hole.

## 0.7.0-beta.8 · R2

- Normalize deployed host script ownership and permissions at install, resume, upgrade and certificate-control enable; retain fail-closed controller validation.
- Automatic read-only DNS-01 status updates, challenge countdown, clearer bilingual feedback and DNS instructions; do not discard entered passwords or TOTP.
- Retry invalid or mismatched encrypted backup passphrases without altering the encryption format.
- Support R1 → R2 revision upgrade with the existing security gates and rollback protections.

## 0.7.0-beta.8 · R1

- DNS-01 manual for alternate HTTPS ports, with public TXT verification and explicit fallback to the private CA.
- Restricted host certificate controller, password/2FA-protected panel requests and certificate warnings.
- Preserve existing Caddy ACME, imported certificates, external proxy and Pi-hole configuration; certificate changes never restart WireGuard.

## 0.7.0-beta.7 · R1

Corrección del asistente de instalación y de la documentación pública. Sin cambios funcionales en el panel o el portal.

- Instalación automática de Docker, Compose y Buildx previa autorización, con verificación del servicio y cancelación segura.
- Comandos de instalación sin paginador y capturas de la interfaz con datos de demostración.

- Instalación guiada, recuperación de instalación, desinstalación delimitada y actualización con respaldo.
- Panel y portal bilingües, gestión WireGuard, cuotas, estadísticas, TOTP y respaldos cifrados.
- Pi-hole opcional con DNS y administración HTTPS privada.
- Documentación pública simplificada y distribución por imágenes oficiales fijadas por digest.
- Validación de ambas arquitecturas y publicación con informes de seguridad y SBOM.

Esta versión es beta. Consulta [Seguridad](SECURITY.md) y los informes del lanzamiento.
