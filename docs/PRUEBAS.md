# Plan de validación

## Ejecutadas en el entorno de generación

Pruebas Python con TestClient y un agente simulado: autenticación/CSRF, ciclo CRUD, cifrado, descarga, QR, idioma, validación de rutas, validación de agente y dirección de contadores, reinicio y disminución de contadores, importación idempotente, agregación UTC, páginas nuevas y asociación de claves rotadas/eliminadas. Validación sintáctica de scripts y lectura YAML. No equivalen a pruebas Docker ni WireGuard reales. Las dependencias de prueba locales no necesariamente coinciden con los pins de producción; ejecutar también CI.

## Pendientes en una VM propia de laboratorio

1. Instalar desde cero en Ubuntu 24.04 y repetir en 26.04, sin Docker y con Docker preinstalado. Verificar construcción, permisos de volúmenes/socket, healthcheck, reinicio Docker. Probar Caddy y proxy externo de host con certificado real.
2. Crear peers A y B; comprobar IP única, QR importable y archivo importable en clientes oficiales; probar Internet IPv4 y redes privadas autorizadas con split tunnel. Verificar ausencia de comunicación directa entre peers. Probar firewall externo y que no se accede a servicios internos no autorizados. Verificar alcance IPv6 por separado: no gestionado.
3. Transferir datos de prueba en ambos sentidos; contrastar `wg show wg0 transfer` y panel. Suspender A, verificar que no pasa tráfico; B sigue operativo. Reactivar, editar, rotar claves y eliminar. Comprobar que configuración antigua no funciona después de rotar/eliminar. Probar edición de rutas/MTU/DNS tras reimportar.
4. Detener panel: túneles existentes deben continuar. Reiniciar panel, agente y VM; comprobar persistencia de configuración. Simular indisponibilidad de agente durante suspensión, verificar aviso, reconciliación y comportamiento tras recuperación.
5. Validar autenticación, logout, expiración de sesión, cambio de contraseña, CSRF, limitación intentos, acceso QR/conf anónimo, inyección de configuración, cabeceras, logs sin claves, permisos de volúmenes y restricción de acceso externo al panel.
6. Respaldo frío y restauración en VM clonada; comparar IPs, claves y estado. Probar fallo de instalación sin pérdida de datos, desinstalación conservadora y rollback por snapshot.
7. Revisar dependencias y vulnerabilidades, actualizaciones de imágenes, firewall y aislamiento. No publicar como estable hasta que estas pruebas se completen. Probar cuotas únicamente cuando se implementen.

## Validación 0.2.0-beta.1

- En clon de 0.1.0-beta.1, anotar claves públicas, peers, contadores y configuración; ejecutar upgrade.sh. Comparar mismos peers, claves, IPs, dominio, puerto y TLS. Confirmar los acumulados importados.
- Generar transferencia de laboratorio, esperar dos muestras, contrastar deltas de `wg show wg0 transfer` con estadísticas. Probar filtros hoy/7/30/personalizado y totales.
- Suspender/reactivar, rotar y eliminar peers de prueba: verificar historia acumulada por ID. Reiniciar agente y VM, repetir transferencias y comprobar que no se duplican bytes. Medir pérdida máxima observada tras apagado inesperado, no asumir cero.
- Confirmar vistas de servidor y certificado, traducciones, tema claro/oscuro, móvil y refresco de 30 s. Verificar que el formulario de edición no se refresca.
- Probar rollback en clon, verificar que recupera código, claves, datos y las imágenes originales; los cambios posteriores se guardan aparte y no se aplican automáticamente.

## Validación 0.3.0-beta.1

Seguir ACTUALIZACION.md, apartado 4; probar en VM de laboratorio antes de publicar. 19 pruebas unitarias y de integración simulada; bloqueo real, Docker, restauración y Ubuntu 26.04 pendientes.

## Validación 0.4.0-beta.1

27 pruebas Python (19 heredadas, 8 nuevas) superadas, incluyendo migración de BD antigua, login por correo/usuario, revocación, vector TOTP y protección de reutilización, recuperación, zona auto/manual, nuevas páginas, deduplicación de avisos y perfiles/vencimiento simulados. Sintaxis Bash y YAML revisadas. Pruebas reales pendientes: actualización y rollback Docker, handshake UDP, bloqueo/renovación con tráfico, SMTP, GPG con volúmenes reales, temporizador y restauración en clon, Ubuntu 26.04. Ver guía de actualización.

## Validación 0.6.0-beta.2

- VM clonada con Docker existente y un servicio de prueba en TCP 80/443. Confirmar que `local` recomienda puerto alternativo; probar conflicto TCP/UDP y red solapada sin detener servicios. Confirmar estado del contenedor original antes/después.
- Probar las cuatro modalidades, incluido certificado propio, acceso desde navegador con CA local verificada, 2FA, rechazo de CA equivocada, restricción IP y reinicio de Caddy con CA persistente. Comprobar que 80/443 no se publican en modos local/custom y panel no expone HTTP.
- CI ejecutará `tests/compose-check.sh`: renderiza los cuatro modelos Compose y valida los Caddyfiles en un contenedor sin red. No sustituye pruebas reales de TLS, de Ubuntu ni de WireGuard. El workflow publica automáticamente después de controles; revisar asset y versiones en el panel.
- Actualizar clon de beta.1; confirmar modo, certificados y datos intactos; hacer rollback, verificar versiones y persistencia. No probar primero en un servidor crítico.
