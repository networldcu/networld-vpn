# NETWORLD VPN — Actualización acumulativa a 0.7.0-beta.2

Beta para laboratorio. Se admiten 0.4.0-beta.1, 0.5.0-beta.1 y 0.6.0-beta.1 a beta.7 y 0.7.0-beta.1 como orígenes directos (ver manifiesto upgrade-compatibility.json). Para 0.3 o anteriores, migrar primero por las rutas históricas hasta 0.4. No editar VERSION. Conserva usuario, correo, contraseña, TOTP, sesiones, peers, claves, estadísticas, cuotas, perfiles, SMTP, certificados y configuración existente. No cambia reglas de NAT ni firewall. No se promete continuidad de sesiones ante cualquier circunstancia; tener códigos de recuperación disponibles. Haz un snapshot y prueba en un clon. El ZIP entregado localmente es de fuentes: compila localmente. El ZIP generado en GitHub contiene `release-images.json` con los digests publicados y descarga las imágenes. No hay cambio de versión automático. Esta RC sigue pendiente de auditorías y pruebas reales. No instalar en producción ni promover un kit fuente a release auditado.

## 1. Preparar

```bash
cd /opt/networld-vpn
cat VERSION
docker compose ps
bash scripts/verify.sh
df -h /opt /root /var/lib/docker
timedatectl
```

Verificar que la versión instalada está en el manifiesto. Conservar un snapshot, respaldos y códigos de recuperación 2FA. Registrar totales, claves públicas, perfiles y versión. No compartir secretos. Hay interrupción temporal durante la copia fría y recreación, pero la descarga o construcción se realiza antes de detener contenedores. No ejecutar `install.sh` sobre la instancia.

## 2. Actualizar desde el ZIP local (sin esperar GitHub)

Subir el ZIP y SHA-256 a `/root/` por un medio autorizado. Ejecutar como root:

```bash
cd /root
sha256sum -c networld-vpn-0.7.0-beta.2.zip.sha256
unzip networld-vpn-0.7.0-beta.2.zip
cd networld-vpn-0.7.0-beta.2
# Revisar opcionalmente: cat upgrade.sh
```

Si el hash no coincide, detenerse. Ejecutar `bash upgrade.sh` y escribir `UPGRADE`. Se guardan etiquetas de las imágenes anteriores, código, .env y volúmenes de panel y agente. Se conservan los volúmenes Caddy y el directorio de exportación de respaldos. Guardar la ruta de respaldo que imprime. Si falla durante la preparación, no ejecutar a ciegas otra vez; verificar el estado y los directorios. Si falta `complete` o el directorio activo, usar snapshot o recuperación manual.

## 3. Alternativa: actualización desde GitHub

Solo después de publicar el release y hacer públicas las cuatro imágenes, siguiendo [GITHUB.md](GITHUB.md). Descargar el bootstrap de esa versión y revisar antes de ejecutar. Usar el bootstrap de esta nueva versión para evitar el visor obligatorio del bootstrap anterior.

```bash
cd /root
curl -fL --proto '=https' --proto-redir '=https' https://github.com/networldcu/networld-vpn/releases/download/v0.7.0-beta.2/networld-vpn-0.7.0-beta.2.bootstrap.sh -o nwv-bootstrap-07.sh
# Opcional: revisar nwv-bootstrap-07.sh antes de ejecutar
bash nwv-bootstrap-07.sh 0.7.0-beta.2 upgrade
```

Confirmar `PROCEED` directamente (sin visor obligatorio) tras verificar la procedencia del release y `UPGRADE` para iniciar. El bootstrap comprueba el SHA-256 del ZIP y su estructura. El manifiesto fija los digests de las cuatro imágenes. Si una descarga falla, el actualizador no detiene el stack. No usar credenciales de GitHub en servidores de usuarios. El SHA-256 publicado junto al ZIP no constituye firma independiente. Los bootstrap de beta.7 y anteriores no reconocen RC. Descarga el bootstrap nuevo; el panel RC muestra comandos separados de descarga y ejecución. Verificar las notas de la versión objetivo primero.

## 4. Verificar

```bash
cd /opt/networld-vpn
cat VERSION
docker compose ps
bash scripts/verify.sh
docker compose logs --tail=60 agent panel
```

Esperado: `0.7.0-beta.2`, panel y agente healthy, Agent socket OK: True, History OK: True, Quotas OK: True. Iniciar sesión con usuario/correo actual, contraseña y 2FA si activado. Revisar datos y Administración → Actualizaciones. Si se usó GHCR:

```bash
grep -E '^NWV_(AGENT|PANEL)_IMAGE=' .env
docker compose images
```

Deben aparecer referencias `ghcr.io/networldcu/...@sha256:...`. Si se usó el ZIP local no se esperan esas variables. Seleccionar Beta + RC + estable o Solo estable, pulsar Buscar actualizaciones. Si el release todavía no es público, la consulta puede fallar; no equivale a estar actualizado. El panel solo presenta el comando si el release declara compatibilidad con la versión instalada. Un release sin metadatos se muestra como ruta no confirmada. La consulta se limita a los 100 releases más recientes; no descarga ni ejecuta imágenes desde web. Validar 2FA, estadísticas, cuotas y respaldos. La conectividad externa UDP sigue pendiente en el laboratorio.

## 5. Rollback a la versión de origen

Usar la ruta real impresa por el actualizador, con marcador `complete` y etiquetas de imagen intactas. No limpiar imágenes ni respaldos mientras se valida. Si está activo el temporizador de respaldo, detenerlo:

```bash
cd /opt/networld-vpn
bash scripts/backup-schedule.sh disable
```

Después, reemplazar el ejemplo por la ruta efectiva:

```bash
bash /opt/networld-vpn/scripts/rollback.sh /root/networld-vpn-upgrade-YYYYMMDDTHHMMSSZ
```

Confirmar `ROLLBACK`. El script detiene el stack, conserva el estado nuevo en un directorio aparte, restaura ambos volúmenes, código e imágenes de la versión realmente instalada antes de actualizar y vuelve a iniciar. Los cambios posteriores no quedan activos. Comprobar `cat /opt/networld-vpn/VERSION`, `docker compose ps` y `bash scripts/verify.sh`. Revisar posibles credenciales revocadas que se recuperen del backup; reactivar el temporizador si corresponde. El rollback de RC.1 en Docker real sigue pendiente de pruebas; conservar snapshot.

## 6. Operaciones adicionales

[Instalación y desinstalación](INSTALACION.md), [respaldos cifrados](RESPALDOS.md), [administración y recuperación de cuenta](ADMINISTRACION.md) (guía histórica 0.4, usar secciones 4–6 solamente), [cuotas](CUOTAS.md), [publicación](GITHUB.md). No eliminar volúmenes ni ejecutar `docker system prune` durante la validación.

## 7. Pruebas de regresión

1. Verificar que versión instalada es 0.7.0-beta.2 y el agente está healthy. Abrir dashboard, mantener visible y comprobar que consulta y muestra del agente avanzan. Crear tráfico autorizado de prueba durante 20–30 s. Comparar contadores actuales en bytes con `docker compose exec -T agent wg show wg0 transfer`. Este comando muestra claves públicas y contadores; no publicar la salida completa si contiene información de clientes. El acumulado se actualiza por muestreo y el redondeo de GiB puede ocultar cambios pequeños. Verificar tasas, gráfica, pausa/reanudación y muestras obsoletas.
2. Ir a Peers → Portal, habilitar dos peers de prueba, usar dos sesiones privadas separadas; comprobar aislamiento, cuotas e historial. Regenerar clave de uno, comprobar rechazo de clave anterior y sesión antigua; revocar y eliminar un peer de prueba. Ver [PORTAL.md](PORTAL.md).
3. Restablecer cuota de un peer de prueba. Abrir Registros, filtrar por nombre, categoría Cuotas, comprobar bytes anteriores que reportó el agente, hora local y CSV. Los eventos anteriores no contienen detalle nuevo salvo los datos recuperables del historial de cuotas. Retención de auditoría local es opcional; no activar eliminación durante pruebas si se quiere conservar registros.
4. Comprobar 2FA, favicon, configuración TLS y RouterOS. Si se usa ACL, validar que un origen no autorizado no accede a administración aunque el portal esté habilitado para él.
5. Confirmar bootstrap sin visor automático usando el script nuevo descargado para esta versión. Prueba de instalación limpia solo en VM desechable; el bootstrap exige PROCEED.
6. Probar rollback en un clon, no en producción. Las migraciones SQLite son aditivas; el rollback restaura volúmenes preactualización y pierde los cambios posteriores. Revisar credenciales del portal restauradas en copias de esta versión o posteriores.

## 8. Validaciones nuevas

1. Abrir dashboard en escritorio y móvil, tema claro y oscuro. Confirmar logo oficial y favicon, separación de las cuatro tarjetas, cuotas antes del tráfico y ausencia de desplazamiento horizontal.
2. Con peers de prueba con cuota combinada, subida, descarga y sin límite, comparar tarjetas y ranking con Cuotas. El porcentaje mostrado corresponde al límite más utilizado (no sumar límites solapados). La barra se limita a 100 %, pero el número puede superar 100 %. Aviso 80 %, crítico 90 %, agotado al 100 % o bloqueo informado por el agente. No cambia la política de bloqueo.
3. Pulsar tarjetas y verificar filtros. Comprobar renovaciones ordenadas y distinguir vencidos/suspendidos. Con muestras no recientes, verificar estado sin confirmar, no ceros ficticios.
4. Expandir Tráfico instantáneo y esperar dos actualizaciones de 5 segundos: el bloque debe seguir abierto. Cerrarlo; al recargar empieza plegado.
5. Abrir portal con dos claves distintas: comprobar logo/favicon, cuota restante, avisos e independencia. Validar revocación previa y ACL administrativa.
6. Mantener el snapshot hasta verificar ambos servidores. No se añaden cambios al motor de cuotas ni al esquema SQLite; las copias anteriores siguen siendo necesarias.

## 9. Comprobaciones específicas de beta.6

- Probar en clones separados de los orígenes admitidos, incluido el servidor antiguo. El nuevo código inicializa esquemas SQLite aditivos al arrancar (no descarga ni ejecuta las versiones intermedias). La copia fría se verifica antes de sustituir el directorio activo. El historial `upgrade-history.tsv` queda en `/opt/networld-vpn/`, con fecha, origen, destino y ruta del backup. Si hay fallo antes de cambiar el directorio, puede haber quedado el stack detenido: revisar snapshot y mensaje, no repetir a ciegas.
- Antes de publicar, probar rollback completo a cada origen en un clon. Si el directorio activo no coincide con el destino guardado, el rollback se niega a sobrescribirlo; usar snapshot o recuperación manual. El rollback anterior a beta.6 requiere el script correspondiente al respaldo.
- Probar cuotas base y bonos por separado; editar límites sin perder consumo, renovar de forma anticipada, comprobar caducidad de bonos al renovar y sincronización de perfiles masivos.
- Probar ajustes de servicio, avisos, portal con dos peers y revocación durante la actualización.
- La restauración de backup normal sigue siendo de la misma versión/configuración; no confundir con migración acumulativa.

## 0.6.0-beta.7: verificación posterior

El agente reconstruye `lifetime_totals` de SQLite al iniciar, desde el histórico original, de forma transaccional. No elimina consumos ni altera bases de cuota. En históricos grandes la primera puesta en marcha puede tardar más: no reiniciar a ciegas. Comprueba contenedores, cifras exactas y límites activos. Ejecuta `bash scripts/maintenance.sh check` y comprueba los tres indicadores: integridad, permisos y coincidencia de totales. Si una comprobación falla, conserva el respaldo, evita cambios de cuotas hasta diagnosticar y usa el procedimiento de rollback del kit. El nuevo historial web solo muestra actualizaciones completadas (hasta 100) sin rutas privadas.

## Cambios beta.2

El addon Pi-hole no se activa en una actualización existente. Después de validar el núcleo, seguir [PIHOLE.md](PIHOLE.md). Los peers existentes conservan DNS, claves y sesiones del portal. Los tokens históricos solo se guardaban como hash y no se recuperan; rotarlos individualmente si se desea exportarlos. Antes de rollback a una versión anterior, desactivar Pi-hole de forma segura según la guía, conservando el volumen. Los archivos y QR nuevos pueden contener credenciales del portal: mantenerlos confidenciales.

## Nota de seguridad R1 (0.7.0-beta.2)

Pi-hole sigue siendo opcional. Solo se habilita desde un ZIP publicado con digest auditado en `release-images.json`; no se permite usar directamente la imagen oficial vulnerable ni un tag mutable. Consultar [PIHOLE.md](PIHOLE.md). Antes de actualizar o revertir el núcleo, desactivar el addon siguiendo esa guía y reconfigurar todos los clientes afectados. Conservar Teleporter y respaldo cifrado.
