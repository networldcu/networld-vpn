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

## 0.6.0-beta.3

46 pruebas Python aprobadas (42 heredadas y 4 nuevas), sintaxis Bash y JavaScript verificadas. El endpoint de lectura requiere sesión válida y no renueva la cookie ni consume mensajes flash; si se pierde acceso, el navegador deja de consultar. No hay cambios de esquema, motor de cuotas ni agente. La página de inicio consulta cada 5 s tras completar la consulta anterior, sin solicitudes simultáneas; las páginas Peers y Estadísticas conservan sus recargas cada 30 s. La frecuencia es de consulta, no garantía de muestra nueva. El bootstrap conserva verificación de hash, estructura y confirmación PROCEED; para evitar el visor al migrar desde beta.2 descargar el nuevo bootstrap. La revisión del código sigue siendo recomendable.

Chromium a 1366 y 390 px: prueba local con HTML real renderizado por TestClient y fetch simulado; confirmó cambio de métricas sin recarga, pausa/reanudación, conservación de datos ante HTTP 503, detención ante HTTP 401 y ausencia de desbordamiento horizontal/errores JavaScript. No se probó una conexión real de navegador contra Docker (la navegación de prueba estaba bloqueada por el entorno). Validar en los dos servidores y medir carga con peers reales. Se mantiene publicación automática tras CI.

## 0.6.0-beta.4

54 pruebas Python aprobadas (46 heredadas + 8 nuevas). Pruebas de tasas y reinicio de contadores, persistencia y retención de handshakes, filtrado de eventos de cuota, autenticación del portal, CSRF, aislamiento de dos peers, rotación/revocación/eliminación, cookie segura, limitación de intentos, registros y filtros, estado de muestras y namespace oficial. Chromium a 1366 y 390 px confirmó sustitución de métricas sin recarga, pausa/reanudación, errores HTTP 503 y sesión caducada con HTML real y fetch simulado; no prueba de red real.

La actualización anterior sobrescribía los valores instantáneos con los acumulados del ledger; se exponen ambos por separado. El nuevo muestreo usa diferencias de contadores y reloj monotónico; tasas no disponibles en el primer intervalo, reinicios, cambios de conjunto de peers o muestras demasiado espaciadas. Historial y tasas aproximados; no prueba de facturación ni corrección confirmada en el servidor afectado. No se modificó la política de cuotas. Las muestras de tasa solo están en memoria.

Portal: clave independiente de 256 bits (43 caracteres), hash SHA-256, sesiones independientes revocables de 8 horas, CSRF y límite global 60 intentos/minuto. No se registran endpoints, DNS o contenido. Handshake no equivale a sesión; no se inventan duración ni volumen por conexión. Se conservan 90 días de handshakes observados, se muestran hasta 100 por peer. Los registros administrativos nuevos incluyen origen y nombre; no reconstruyen datos ausentes. La vista combina hasta 200 eventos de cuota del agente; la retención opcional solo elimina auditoría local del panel, no historial de consumo ni eventos del agente. No se registran aún todos los eventos de actualización y respaldo exitoso; se muestran errores de respaldo observados.

Sintaxis Bash, JavaScript y estructura YAML comprobadas; PyYAML no interpreta las etiquetas específicas de Compose, por lo que esta comprobación no valida semántica. No hay Docker/Caddy disponible en el entorno de desarrollo; CI debe validar Compose/Caddy y construir imágenes antes de publicar. Pendiente tráfico real en ambos servidores, prueba de acceso externo con ACL y CA privada, prueba de portal en navegadores con HTTPS real, prueba de migración/restauración/rollback y revisión independiente de seguridad. No usar como estable.

## 0.6.0-beta.5

- Marca aportada por el administrador: se recortan solo márgenes transparentes y se escala, sin redibujar el isotipo. ICO 16/32/48/64 y PNG 512. Se mantiene el recurso SVG legado por compatibilidad.
- El dashboard consume el snapshot existente de cuotas a través de stats; no invoca la evaluación de cuotas en cada consulta. Muestra no reciente (>20 s) o snapshot ausente = estado sin confirmar.
- Umbrales de presentación fijos 80/90/100, no modifican el motor. El portal sigue siendo de lectura. No se implementan bonificaciones, renovación anticipada, operaciones masivas, soporte configurable ni límites nuevos de velocidad en esta beta.
- La política de seguridad, autenticación, sesiones y datos permanece intacta; no se afirma auditoría integral. Requiere validación Docker/Caddy, actualización y rollback en laboratorio real.
- Resultado local: 58 pruebas Python superadas (54 heredadas + 4 nuevas). Chromium con HTML renderizado y respuestas simuladas a 1366 y 390 px: tarjetas alineadas, margen entre secciones, sin desbordamiento horizontal, actualización de cuotas a cinco segundos y conservación del estado del panel plegable. La navegación HTTPS simulada fue bloqueada por el entorno; se comprobó el HTML local, no la integración CSP/HTTPS del navegador. Bash y JavaScript pasan revisión sintáctica; YAML analizado con etiquetas Compose. Docker/Caddy/WireGuard reales no disponibles aquí.

## 0.6.0-beta.6 — Validación y límites

- 63 pruebas Python superadas (58 heredadas y 5 nuevas). Pruebas de bonos, expiración, renovación temprana, operaciones administrativas, soporte seguro del portal, clasificación configurable, validación de archivos dañados y manifiesto de migración.
- Se crearon bases de datos de prueba ejecutando los módulos originales de cada uno de los siete orígenes admitidos (0.4.0-beta.1, 0.5.0-beta.1 y 0.6.0-beta.1–5); el código nuevo abrió y migró los datos, conservando peer, clave cifrada, identidad administrativa, auditoría, consumo y política. No son siete actualizaciones Docker reales.
- Sintaxis Bash, JS y YAML analizada; las etiquetas especiales Compose se analizaron sintácticamente, no se ejecutó Compose ni Caddy. GitHub Actions conserva las comprobaciones de Compose/Caddy, build y acceso público GHCR.
- No se ha ejecutado la renovación/bonificación contra una interfaz WireGuard real, la restauración ni rollback Docker. No se ha medido el rendimiento, probado Chromium para los cambios nuevos ni hecho una auditoría integral de dependencias o penetración. No hay backup en caliente. El historial de actualización es un TSV local de root, no un panel web.
- Compatibilidad directa limitada a los orígenes declarados. Las versiones 0.1–0.3 requieren rutas intermedias. La migración usa inicialización aditiva de esquemas en los contenedores nuevos, no una cadena de instaladores. Los errores antes de mover el directorio pueden dejar el stack detenido; conservar el snapshot y seguir ACTUALIZACION.md. No publicar como estable.

## 0.6.0-beta.7

Ver [revisión y pruebas beta.7](REVISION-067.md) y [mantenimiento](MANTENIMIENTO.md).
