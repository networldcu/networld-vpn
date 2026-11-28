# Revisión beta.7 — alcance y validación

Base: ZIP beta.6 validado por SHA-256. Se mantiene el agente aislado, panel sin privilegios ni socket Docker, sesiones 2FA y portal separados, y configuración TLS sin cambios. Revisión parcial, no auditoría externa. Cambios: agregados transaccionales SQLite, índices, consultas acotadas por peer, paginación visual, límite de formulario, comprobaciones de mantenimiento, validación de nuevos respaldos y workflows de seguridad separados. La revisión posterior de dependencias de producción se describe en REVISION-SEGURIDAD-067.md.

Pruebas locales: 69 pytest (63 heredadas, 6 nuevas), Python 3.13.5 con dependencias instaladas en el entorno (no equivale a las versiones de contenedor). Pruebas nuevas: migración desde esquema horario anterior y conservación de contadores; filtro por peer; acceso administrativo e informe saneado; paginación y CSV; límite de cuerpos fragmentados; comparación de integridad y permisos. Docker, WireGuard, Caddy y los escáneres externos no se ejecutaron en este entorno.

## Microbenchmark local

Ejecutar `python tests/benchmark067.py`. Datos sintéticos de siete días por peer (168 filas horarias), mediana de 5 consultas, sin red ni Docker. Se compara exactamente la suma original con la tabla derivada; los resultados se comprobaron iguales.

| Peers | Filas | Suma original ms | Derivada ms | Totales cuota ms | Histórico un peer ms | Histórico completo ms |
|---:|---:|---:|---:|---:|---:|---:|
| 100 | 16800 | 2.38 | 0.06 | 0.16 | 0.65 | 32.71 |
| 500 | 84000 | 17.27 | 0.30 | 1.71 | 1.23 | 278.37 |
| 1000 | 168000 | 25.55 | 0.66 | 2.11 | 2.93 | 518.81 |

No es una prueba de capacidad del servicio, ni garantiza latencia en el VPS o en un histórico de años. La reconstrucción inicial y la comprobación completa pueden consumir recursos; el dashboard global sigue leyendo el período seleccionado. No se modifican intervalos de recolección. No se borra tráfico histórico. La paginación limita el HTML, no todas las consultas al agente.

## Pendientes

Validar migraciones y rollback reales beta.7, contadores con tráfico, copias programadas e integridad exportada, portal/2FA, navegadores, ARM64/Ubuntu 26.04, resultados de CI, dependencias transitivas y rendimiento end-to-end. No promoción a estable hasta revisión y validación. Backups en caliente, retención configurable de tráfico y actividad, historial de errores/rollback en UI y notas/copiar comando de actualización quedan fuera de esta beta.
