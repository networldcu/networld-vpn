# Procedimiento vigente — 0.7.0-beta.4 R4 (DEV)

Mantener PROD en beta.3. Verificar Tests, Security audit y Pi-hole audit de R4 antes de actualizar. Desde R3 (también R1 o R2), snapshot y respaldo frío verificado; no ejecutar en producción. Desde el directorio de descarga:

```bash
sha256sum -c networld-vpn-074-R4-SHA256.txt
unzip networld-vpn-0.7.0-beta.4-r4.zip
cd networld-vpn-0.7.0-beta.4-r4
bash upgrade.sh --revision
```

Confirmar UPGRADE. Después `cd /opt/networld-vpn`, `cat VERSION REVISION`, `docker compose ps`, `bash scripts/verify.sh --strict`, `bash scripts/maintenance.sh status`, `bash scripts/pihole.sh status`. Si se usa control de contraseña, ejecutar `bash scripts/pihole.sh control-enable` y confirmar CONTROL; debe comprobar el grupo, socket y permisos. No modificar `.env` a mano. Verificar el acceso al portal, todas sus vistas, paginación y permisos. Probar el cambio de contraseña Pi-hole en ventana de mantenimiento; confirmar login y DNS, así como recolección de estadísticas si está habilitada.

Rollback: desde una consola independiente de VPN, conservar respaldos y snapshot; si control activo, `bash scripts/pihole.sh control-disable` antes de aplicar el procedimiento de rollback que se detalla abajo. Un rollback puede perder consumo posterior al respaldo; probar en clon antes. No recuperar volúmenes en caliente. Si se cambió la contraseña en R4, la nueva sintaxis entre comillas simples de `.env` no la interpreta el lector de estadísticas anterior; una restauración completa del respaldo R3 recupera su configuración anterior. No eliminar ni cambiar archivos manualmente. Conservar el respaldo cifrado y su frase de paso fuera del servidor.

## Histórico R3 y versiones previas (no ejecutar como procedimiento R4)

# Actualización vigente: 0.7.0-beta.4 R3 (DEV)

**No actualizar hasta que Tests y ambas auditorías de R3 estén verdes.** Desde R1 validada se admite transición directa a R3; si ya se instaló R2, también se admite R2 → R3. No es necesario instalar R2 fallida. Realizar snapshot y respaldo frío verificado antes de la actualización. Desde el directorio con el ZIP y TXT:

```bash
sha256sum -c networld-vpn-074-R3-SHA256.txt
unzip networld-vpn-0.7.0-beta.4-r3.zip
cd networld-vpn-0.7.0-beta.4-r3
bash upgrade.sh --revision
```

Confirmar UPGRADE. Guardar ruta de respaldo. Después ejecutar desde `/opt/networld-vpn`: `cat VERSION REVISION`, `docker compose ps`, `bash scripts/maintenance.sh status`, `bash scripts/verify.sh --strict`, `bash scripts/maintenance.sh check` y, si está instalado, `bash scripts/pihole.sh status`. Confirmar R3 y conservación de datos. Probar copia caliente solo en laboratorio. Si falla, no repetir a ciegas. Para rollback, seguir el procedimiento de abajo usando **el respaldo creado al instalar R3**, no otro. Desactivar timers y broker que estén activos antes de restaurar, tener presente que se perderán cambios posteriores al respaldo. Reactivar solo los servicios previamente habilitados tras comprobar recuperación.

---

## Histórico R2 (no ejecutar sus pasos de instalación para R3)

# NETWORLD VPN — Actualización a 0.7.0-beta.4 R2 (DEV)

**Procedimiento vigente:** R1 → R2 con `--revision`. No ejecutar esta revisión en PROD. Desde beta.3 u otras versiones admitidas por el manifiesto, el modo normal sin flag es técnicamente admitido, pero debe probarse en otra VM antes de distribuir. Desde beta.4 initial, instalar primero R1. Mantener copia de R1, snapshot, respaldo cifrado en frío y consola independiente de la VPN. No desactivar Pi-hole ni cambiar la CA.

```bash
sha256sum -c networld-vpn-074-R2-SHA256.txt
unzip networld-vpn-0.7.0-beta.4-r2.zip
cd networld-vpn-0.7.0-beta.4-r2
bash upgrade.sh --revision
```

Confirmar `UPGRADE`. Guardar la ruta exacta del nuevo respaldo de actualización. Verificar:

```bash
cd /opt/networld-vpn
cat VERSION REVISION
docker compose ps
bash scripts/maintenance.sh status
bash scripts/verify.sh --strict
bash scripts/maintenance.sh check
bash scripts/pihole.sh status # solo si está instalado
```

Confirmar en navegador peers, cuotas, CA y HTTPS privado, estadísticas y portal. No habilitar modos experimentales hasta superar la actualización. R2 no modifica `.env` de R1 salvo la lógica idempotente heredada de migración, ni cambia el digest Pi-hole ni el certificado existente. No elimina red/volúmenes.

### Recuperación / rollback R2 → R1

Si falla: no repetir el actualizador a ciegas; preservar snapshot y ruta de respaldo. Comprobar contenedores y bloqueo. Si fue posible recuperar servicios sin restaurar datos, usar `recover-upgrade.sh` según documentación R1. Para rollback deliberado, desde consola independiente, deshabilitar timers de copias y de verificación si están activos, y los timers nuevos (solo si se habilitaron): `bash scripts/pihole-cert-schedule.sh disable` y `bash scripts/pihole-summary-schedule.sh disable`. Deshabilitar broker Pi-hole si activo con `bash scripts/pihole.sh control-disable`. Ejecutar `bash scripts/rollback.sh /root/networld-vpn-upgrade-FECHA` sustituyendo la ruta por **la copia creada en R1 → R2**, confirmar ROLLBACK. El script guarda el estado posterior por separado pero al restaurar se pierden los cambios posteriores a esa copia. No automatizamos restauración destructiva tras reanudar tráfico. Verificar VERSION/REVISION, servicios, DNS, HTTPS, cuotas y CA; reactivar únicamente timers y broker que estaban habilitados. Si falla rollback usar snapshot de laboratorio. Conservar ambos kits.

---

## Referencia histórica R1 y detalles de actualización acumulativa

# NETWORLD VPN — Actualización acumulativa a 0.7.0-beta.4

**Procedimiento vigente beta.4 R1 (solo DEV):** desde beta.4 initial ejecutar `bash upgrade.sh --revision`; desde beta.3 R2 u otro origen admitido, `bash upgrade.sh` sin flag. Snapshot y respaldo cifrado previos, consola independiente de la VPN. No desactivar Pi-hole. Ver `REVISION-074-R1.md`.

```bash
sha256sum -c networld-vpn-074-R1-SHA256.txt
unzip networld-vpn-0.7.0-beta.4-r1.zip
cd networld-vpn-0.7.0-beta.4-r1
bash upgrade.sh --revision
```

Confirmar `UPGRADE`. El proceso valida la red del addon en el entorno de preparación antes de parar los servicios: comprueba propietario, subred, gateway y endpoints ajenos; añade `NWV_PIHOLE_AGENT_IP` derivado, conservando la IP de Pi-hole. No borra ni recrea deliberadamente el bridge. Tras la parada inicia primero Pi-hole y después el núcleo. La CA exportada se conserva durante la actualización y solo se reemplaza tras validar el HTTPS y la huella. Si falla, no repetir a ciegas ni eliminar la red o el lock. Consultar ruta de recuperación impresa.

Verificar:

```bash
cd /opt/networld-vpn
cat VERSION REVISION
docker compose ps
bash scripts/maintenance.sh status
bash scripts/verify.sh --strict
bash scripts/maintenance.sh check
bash scripts/pihole.sh status  # si el addon está activo
```

Si se desea cerrar un intento anterior que quedó en `failed` y el sistema ya está recuperado, ejecutar `bash scripts/recover-upgrade.sh /root/networld-vpn-upgrade-FECHA` con su ruta exacta. Requiere respaldo completo, intento pendiente y coincidencia de versión/revisión cuando consta en el respaldo. Ejecuta verificaciones estrictas y exportación de CA si procede, sin restaurar ni cambiar datos. Registra `recovered` respecto al código instalado en ese momento; mantiene la fila original `failed` en el TSV. En la UI aparece el último estado del intento. No significa que la actualización original hubiera terminado sin error.

Rollback de R1 a initial: usar exclusivamente el respaldo generado por `upgrade.sh --revision`, desactivar los timers y el broker según los pasos históricos, confirmar ROLLBACK. La red se conserva y el script arranca primero Pi-hole incluso si vuelve a la configuración antigua. Perderá cambios posteriores al respaldo; el estado nuevo se guarda aparte. No ejecutar rollback para corregir solo un diagnóstico. Si falla, recuperar snapshot de laboratorio. Los apartados inferiores son históricos, no pasos adicionales.

Beta para laboratorio. Se admiten 0.4.0-beta.1, 0.5.0-beta.1 y 0.6.0-beta.1 a beta.7 y 0.7.0-beta.1, beta.2 y beta.3 como orígenes directos (ver manifiesto upgrade-compatibility.json). Para 0.3 o anteriores, migrar primero por las rutas históricas hasta 0.4. No editar VERSION. Conserva usuario, correo, contraseña, TOTP, sesiones, peers, claves, estadísticas, cuotas, perfiles, SMTP, certificados y configuración existente. No cambia reglas de NAT/firewall del anfitrión; las ACL nuevas operan dentro del agente. No se promete continuidad de sesiones ante cualquier circunstancia; tener códigos de recuperación disponibles. Haz un snapshot y prueba en un clon. El ZIP entregado localmente es de fuentes: compila localmente. El ZIP generado en GitHub contiene `release-images.json` con los digests publicados y descarga las imágenes. No hay cambio de versión automático. Esta beta sigue pendiente de auditorías y pruebas reales. No instalar en producción ni promover un kit fuente a release auditado.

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
sha256sum -c networld-vpn-074-SHA256.txt # Kit fuente entregado; para release usar su .zip.sha256 o -SHA256.txt
unzip networld-vpn-0.7.0-beta.4.zip
cd networld-vpn-0.7.0-beta.4
# Revisar opcionalmente: cat upgrade.sh
```

Si el hash no coincide, detenerse. Ejecutar `bash upgrade.sh` y escribir `UPGRADE`. Se guardan etiquetas de las imágenes anteriores, código, .env y volúmenes de panel y agente. Se conservan los volúmenes Caddy y el directorio de exportación de respaldos. Guardar la ruta de respaldo que imprime. Si falla durante la preparación, no ejecutar a ciegas otra vez; verificar el estado y los directorios. Si falta `complete` o el directorio activo, usar snapshot o recuperación manual.

## 3. Alternativa: actualización desde GitHub

Solo después de publicar el release y hacer públicas las cuatro imágenes, siguiendo [GITHUB.md](GITHUB.md). Descargar el bootstrap de esa versión y revisar antes de ejecutar. Usar el bootstrap de esta nueva versión para evitar el visor obligatorio del bootstrap anterior.

```bash
cd /root
curl -fL --proto '=https' --proto-redir '=https' https://github.com/networldcu/networld-vpn/releases/download/v0.7.0-beta.4/networld-vpn-0.7.0-beta.4.bootstrap.sh -o nwv-bootstrap-07.sh
# Opcional: revisar nwv-bootstrap-07.sh antes de ejecutar
bash nwv-bootstrap-07.sh 0.7.0-beta.4 upgrade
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

Esperado: `0.7.0-beta.4`, panel y agente healthy, Agent socket OK: True, History OK: True, Quotas OK: True. Iniciar sesión con usuario/correo actual, contraseña y 2FA si activado. Revisar datos y Administración → Actualizaciones. Si se usó GHCR:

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

1. Verificar que versión instalada es 0.7.0-beta.3 y el agente está healthy. Abrir dashboard, mantener visible y comprobar que consulta y muestra del agente avanzan. Crear tráfico autorizado de prueba durante 20–30 s. Comparar contadores actuales en bytes con `docker compose exec -T agent wg show wg0 transfer`. Este comando muestra claves públicas y contadores; no publicar la salida completa si contiene información de clientes. El acumulado se actualiza por muestreo y el redondeo de GiB puede ocultar cambios pequeños. Verificar tasas, gráfica, pausa/reanudación y muestras obsoletas.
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

## Cambios heredados de beta.2

El addon Pi-hole no se activa en una actualización existente. Después de validar el núcleo, seguir [PIHOLE.md](PIHOLE.md). Los peers existentes conservan DNS, claves y sesiones del portal. Los tokens históricos solo se guardaban como hash y no se recuperan; rotarlos individualmente si se desea exportarlos. El rollback desde beta.3 a beta.2 con el addon activo está implementado cuando el estado del addon coincide; requiere validación en clon. Los archivos y QR nuevos pueden contener credenciales del portal: mantenerlos confidenciales.

## Nota de seguridad heredada de beta.2 R1

Pi-hole sigue siendo opcional. Solo se habilita desde un ZIP publicado con digest auditado en `release-images.json`; no se permite usar directamente la imagen oficial vulnerable ni un tag mutable. Consultar [PIHOLE.md](PIHOLE.md). La actualización desde beta.2 conserva el addon activo, sus datos y su digest. Para rollback a beta.2 desde un respaldo de beta.3, el estado del addon debe coincidir. Conservar Teleporter y respaldo cifrado.

## Beta.3 original → Beta.3 R1 (solo laboratorio)

Desde un clon aislado con snapshot y respaldo cifrado, subir ZIP R1 y TXT; `sha256sum -c networld-vpn-073-R1-SHA256.txt`, extraer a un directorio separado, entrar en `networld-vpn-0.7.0-beta.3-r1` y ejecutar `bash upgrade.sh --revision`. Confirmar UPGRADE. No desactivar Pi-hole. El modo revisado se admite únicamente si el origen tiene VERSION beta.3 y no tiene REVISION, y el kit tiene R1. Para beta.2 utilizar `bash upgrade.sh` sin flag. Tras actualizar: `cd /opt/networld-vpn; cat VERSION REVISION; docker compose ps; bash scripts/verify.sh; bash scripts/maintenance.sh check; bash scripts/pihole.sh status`. Revisar el respaldo impreso por upgrade. Para rollback, desactivar el broker con `bash scripts/pihole.sh control-disable` si se habilitó, y usar el comando `scripts/rollback.sh` con la ruta exacta impresa por upgrade. Restaurar snapshot si falla la migración; no repetir a ciegas. R1 no es un nuevo SemVer: la detección automática no ofrece una revisión de la misma versión. Al publicar posteriormente el tag oficial se conservará VERSION beta.3.

## Beta.3 R1 → R2 (también beta.3 original → R2)

Kit fuente exclusivamente de laboratorio. Verificar el ZIP con `sha256sum -c networld-vpn-073-R2-SHA256.txt`, extraer a un directorio nuevo y ejecutar `bash upgrade.sh --revision` desde `networld-vpn-0.7.0-beta.3-r2`, con snapshot y respaldo cifrado previos, acceso independiente de la VPN y ventana de mantenimiento. Confirmar `UPGRADE`. No desactivar Pi-hole. Este modo solo admite los orígenes beta.3 original o R1; las versiones anteriores soportadas usan `bash upgrade.sh` sin flag. El archivo REVISION pasa a R2; VERSION sigue en 0.7.0-beta.3. El actualizador no regenera certificados o peers y vuelve a exportar la CA verificada si HTTPS privado está activo. Si falla esa exportación, el panel no ofrece una CA antigua; ejecutar `bash scripts/pihole.sh setup` para completar. No se vuelve a generar el registro DNS durante la actualización para evitar cambios inesperados en instalaciones existentes.

Verificar: `cd /opt/networld-vpn; cat VERSION REVISION; docker compose ps; bash scripts/verify.sh; bash scripts/maintenance.sh check; bash scripts/pihole.sh status`. Confirmar URL privada, acceso permitido/denegado, CA, contraseña desde panel, Pi-hole y clientes previos. Para R1 ya configurada, `bash scripts/pihole.sh setup` verifica/añade el registro existente y habilita la descarga CA; no debe requerir repetir `https-enable`.

Rollback de revisión: conservar la ruta exacta impresa por el actualizador y sus archivos source-version, target-version, source-revision, target-revision y volúmenes. Si el broker está activo ejecutar `bash scripts/pihole.sh control-disable` (y desactivar el timer de respaldo si está activo según el script). Ejecutar desde la instalación R2 `bash scripts/rollback.sh /root/networld-vpn-upgrade-<fecha-impresa>` con la ruta real; confirmar `ROLLBACK`. Se pierden cambios posteriores; verificar versión, revisión, clientes, DNS y HTTPS, y reactivar el broker solo si lo desea. Si falla, usar el snapshot de laboratorio y no repetir a ciegas. No existe rollback completamente automático para todos los errores. Las revisiones no se detectan mediante el canal SemVer del panel.

## Beta.4: comprobación estricta y recuperación

El actualizador comprueba el espacio de /opt y /root antes de parar servicios (umbral mínimo estimado, comprobar Docker y volúmenes aparte). Después de iniciar el nuevo stack ejecuta `bash scripts/verify.sh --strict`: forwarding, agente/histórico/cuotas, HTTPS con validación TLS, integridad/permisos SQLite, contabilidad y DNS UDP/TCP si corresponde. HTTPS local es bloqueante en modos Caddy/local/custom; DNS normal se informa sin bloquear en esos modos por NAT reflection. En modo external, HTTPS por DNS debe funcionar. HTTP 403 no se acepta por defecto: solo si una allowlist conocida excluye al host, autorizar explícitamente `NWV_VERIFY_ALLOW_403=1 bash upgrade.sh` (no desactiva TLS; verificar HTTP 200 desde una IP autorizada).

Si falla la preparación no se detiene el stack. Si falla la instantánea se intenta restaurar las etiquetas locales previas y reiniciar el stack original. Tras el cambio de código no se restaura automáticamente una instantánea de datos: podría haber tráfico o cambios nuevos. El error indica fase y ruta. No repetir a ciegas. Desde beta.4 activa, revisar `docker compose ps`, `bash scripts/verify.sh --strict`, `bash scripts/maintenance.sh history` y el respaldo indicado. Si procede rollback, desactivar los temporizadores de copias y el broker Pi-hole según documentación, usar `bash scripts/rollback.sh /root/networld-vpn-upgrade-FECHA` con la ruta real y confirmar `ROLLBACK`; guarda los datos nuevos en un directorio separado. Reactivar los servicios optativos si corresponde. Si no existe el directorio activo o el respaldo no está completo, recuperar el snapshot. No se ofrece garantía de rollback automático universal.

Los intentos posteriores a confirmación UPGRADE se anotan en `/var/lib/networld-vpn/upgrade-attempts.tsv`; los informes sanitizados muestran fase/estado, no rutas privadas. Señales abruptas y fallos previos a confirmar pueden no registrarse.
