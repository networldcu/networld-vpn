# Revisión 0.7.0-rc.1

Base: ZIP R5 de 0.6.0-beta.7 verificado mediante su SHA-256, más el parche de publicación entregado después de R5. El administrador confirmó la beta.7 en dos servidores Ubuntu 24.04 (19/19 pruebas funcionales). El motor de cuotas, el protocolo del agente, los esquemas y las dependencias de ejecución no se modifican en RC.1.

- Soporte explícito beta/rc/estable para bootstrap, detector, metadatos e historial de mantenimiento. Orden numérico beta < rc < estable. RC no es estable ni hereda excepciones beta.7.
- Compilación paralela, caché por servicio, reutilización de Caddy condicionada a contexto y digest exactos. No se considera verificada una imagen por el hecho de usar caché. Los seis informes de Trivy y SBOM CycloneDX se vuelven a producir. El paso final verifica origen, run, arquitectura, digest, resultado de política y presencia de inventarios; exige también pip-audit sin hallazgos. No firma independiente ni verificación criptográfica de attestations.
- Preflight manual sin release_tag; no promociona imágenes ni publica release. Trabajo final separado para reintento. Promoción idempotente con comprobación de digest y sin reemplazar etiquetas de imagen distintas. Se mantiene el fallo cerrado si el registro devuelve error indeterminado.
- Copiar comandos de descarga y actualización por separado, notas de versión como texto escapado, antigüedad del último respaldo registrado como correcto (aviso orientativo de 168 horas), y README y plantillas GitHub. No se introduce un asistente ni un rediseño global del móvil en esta candidata.
- Política de seguridad: se conserva el JSON histórico de excepciones beta.7 sin extenderlo. CRITICAL, HIGH y hallazgos Python siguen bloqueados; los LOW/MEDIUM de otros componentes se documentan según la política previa. Si Debian conserva los 53 hallazgos HIGH conocidos, la RC no se publicará. No se ha comprobado la disponibilidad actual de parches mediante un escaneo nuevo, y no se afirman mitigaciones nuevas.

## Pruebas locales

Las pruebas se ejecutan con Python y librerías disponibles en el entorno local, no con la imagen Docker oficial. Los ensayos de registro, promoción y escaneo son simulaciones de regresión. No hay Docker ni Caddy ni WireGuard ejecutables aquí. No se ha ejecutado el nuevo workflow real. Deben validarse sus acciones, datos y reportes antes del tag. No se afirma que la RC pueda publicarse todavía.

## Validación en laboratorio (después de preflight)

1. CI Tests y Security audit en verde, preflight de las tres imágenes y 6 arquitecturas/componentes en verde, 6 inventarios CycloneDX y tres digests correctos. Verificar tiempos y un reintento de publicación, sin mover tags.
2. VM Ubuntu 24.04, copia del servidor local y copia del VPS; snapshot previo, actualización desde beta.7. Revisar estado de 3 servicios (2 en proxy externo), TLS, base SQLite, claves, cuotas, portal y tráfico de prueba autorizado. Confirmar rollback y restore en clon, con datos y 2FA conservados.
3. Instalación limpia en VM Ubuntu 26.04 AMD64 y equipo ARM64 real (Ubuntu 24.04 y 26.04 cuando sea posible). La compilación cruzada y escaneo no sustituyen estas pruebas. Confirmar los cuatro modos HTTPS y conflictos de puertos en Docker compartido.
4. Abrir Actualizaciones en móvil y escritorio: comprobar canal Beta + RC + estable, copia de ambos comandos, notas escapadas, enlace oficial y mensajes de incompatibilidad. Verificar hora y antigüedad del respaldo en Mantenimiento.
5. Mantener el acceso limitado a usuarios autorizados. No declarar estable hasta resolver riesgos residuales, completar ensayos reales y revisar seguridad independientemente.

Resultado local: 93 pruebas pytest superadas (86 heredadas, 7 nuevas; las aserciones del workflow histórico se adaptaron al flujo paralelo). Validación sintáctica Bash, JavaScript y YAML, `git diff --cached --check` y promoción simulada con retorno 255 y comprobación del digest. Python local 3.13.5; FastAPI 0.128.2, Starlette 0.50.0, Cryptography 46.0.4, Pillow 12.3.0. Estas versiones locales no son las fijadas por el Dockerfile y requirements.txt; CI debe ejecutar las pruebas con las versiones declaradas. Los informes R4 históricos contienen 53 HIGH con excepción beta.7 por imagen y 3 hallazgos de Python corregidos en R5 según el resultado de CI. No se dispone de los informes finales R5 para afirmar el número actual de bloqueos RC. No se ha ejecutado una auditoría nueva aquí.
