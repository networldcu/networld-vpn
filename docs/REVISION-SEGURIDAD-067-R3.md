# Revisión de seguridad R3 — 0.6.0-beta.7

Base: kit completo R2. Los informes del tercer escaneo (amd64, 2026-11-28 UTC) muestran seis bloqueos por pip 25.0.1 en panel y agente (cinco MEDIUM, uno LOW) y 53 excepciones HIGH por imagen. Caddy 2.10.2-alpine presenta 107 bloqueos (101 HIGH y seis CRITICAL), sin excepciones. 106 tienen versión corregida indicada; una biblioteca Go no tiene parche indicado.

## Cambios

- Actualizar pip a 26.3 en ambos Dockerfiles. La versión supera todas las correcciones de pip indicadas en los informes (máxima 26.2.0). Fuente: https://pypi.org/project/pip/26.3/ .
- Cambiar Caddy a la imagen oficial `caddy:2.11.9-alpine` en Compose, las pruebas de configuración y ambos workflows, incluido el reemplazo por digest del ZIP publicado. Fuentes: https://github.com/caddyserver/caddy/releases/tag/v2.11.9 y https://hub.docker.com/_/caddy .
- No modificar las excepciones R2, su vencimiento ni la lógica de bloqueo. Ver [R2](REVISION-SEGURIDAD-067-R2.md). No se aceptan excepciones de Caddy.
- Mantener los volúmenes de certificados y configuración. No modificar Ubuntu ni RouterOS.

## Validación y publicación

El cambio no certifica ausencia de vulnerabilidades; la imagen Caddy nueva debe analizarse con Trivy. Actualizar el clon de main con el kit verificado (sin tocar instalaciones), ejecutar pruebas y revisar los tres informes. No crear el tag hasta superar la auditoría preliminar; la auditoría final por arquitectura y digest sigue siendo obligatoria antes de publicar. Si el tag ya existe, no reescribirlo: preparar otra versión.

Las instrucciones de instalación, actualización, verificación, desinstalación y rollback permanecen en INSTALACION.md y ACTUALIZACION.md. Los auxiliares de respaldo siguen fuera del alcance de esta auditoría. No se ha ejecutado Docker ni escaneado las imágenes nuevas en el entorno de preparación.
