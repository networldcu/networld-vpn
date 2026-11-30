# NETWORLD VPN 0.7.0-beta.4 R2 — informe DEV

Base: ZIP R1 validado por el administrador (SHA-256 0cee18af75c090b0ea22f1acca8528ea94687db5a66b289772ef71d689cccba1). No cambios remotos. Se preservan agente, cuotas, PSK, firewall, configuración de redes, imagen Pi-hole, dependencias y política de excepciones. No se modifica el proceso de release oficial. Las excepciones siguen venciendo el 11 de diciembre de 2026; no se amplían. El kit es fuente, sin manifiesto oficial ni datos de laboratorio.

## Implementado

- R1 → R2: transición explícita conservando VERSION y datos. CSS con cache-busting de revisión.
- Respaldo cifrado online experimental manual. Pausa panel, mantiene agente/DNS/Caddy; API SQLite backup, comparación de archivos no SQLite, copia de metadatos, helper aislado y validación antes de publicar. No es un snapshot atómico de todos los volúmenes. Por defecto permanece copia fría. Si falla no se recurre automáticamente a frío. Panel puede quedar temporalmente indisponible y una interrupción del host puede requerir recuperación manual. No soporta todos los plugins/volúmenes ni todos los modos de privacidad de Pi-hole. Si no existe alguna DB requerida, falla. Retención adicional por antigüedad optativa. Restauración sigue requiriendo VERSION y .env idénticos. No se elimina esta protección.
- Certificado de servidor Pi-hole: verificación diaria opcional con CA actual, sin renovación ni rotación. Alertas a 30 días y ante fallo, muestra caduca a 48 horas. No se almacena nueva clave de firma.
- Estadísticas Pi-hole: consulta opcional del API v6 solo por TLS privado verificado, tres agregados, ningún cliente ni dominio consultado, contraseña solo en host, no se modifica retención de DNS. Si falta TLS, autenticación o esquema, sin muestra válida. No se implementa control de privacidad desde panel.
- Portal: accesos directos a cuota, consumo, renovaciones y eventos, estilo móvil y textos nuevos ES/EN. Sin cambios de autenticación o cálculo de cuotas. No equivale al rediseño integral ni a completar todos los textos históricos.
- Nuevas pruebas de regresión y workflow DEV con snapshot real del núcleo y navegador Chromium. Se conservaron las pruebas R1 de red Docker.

## Resultados locales

165 pruebas pytest de la suite principal (155 heredadas + 10 nuevas). Prueba Chromium real adicional con HTML del portal generado por TestClient y datos sintéticos: 1 aprobada. No es un E2E conectado a contenedores reales. No Docker, WireGuard, Pi-hole, Trivy ni GitHub Actions ejecutados aquí; las pruebas de TLS/API usan dobles de prueba y formato de respuesta documentado, no servidor Pi-hole real. No hay nueva auditoría de imágenes. La integración Docker añadida prueba copia de volúmenes del núcleo con agente activo; queda pendiente validar el respaldo completo Caddy/Pi-hole en el laboratorio. Se comprobaron sintaxis Bash, Python, YAML y ZIP.

## Pendiente explícito

Renovación automática y transición de CA (firmante antiguo no conservado); actualización independiente auditada de imagen Pi-hole con migración y recuperación; rollback automático después de activar servicios (riesgo de perder tráfico); compatibilidad de restauración cuando .env difiere; rediseño integral, ayuda contextual global y traducciones históricas; pruebas E2E de navegador con red real; auditorías nuevas. No se debe promover a PROD ni prometer disponibilidad sin pruebas. La copia online no reemplaza el respaldo frío.

## Validación obligatoria

1. DEV: Tests, integración Docker, Chromium, auditoría principal, auditoría Pi-hole. Sin tags ni release. Confirmar revisión exacta.
2. Snapshot y copia fría verificada; actualizar R1 → R2 en laboratorio, conservar ruta de backup. Verificar red, todos los contenedores, HTTPS, CA, DNS TCP/UDP, peers y cuotas, histórico, portal y cancelación de mantenimiento.
3. Probar respaldo experimental con/sin Pi-hole; mantener peer conectado y comparar `docker inspect` StartedAt de agente y Pi-hole antes/después. Verificar que panel vuelve, comprobar backup cifrado, probar restauración **en clon desechable**. Confirmar claves, datos y consumo al instante capturado. Si falla, conservar copia fría, no activar modo en PROD.
4. Comprobar informe TLS actual, días, huella CA sin cambios, alertas y muestras caducadas. Probar resumen real de API, cierre de sesión y ausencia de nombres/IP/secretos en JSON exportado. Probar con privacidad alta; sin datos debe aparecer como tal, no inventar estadísticas.
5. Probar portal ES/EN y móvil. Probar rollback R2 → R1 con su backup específico y timers nuevos deshabilitados; comprobar datos restaurados y conservar la copia posterior por separado. No usar en servidor con tráfico real.

Consultar INSTALACION.md, ACTUALIZACION.md, RESPALDOS.md, PIHOLE.md y PUBLICAR-07.md. Mantener PROD beta.3.
