# NETWORLD VPN — notas de versión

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
