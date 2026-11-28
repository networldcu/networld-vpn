# Revisión de seguridad R1 — 0.7.0-beta.2

Código fuente de laboratorio, no release publicado. VERSION se mantiene en 0.7.0-beta.2 porque esta etiqueta aún no debe existir. Si ya existe, no moverla: revisar el estado y emitir otra versión si corresponde.

## Cambios

- Imagen derivada de Pi-hole 2026.11.0 fijada por el digest OCI oficial, con libxml2 >= 2.13.9-r5 exclusivamente desde repositorios Alpine 3.24 configurados. Sin repositorios edge, firmas deshabilitadas ni excepciones para Pi-hole. Si no hay paquete corregido en una arquitectura, falla la construcción.
- Auditoría independiente de la imagen derivada para amd64 y arm64; el flujo de distribución construye y verifica los cuatro componentes por digest, ocho escaneos y ocho SBOM. El manifest de publicación contiene el cuarto digest y el instalador lo exige para habilitar Pi-hole; el núcleo puede instalarse sin activar el addon. No se descarga la imagen oficial vulnerable directamente como imagen de ejecución. Se conserva el escaneo local en la activación.
- Las 53 entradas ya revisadas de Debian 13 conservan exactamente CVE, paquetes, versiones, estados, servicios, justificación y expiración. La política admite las betas 0.7.0 y la versión histórica 0.6.0-beta.7 antes del 11/12/2026 UTC (excluido); no otras series ni RC/estable. No se autoriza un nuevo hallazgo ni un HIGH con parche. Caddy y Pi-hole no pueden utilizar estas excepciones. Es una aceptación temporal de riesgo, no una declaración de ausencia de vulnerabilidades.
- Antes de actualizar o revertir el núcleo con Pi-hole activo, desactivar el addon y reconfigurar los clientes afectados, siguiendo PIHOLE.md. Se conserva su volumen. Sin cambios al código del motor de cuotas, panel, agente ni Caddy.

## Verificación local

- 111 pruebas pytest superadas. Se actualizaron las aserciones de la matriz de imágenes y del alcance temporal, y se añadieron 3 pruebas para el digest del complemento, rechazo estricto y requisitos de construcción.
- Bash: scripts y bloques de workflows verificados sintácticamente; YAML de workflows y Compose analizado (incluidas etiquetas Compose especiales). Git diff --check sin errores.
- Informes históricos trivy-agent(5).zip y trivy-panel(5).zip, evaluados a 28/11/2026: beta.2 y beta.3 0 bloqueos / 53 excepciones cada uno; RC.1 y beta.2 a 11/12/2026 53 bloqueos / 0 excepciones cada uno.
- Informes reales pihole-amd64.zip y pihole-arm64.zip de la imagen original: 7 HIGH bloqueantes de libxml2 2.13.9-r2 por arquitectura, 0 excepciones. Los informes originales continúan fallando. La imagen derivada no ha sido compilada ni escaneada aquí.

## Pendientes

No se recibieron los informes actuales de agente/panel de beta.2. No hay Docker, Trivy ni GitHub Actions ejecutados localmente, ni confirmación del paquete r5 en ARM64. El índice oficial Alpine v3.24 muestra r5 para x86_64; se exige la versión corregida en el build de ambas arquitecturas. Verificar las auditorías reales, publicación anónima del nuevo paquete GHCR, funcionamiento y aislamiento de Pi-hole en laboratorio, y pruebas en clientes antes de producción. No se garantiza superar futuros escaneos ni se ocultan los informes. Las excepciones originales caducan sin renovación automática.
