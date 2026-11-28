# Revisión 0.7.0-beta.1

Base inmediata: ZIP de 0.7.0-rc.1 verificado mediante su SHA-256; conserva la revisión R5 de beta.7 y su corrección de publicación. El administrador confirmó la beta.7 en dos servidores Ubuntu 24.04 (19/19 pruebas funcionales). El motor de cuotas, el protocolo del agente, los esquemas y las dependencias de ejecución no se modifican en esta beta.

- Soporte explícito beta/rc/estable para bootstrap, detector, metadatos e historial de mantenimiento. Orden numérico beta < rc < estable. RC no es estable ni hereda excepciones beta.7.
- Compilación paralela, caché por servicio, reutilización de Caddy condicionada a contexto y digest exactos. No se considera verificada una imagen por el hecho de usar caché. Los seis informes de Trivy y SBOM CycloneDX se vuelven a producir. El paso final verifica origen, run, arquitectura, digest, resultado de política y presencia de inventarios; exige también pip-audit sin hallazgos. No firma independiente ni verificación criptográfica de attestations.
- Preflight manual sin release_tag; no promociona imágenes ni publica release. Trabajo final separado para reintento. Promoción idempotente con comprobación de digest y sin reemplazar etiquetas de imagen distintas. Se mantiene el fallo cerrado si el registro devuelve error indeterminado.
- Copiar comandos de descarga y actualización por separado, notas de versión como texto escapado, antigüedad del último respaldo registrado como correcto (aviso orientativo de 168 horas), y README y plantillas GitHub. No se introduce un asistente ni un rediseño global del móvil en esta beta.
- Política de seguridad: se añade exclusivamente 0.7.0-beta.1 a las versiones autorizadas del JSON histórico. Las 53 entradas, sus justificaciones y el vencimiento del 2026-12-11 UTC (excluido) permanecen idénticos. CRITICAL, HIGH no autorizados y hallazgos Python siguen bloqueados; los LOW/MEDIUM de otros componentes se documentan según la política previa. RC, estable y betas no enumeradas mantienen bloqueo estricto. No se ha realizado un escaneo nuevo ni se afirman mitigaciones nuevas.

## Pruebas locales

Las pruebas se ejecutan con Python y librerías disponibles en el entorno local, no con la imagen Docker oficial. Los ensayos de registro, promoción y escaneo son simulaciones de regresión. No hay Docker ni Caddy ni WireGuard ejecutables aquí. No se ha ejecutado el nuevo workflow real. Deben validarse sus acciones, datos y reportes antes del tag. No se afirma que esta beta pueda publicarse todavía.

## Validación en laboratorio (después de preflight)

1. CI Tests y Security audit en verde, preflight de las tres imágenes y 6 arquitecturas/componentes en verde, 6 inventarios CycloneDX y tres digests correctos. Verificar tiempos y un reintento de publicación, sin mover tags.
2. VM Ubuntu 24.04, copia del servidor local y copia del VPS; snapshot previo, actualización desde beta.7. Revisar estado de 3 servicios (2 en proxy externo), TLS, base SQLite, claves, cuotas, portal y tráfico de prueba autorizado. Confirmar rollback y restore en clon, con datos y 2FA conservados.
3. Instalación limpia en VM Ubuntu 26.04 AMD64 y equipo ARM64 real (Ubuntu 24.04 y 26.04 cuando sea posible). La compilación cruzada y escaneo no sustituyen estas pruebas. Confirmar los cuatro modos HTTPS y conflictos de puertos en Docker compartido.
4. Abrir Actualizaciones en móvil y escritorio: comprobar canal Beta + RC + estable, copia de ambos comandos, notas escapadas, enlace oficial y mensajes de incompatibilidad. Verificar hora y antigüedad del respaldo en Mantenimiento.
5. Mantener el acceso limitado a usuarios autorizados. No declarar estable hasta resolver riesgos residuales, completar ensayos reales y revisar seguridad independientemente.

Resultado local: 100 pruebas pytest superadas (93 heredadas de la RC no publicada y 7 nuevas). La prueba de orden RC sigue utilizando valores RC explícitos. Se compararon los informes reales `trivy-panel(5).zip` y `trivy-agent(5).zip` con la política, sin incluir los informes originales en el kit:

| Evaluación con los informes del 27/11/2026 | Panel (bloqueados / excepciones) | Agente (bloqueados / excepciones) |
|---|---:|---:|
| 0.7.0-beta.1, durante vigencia | 0 / 53 | 0 / 53 |
| 0.7.0-beta.1, desde el 11/12/2026 UTC | 53 / 0 | 53 / 0 |
| 0.7.0-rc.1, durante vigencia | 53 / 0 | 53 / 0 |
| 1.0.0, durante vigencia | 53 / 0 | 53 / 0 |

Las pruebas usan las librerías locales, no las fijadas por requirements.txt. Los informes son evidencia histórica AMD64, no una auditoría nueva de las imágenes finales. CI debe comprobar ambas arquitecturas, Caddy, dependencias Python, SBOM y publicación. No se extiende automáticamente el vencimiento ni se aprueban nuevas vulnerabilidades.

## Beta.2

El contenido anterior es el informe histórico de beta.1, no evidencia de publicación o auditoría de beta.2. Ver REVISION-072.md.
