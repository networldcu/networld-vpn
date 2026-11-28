# Centro de mantenimiento — NETWORLD VPN 0.6.0-beta.7

## Consultar estado

En Administración → Mantenimiento se muestran tamaños agregados, el último respaldo registrado, comprobaciones exportadas y hasta 100 actualizaciones completadas. No aparecen direcciones, claves, credenciales, rutas de copias privadas ni datos por peer. El panel no monta el socket Docker. Los informes no representan una evaluación continua; revisar su fecha y versión.

Como operador autorizado en el host:

```bash
cd /opt/networld-vpn
cat VERSION
docker compose ps
bash scripts/maintenance.sh check
```

La comprobación ejecuta procesos Python separados dentro de panel y agente, en lectura SQLite (`quick_check`), y compara los totales derivados con el histórico en una misma instantánea. Revisa permisos de las claves locales (sin leer sus valores). No detiene los contenedores, pero puede usar CPU y E/S. Ejecutar en una ventana de poca actividad si la base es grande. El bloqueo de mantenimiento evita coexistir con una copia o migración. El tiempo límite por contenedor es 120 segundos. El resultado se publica como JSON sin secretos en `/var/lib/networld-vpn/exports/maintenance.json`. Si falta una comprobación aparece como no verificada, no como correcta. Si falla, consultar logs localmente sin compartir claves; no borrar ni editar tablas de cuotas. El diagnóstico de red y TLS sigue en Administración → Diagnóstico.

El historial de actualizaciones completadas se genera automáticamente al actualizar; para regenerarlo sin realizar comprobaciones: `bash scripts/maintenance.sh history`. La vista no muestra intentos fallidos ni rutas privadas; consultar la consola de la operación si falla. El rollback invalida los informes exportados de la versión posterior.

## Contabilidad y tamaño

Se conservan los contadores históricos por hora. El nuevo índice por hora y la tabla `lifetime_totals` son aditivos; la tabla se reconstruye al iniciar y los triggers actualizan los totales en la misma transacción que `hourly`. No ejecutar SQL manual de borrado o compactación. Las cuotas activas utilizan totales acumulados y bases de consumo; eliminar horas antiguas cambiaría su contabilidad. La retención configurable del histórico de transferencia se pospone hasta diseñar un archivo/compactación que conserve las bases; handshakes siguen con el límite existente de 90 días, auditoría mantiene su retención previa. La paginación es de presentación (50 filas) y no reduce los límites actuales de CSV; no supone paginación SQL integral.

## Auditorías CI

En GitHub Actions, `Security audit (report)` ejecuta `pip-audit` sobre requisitos Python y Trivy para imágenes locales AMD64 de panel y agente. Las salidas JSON se suben como artefactos incluso si el análisis marca hallazgos. No se usan credenciales de publicación en ese workflow. El commit de Trivy Action está fijado a `ed142fd0673e97e23eac54620cfb913e5ce36c25` (v0.36.0); revisar también sus dependencias transitivas. Referencias: https://github.com/pypa/pip-audit y https://github.com/aquasecurity/trivy-action. El análisis no se ha ejecutado localmente, y no valida imágenes ARM64 ni Caddy. No etiquetar antes de revisar los informes y las pruebas. El workflow de release sigue independiente; una alerta de seguridad no lo bloquea automáticamente. Las dependencias de producción no se han actualizado a ciegas. La auditoría integral independiente permanece pendiente.

## Copias y recuperación

Continuar con [RESPALDOS.md](RESPALDOS.md), incluyendo la programación optativa y retención por cantidad ya existentes. Nuevas copias cifradas verifican bases internas antes del cifrado y rotación. No hay copias en caliente. Para revertir una actualización, usar el respaldo y procedimiento de [ACTUALIZACION.md](ACTUALIZACION.md); realizar pruebas en un clon y no sobre una instalación activa sin ventana de mantenimiento.
