# NETWORLD VPN 0.7.0-beta.4 — informe técnico DEV

Base: beta.3 R2, SHA-256 `b9d5a46b02f7d93b8234c4e1fd31f6c1eee9aaa34fb9b025f8e5f7f58b02872a`. No se ha desplegado ni publicado remotamente. VERSION=0.7.0-beta.4, REVISION=initial. No se modifica el agente WireGuard, ledger, cuotas, firewall/PSK, credenciales, portal auth, dependencias de aplicación ni política de seguridad. El Dockerfile del panel incluye únicamente el nuevo módulo SQL. Las migraciones añaden índices; los peers y datos no se transforman.

## Entregado y comprobado localmente

- Verificación estricta de actualización; fallo de HTTP, integridad, permisos o resolución Pi-hole bloquea éxito según modo. Comprobación de espacio previa; recuperación asistida del código y respaldo, reetiquetado de imágenes antiguas antes del cambio. Registro de intentos fallidos desde confirmación UPGRADE. No rollback desatendido tras reanudar tráfico.
- Paginación SQL estática (nombre, IP, vencimiento, creación; filtros por texto Unicode literal, categoría, DNS, estado estático). Actividad reciente, cuota agotada y orden por consumo conservan el mecanismo dinámico anterior. Los totales de dashboard no se alteran. Caché de una consulta histórica del dashboard en vivo durante 8 segundos; no se aplica al portal, estadísticas, CSV, cuotas ni mutaciones. Añade índices categoría, vencimiento y creación.
- Copias frías: volúmenes Caddy gestionados incluidos; verificación independiente del último cifrado y timer semanal optativo, sin parar VPN para verificar. Validación de estructura y SQLite; Pi-hole DB si existe en bundle. No copia PEM externo. La verificación no demuestra restaurabilidad real.
- DNS: alertas deduplicadas UDP/TCP de Pi-hole y diagnóstico host; visualización de vigencia CA. No recolecta consultas DNS ni modifica configuración/retención de Pi-hole. Historial de renovaciones del portal desde eventos propios del peer, sin modificar autenticación. Ajustes CSS pequeños. Texto nuevo ES/EN, no traducción exhaustiva del sistema.
- CI: smoke de arranque, TLS local, socket, integridad y persistencia de identidad tras reinicio exclusivamente en runner GitHub alojado de DEV. Se añadió benchmark sintético. No se ha ejecutado este nuevo smoke en el entorno local, ni constituye migración, rollback completo, prueba de Pi-hole o cliente real.

## Pendientes explícitos (no se presentan como implementados)

1. Respaldo completo en caliente: se mantiene método frío por consistencia transversal; no habilitar copias online separadas como respaldo recuperable.
2. Rollback automático tras arranque: podría perder tráfico nuevo; se mantiene manual asistido. Validar recuperación ante fallos en clon.
3. Renovación automática HTTPS Pi-hole: la clave CA de R2 fue descartada; no se puede conservar la confianza con una firma imposible. Diseñar transición optativa de CA y renovación de hoja; no reemplazar la CA automáticamente. Aviso de vigencia en pantalla, no monitor periódico del certificado Pi-hole.
4. Actualización independiente auditada de Pi-hole, métricas generales del FTL y controles de privacidad/retención desde el panel: pendientes. No alterar los datos DNS ni la imagen actualmente validada. Mantener administración nativa de Pi-hole.
5. Rediseño completo del portal, revisión global de iconos/espaciado, ayuda contextual global y traducción integral: solo ajustes específicos de esta entrega. No se rediseñan otros módulos ni se elimina interfaz existente.
6. Pruebas Docker reales, migraciones y rollback automáticos, navegador real, benchmarks end-to-end: smoke definido en DEV, no ejecutado; las pruebas locales de UI son TestClient y las de red simuladas. Ubuntu 26.04/ARM64 y cargas reales pendientes.
7. Auditoría actual de dependencias/imágenes: se mantiene exactamente el gate vigente. Evaluación de los informes históricos `trivy-agent(5).zip` y `trivy-panel(5).zip` (AMD64): 0 bloqueos y 53 excepciones temporales por imagen. No equivale a escaneo actual. No ampliar fecha original del 11/12/2026 ni excepciones. Pi-hole sigue sin excepciones.

## Evidencia local

`python -m pytest -q tests`: 141 pruebas superadas (131 heredadas + 10 nuevas, incluyendo 4 tamaños de base). Sintaxis Bash, JS y YAML comprobadas. Benchmark de SQLite en memoria (mediana de 30 ejecuciones, solo selección primera página; no mide tráfico, HTTP, disco ni consultas del agente):

| Peers | Antes (ms) | SQL (ms) | Filas materializadas antes / ahora |
|---:|---:|---:|---:|
| 10 | 0.025 | 0.046 | 10 / 10 |
| 100 | 0.220 | 0.189 | 100 / 50 |
| 500 | 1.188 | 0.356 | 500 / 50 |
| 1000 | 2.323 | 0.409 | 1000 / 50 |

Repetir: `python tests/benchmark074.py`. No extrapolar como rendimiento del producto completo.

## Validar antes de cualquier promoción

1. Tests, Security audit, Pi-hole audit en DEV; resolver errores sin desactivar auditorías. Verificar smoke en runner GitHub.
2. Clon aislado beta.3 R2, snapshot y copia cifrada, acceso consola independiente. `bash upgrade.sh`, sin `--revision`. Mantener Pi-hole activo. Comprobar `cat VERSION REVISION`, `docker compose ps`, `bash scripts/verify.sh --strict`, `bash scripts/maintenance.sh check`, `bash scripts/pihole.sh status`.
3. Verificar peers, PSK, ACL, cuotas, historia, credenciales portal, certificados, DNS y RouterOS. Probar filtros estáticos y dinámicos, páginas, exportaciones, dashboard, portal y móvil.
4. En clon, provocar fallo controlado de HTTPS o DNS y comprobar retorno no cero, historial y recuperación. No provocar fallo en producción. Probar rollback usando ruta de respaldo y copia de estado nuevo; verificar totales y certificados anteriores. Validar backup cifrado, Caddy, verificación independiente y restauración en clon. Confirmar permisos y ausencia de credenciales en export diagnóstico.
5. Mantener la beta.3 pública intacta hasta resolver pendientes relevantes y aprobar explícitamente la promoción. No crear etiqueta beta.4 ahora.
