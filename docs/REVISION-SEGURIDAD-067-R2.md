# Revisión de seguridad R2 — 0.6.0-beta.7 (sin tag publicado)

## Evidencia y decisión
Los nuevos informes adjuntados del commit c65adde indican 0 hallazgos pip-audit y 53 HIGH de Debian 13.8 por imagen, 0 CRITICAL. Los 53 registros de cada imagen representan 13 CVE; todos carecen de FixedVersion, 46 afectados y 7 aplazados. Los informes solo incluían HIGH/CRITICAL. No se ha probado la ausencia de vulnerabilidades menores ni la capacidad de explotación en el entorno real.

Se conserva Debian 13 y las dependencias de la revisión R1. En vez de ignorar todos los hallazgos sin parche, se introduce una aceptación temporal de riesgo para pruebas de laboratorio **solo** de 0.6.0-beta.7, desde 2026-11-27 hasta antes de 2026-12-11 UTC. La decisión del mantenedor de crear el tag constituye aceptación del riesgo residual; no etiquetar si no se acepta. No es una autorización de producción. El archivo `security/beta-exceptions.json` contiene cada combinación exacta CVE, paquete, versión, estado, servicio y justificación. Cualquier cambio de esos datos o aparición de un parche obliga a reevaluar. No se aceptan CRITICAL, nuevos HIGH, hallazgos Python, Caddy ni excepciones para versiones estables. No se prolonga automáticamente el vencimiento.

## Evaluación contextual (no prueba de no-explotabilidad)
| Familia | CVE revisados | Motivo de reducción de exposición y riesgo residual |
|---|---|---|
| util-linux | CVE-2026-76642, CVE-2026-78408, CVE-2026-78409, CVE-2026-78410 | No se ejecutan funciones de montaje/cgroups como característica de la aplicación. Capabilities limitadas; no SYS_ADMIN, no-new-privileges; no PID de host compartido. No garantiza seguridad si el contenedor se compromete. |
| ACL | CVE-2026-54369 | No se expone una función de edición ACL ni rutas arbitrarias al usuario. Riesgo residual en el sistema de archivos y operaciones de administración. |
| ncurses | CVE-2025-69720 | No se invoca infocmp ni se reciben descripciones de terminal por red. |
| SQLite | CVE-2026-119373, CVE-2026-119374, CVE-2026-119379 | Esquema de tablas ordinarias, no FTS5 ni API de changesets; no se aceptan bases ni SQL de clientes. Restaurar exclusivamente respaldos de origen confiable: comprobar integridad no prueba autenticidad y una base manipulada sigue siendo un riesgo. |
| OpenSSL | CVE-2026-107494, CVE-2026-124709 | Panel HTTP tras Caddy y conexiones TLS cliente por TCP; agente sin servicio QUIC de OpenSSL. Caddy se evalúa aparte, sin excepciones. |
| systemd | CVE-2026-16742 | Sin systemd-homed ni cuentas gestionadas por ese servicio en contenedores de aplicación. |
| Perl | CVE-2026-9538 | No se usa Archive::Tar como función de aplicación. Copias gestionadas por administrador, procesamiento Python/tar. |

Fuente principal: `trivy-panel(1).zip`, `trivy-agent(1).zip`, `python-dependency-audit(2).zip` aportados por el mantenedor. Referencia externa: https://security-tracker.debian.org/tracker/ (consultar cada CVE; el estado cambia). No se certifica que estas observaciones excluyan otras rutas de explotación.

## Pipeline
- `Security audit (report)` conserva JSON completo de Trivy, con todas las severidades, y resultado de política por separado. El escáner genera el reporte sin usar su código de salida para hallazgos; el script `scripts/security-gate.py` bloquea explícitamente por política y rechaza informes inválidos/plataforma incorrecta. Un error real de escáner sigue fallando el workflow.
- La auditoría se ejecuta en main, PR, semanalmente y antes de publicar. Las imágenes nativas del panel, agente y Caddy se analizan previamente. `pip-audit` conserva exit-code estricto.
- Al crear el tag se compilan panel y agente con etiquetas `candidate-*`; en paquetes públicos pueden verse temporalmente. Se resuelven los manifiestos de plataforma por digest, se analizan AMD64 y ARM64 de los tres componentes, se promueven los tags oficiales solo si las seis comprobaciones pasan y el digest coincide. El ZIP publicado fija el índice de Caddy directamente en compose; el ZIP fuente local conserva el tag de Caddy. Los helpers de mantenimiento (p. ej. Alpine) no están cubiertos por este análisis. Se publica además `networld-vpn-0.6.0-beta.7.security-report.zip`, con los JSON completos y decisiones finales. Si una comprobación final falla, pasos posteriores se omiten; revisar artefactos disponibles.
- La opción `retrospective` de Run workflow analiza las imágenes beta.6 publicadas en GHCR para comparar con la revisión actual (AMD64, informe sin bloqueo por hallazgos antiguos). No instala ni modifica nada en los servidores. No es una auditoría ejecutada todavía.
- Acciones checkout v5, setup-python v6, upload-artifact v6 (Node 24). Trivy conserva su referencia por SHA. Otras acciones siguen referenciadas por versión mayor; no se afirma fijación total de la cadena de suministro.

## Pruebas y límites
79 pruebas locales (69 anteriores + 10 casos de seguridad/manifiestos), incluyendo fechas de expiración, severidad, disponibilidad de parche, cambio de paquete/versión, alcance beta, plataforma e informe vacío. Se aplicó la política a los dos informes reales: 53 excepciones temporales por imagen, cero hallazgos bloqueantes en esos informes. No es un nuevo escaneo. No se ejecutaron Docker, Trivy, pip-audit ni GitHub Actions en el entorno de desarrollo. Las pruebas de aplicación usaron dependencias disponibles localmente, no la instalación nueva exacta. No se ejecutó una auditoría independiente. Si aparecen alertas nuevas, no se amplía la lista sin revisar.

## Publicación
Si no existe el tag remoto, verificar ZIP y SHA, copiar sobre el clon limpio existente, revisar diff y crear commit R2. Ejecutar Tests y Security audit sobre el mismo commit, revisar `policy.json`, y no etiquetar hasta que todos los trabajos obligatorios pasen y el mantenedor acepte las excepciones temporales. Si falla, descargar informes completos; no usar `--ignore-unfixed` ni deshabilitar el gate. No actualizar servidores hasta que el release esté publicado y se haya validado en un clon. No reutilizar tags publicados.
