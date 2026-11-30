# NETWORLD VPN 0.7.0-beta.3 R2 — informe técnico

Estado: kit de fuentes DEV. No es un release oficial. Base: beta.3 R1. VERSION no cambia; REVISION=R2. No se modificaron las dependencias, el motor de cuotas, las reglas ACL del agente ni las excepciones temporales de seguridad. No se realizaron cambios remotos.

## Implementado

- DNS privado de Pi-hole: usa CLI FTL `--config dns.hosts` con JSON según documentación oficial, conserva otros hosts, rechaza colisiones con hosts/CNAME, verifica una respuesta A exacta mediante dig desde el contenedor; si falla intenta restaurar el estado anterior si la lista no cambió. No efectuar ediciones DNS concurrentes durante setup. HTTPS permanece activo si falla el paso DNS/CA; se conserva acceso de recuperación.
- Descarga de CA pública en `/services/pihole/ca`: requiere sesión administrativa; el backend rechaza certificados que no sean CA, vencidos, archivos anómalos o con texto de clave privada; no se monta el volumen Pi-hole en el panel. El anfitrión exporta únicamente certificado público después de comprobar TLS real contra nombre/destino, nunca exporta claves privadas. Se invalida exportación derivada en restore/rollback/upgrade y se vuelve a exportar cuando corresponde. La huella es SHA-256 del certificado DER, no del archivo PEM.
- Primer peer administrativo opcional (solo lista vacía, solicitado en consola): claves WireGuard y portal, DNS Pi-hole, ruta dividida al gateway /32, permiso de administración asociado a clave pública. El panel permite llegar a configuración/QR desde la lista de peers autorizados. Sin claves nuevas en actualizaciones. Si el agente no confirma, inspeccionar el peer antes de confiar en el acceso; no repetir creando duplicados.
- Instalador inicial ejecuta las opciones de Pi-hole, HTTPS, primer peer y control de contraseña en un flujo. Resumen final de URLs y huella. Se han traducido preguntas principales al formato ES/EN; algunos mensajes de herramientas externas y errores heredados siguen en inglés. No se promete localización integral de todas las salidas.
- Actualización de R1 (o beta.3 original) a R2 mediante `--revision`; rollback valida origen/destino. No altera certificados ni registros DNS existentes durante upgrade; `pihole.sh setup` completa configuración de R1. El broker admite R1/R2 sin permisos nuevos.
- Prueba nueva DEV: archivo opcional y excluido de Git `dev-pihole-release.json` con el manifest del release beta.2 obtenido del ZIP oficial verificado. Se vuelve a auditar el digest en ambas arquitecturas. El manifest oficial beta.3 prevalece; no hay fallback a tags mutables o imagen sin auditar.

## Evidencia local

`python -m pytest -q tests`: 131 passed in 21.09s (124 heredadas + 7 nuevas). Las nuevas cubren conservación/colisiones DNS, idempotencia, recuperación ante respuesta incorrecta, autenticación y validación de CA, creación inicial sin duplicados y autorización/portal, revisión y manifiesto DEV. Docker/FTL/iptables simulados o ausentes en estas pruebas. Sintaxis Bash y `git diff --cached --check` verificados. No se hizo auditoría real de imágenes ni se ejecutó Docker, WireGuard, systemd o un Ubuntu limpio. Los informes previos y la validación de R1 no certifican R2.

## Pendientes antes de publicar

1. Tests, Security audit y Pi-hole optional addon audit en el commit DEV exacto. No crear tag ni ejecutar release en DEV.
2. Actualizar clon R1 con Pi-hole activo: validar conservación de datos/CA/peer, descarga autenticada, password-control y rollback.
3. VM limpia Ubuntu 24.04: prueba sin Pi-hole, y VM limpia con manifest DEV y Pi-hole. Confirmar instalación de dependencias, registro A local sin conflictos, dig real, exportación CA, primer peer, acceso desde peer autorizado, rechazo desde no autorizado/fuera de VPN, resolución DNS normal, cambio de contraseña, respaldos. Repetir en Ubuntu 26.04 y ARM64 cuando estén disponibles. El cliente debe importar perfil y CA verificada; DNS/NAT externos siguen siendo manuales.
4. Tras aprobación, promover el commit exacto a PROD, repetir todas las auditorías y ensayo de release, comprobar 4 paquetes públicos y 8 escaneos/SBOM. Solo entonces crear tag. No extender las excepciones de Debian ni su vencimiento.
