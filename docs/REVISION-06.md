# Revisión incremental 0.6.0-beta.1

Alcance: interfaz, autenticación y migración; no auditoría integral. Se mantiene el control de cuotas por muestreo y mantenimiento por consola.

- Oracle Mobile Authenticator admite cuentas TOTP de terceros (RFC 6238, modalidad independiente). El QR existente usa SHA1/6 dígitos/30 s. No se ha probado la app móvil real; no hay integración push/OCI. Fuente: https://www.oracle.com/technical-resources/articles/middleware/identity-management/oracle-mobile-authenticator.html
- Vinculación de la configuración TOTP pendiente a la sesión que la inició: una nueva solicitud sustituye la anterior. Los secretos y códigos de recuperación activos no cambian.
- Espaciado común, estilos responsive, CSS versionado, ayuda y protección del refresco durante edición de filtros. Cabecera Permissions-Policy.
- Pendientes: auditoría integral, cuotas estrictas, límites de velocidad, backups en caliente, actualización privilegiada desde panel, red editable, detección continua de zona horaria, branding oficial, pruebas de restauración y conectividad externa, Docker real, ARM64, Ubuntu 26.04 y revisión visual integral en navegador. No promover a estable.

## Validaciones locales

35 pruebas Python aprobadas (33 heredadas y 2 nuevas). Chromium: páginas Configuración y activación 2FA a 1366 y 390 px, sin desbordamiento horizontal y con separación mínima de 10 px entre el campo TOTP y el botón. HTML servido por TestClient con agente simulado; no es una prueba de Docker real ni de toda la interfaz.

## 0.6.0-beta.2

42 pruebas Python aprobadas (35 anteriores y 7 nuevas), sintaxis Bash y YAML verificadas localmente. Las pruebas adicionales cubren conflictos de puertos y redes, selección de puerto TLS, monitorización de certificados y publicación automática. Docker no está disponible en el entorno de desarrollo: las pruebas Compose y Caddy se incluyen en CI pero aún no se han ejecutado aquí. Pendientes: coexistencia real, confianza de CA en navegador, prueba IP permitida/denegada, restauración y rollback, ARM64 real. No se automatiza DNS-01 ni el cambio de modo HTTPS de una instalación existente.
