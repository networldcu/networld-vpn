# R4 — control de contraseña de administración Pi-hole

Esta es la contraseña de acceso al panel Pi-hole `/admin/`, no la del panel VPN ni del respaldo. R4 admite 12–128 caracteres ASCII: letras, números y `_ @ # ! % + = . , : ? -`; recomienda 16 o más. No se admiten espacios, comillas, barras inversas, dólar, Unicode ni saltos de línea: se mantiene un conjunto seguro compatible con Compose y lectores `.env`. Las nuevas contraseñas se guardan entre comillas simples en `.env` protegido; el lector de estadísticas R4 admite formato previo y nuevo. La contraseña no se muestra en logs ni se pasa en argumentos del broker. Mantener copias de `.env` privadas. No se cambia ninguna contraseña al actualizar. El respaldo conserva mínimo 20 caracteres.

`cd /opt/networld-vpn && bash scripts/pihole.sh control-enable` (confirmar CONTROL). Se comprueba GID 10001, se crea el grupo `networld-vpn-panel` si falta; un nombre existente con otro GID bloquea la operación. No se altera ningún grupo existente ni se agrega a usuarios. El socket debe estar listening y ser root:10001 0660; el panel debe poder escribir en él. El broker sigue limitado a UID 10001 y a la operación password. Si falla, revisar `journalctl -u networld-vpn-pihole-control.socket -n 50 --no-pager`; no modificar permisos globales. En el panel, autenticar con contraseña actual y 2FA si aplica, generar o escribir nueva contraseña, repetirla y confirmar interrupción DNS. Los errores de validación vuelven a la página, sin incluir secretos. Los errores de CSRF/autorización mantienen HTTP 403/401. El éxito del broker no reemplaza la prueba de login real. Tras cambio comprobar DNS y `pihole-summary.py` si se usa. Renovación CA automática y actualización independiente de Pi-hole aún pendientes.

> R3: no cambia la configuración ni el certificado de Pi-hole. Se corrige solo la captura experimental SQLite (consultar RESPALDOS.md). El broker admite R3 y las funciones de monitorización R2 permanecen.

# R2 — monitorización opcional de HTTPS y estadísticas (DEV)

La configuración actual no se modifica. Para consultar el certificado HTTPS real del servidor (no solo la CA):

```bash
cd /opt/networld-vpn
flock -n /run/lock/networld-vpn-maintenance.lock python3 scripts/pihole-cert-check.py
bash scripts/pihole-cert-schedule.sh enable
```

El temporizador verifica diariamente la cadena con la CA existente y el nombre DNS configurado, contra el target privado, sin omitir TLS. El panel muestra días restantes y muestra reciente (máximo 48 horas); alerta deduplicada si faltan 30 días o la verificación falla. Configurar correo opcional en Notificaciones. Deshabilitar con `bash scripts/pihole-cert-schedule.sh disable`. El certificado antiguo sigue siendo válido hasta su vencimiento; la clave de la CA se descartó al generarla. No se renueva ni se rota automáticamente. Una futura transición requerirá aprobación, resguardo root-only del firmante y distribución verificada de la confianza; no regenerar el certificado existente para probar.

### Estadísticas agregadas opcionales

Solo con HTTPS privado y CA exportada, el host consulta el resumen de API Pi-hole v6 mediante TLS verificado, inicia y cierra una sesión, no envía contraseña por argumentos de procesos ni a un endpoint no validado, y exporta solo tres contadores agregados. No consulta listas de clientes ni dominios individuales ni modifica ajustes. No hay atribución a peers. Los contadores son los de la ventana de resumen del API, no necesariamente de un día de calendario. Si la autenticación o formato falla (por ejemplo Pi-hole tiene requisitos TOTP independientes), se muestra sin datos recientes; no desactivar la seguridad para obtenerlos. La sesión se cierra incluso si falla la consulta, salvo fallo de comunicación; expira según Pi-hole. Habilitar solo si aceptas esta recolección:

```bash
flock -n /run/lock/networld-vpn-maintenance.lock python3 scripts/pihole-summary.py
bash scripts/pihole-summary-schedule.sh enable
```

Recogida cada 15 minutos, una muestra reciente hasta una hora. Deshabilitar con `bash scripts/pihole-summary-schedule.sh disable`; el panel no conserva histórico propio de los contadores. La retención de consultas y niveles de privacidad se administran en Pi-hole. R2 no cambia ni borra sus datos. Ver documentación oficial https://docs.pi-hole.net/api/auth/ y https://docs.pi-hole.net/ftldns/privacylevels/. Respaldo de Pi-hole puede incluir histórico DNS y credenciales: protegerlo. La actualización independiente de imágenes sigue pendiente; no cambiar manualmente el digest instalado ni usar latest. Mantener auditoría de ambas arquitecturas y plan de migración de datos para futura implementación.

---

# Nota vigente — beta.4 R1 (DEV)

El agente y Pi-hole usan IPs estáticas diferentes en la red dedicada. El instalador deriva la IP del agente; durante la revisión R1 el actualizador verifica la red existente y conserva la IP del DNS, gateway y bridge. No hay que cambiar `.conf` de peers, URL ni registro DNS. El flujo de mantenimiento comprueba primero que Pi-hole arranque correctamente; la dependencia Compose normal es opcional para no convertir su salud en un requisito obligatorio del núcleo. El acceso de administración permanece privado y limitado por las reglas existentes. No cambia el digest instalado, clave ni CA. `bash scripts/pihole.sh status` tiene un límite de 15 segundos más margen de terminación para su consulta DNS y no reinicia servicios. La CA exportada solo se sustituye tras validar HTTPS y huella; un cambio inesperado exige revisión manual. Renovación automática de CA sigue pendiente. Ver REVISION-074-R1.md y ACTUALIZACION.md. Las notas siguientes son históricas, salvo las instrucciones operativas que no contradigan este apartado.

# Pi-hole opcional — NETWORLD VPN 0.7.0-beta.3

Estado: implementación fuente de laboratorio; falta prueba Docker real, auditoría y publicación. No instalar en producción. El núcleo VPN no depende del complemento. Imagen derivada `ghcr.io/networldcu/networld-vpn-pihole`, construida desde la oficial Pi-hole Docker 2026.11.0 fijada en `security/pihole-image.txt` y `pihole/Dockerfile`; requiere libxml2 >= 2.13.9-r5 desde Alpine 3.24. La imagen de ejecución oficial se obtiene de `release-images.json` del release correspondiente (para laboratorio R2 existe la excepción explícita de manifest beta.2 con auditoría nueva, descrita abajo) y se guarda por digest en `.env` (https://github.com/pi-hole/docker-pi-hole/pkgs/container/pihole). Documentación: https://docs.pi-hole.net/docker/configuration/ y https://docs.pi-hole.net/ftldns/configfile/.

## Instalar / activar

1. Validar NETWORLD VPN beta.2 sin Pi-hole en un clon o laboratorio. Tener respaldo cifrado y acceso de consola independiente de la VPN. Docker Engine >=28 y Compose >=2.33.1 son requisitos adicionales SOLO para Pi-hole; no actualizamos automáticamente Docker. No alterar RouterOS, NAT ni firewall del host. El asistente ofrece instalar Buildx y Trivy faltantes desde repositorios compatibles; revisar y aprobar el plan APT.
2. En GitHub Actions, el flujo manual `Pi-hole optional addon audit` construye y escanea ambas arquitecturas sin excepciones, y genera dos informes y dos SBOM. No publica imágenes. El flujo principal repite construcción y auditoría por digest de Pi-hole y bloquea la publicación si falla; el núcleo ya instalado funciona sin el complemento. Para habilitarlo se requiere un release público que contenga el cuarto digest auditado; el kit fuente solo admite Pi-hole mediante la modalidad de laboratorio R2 descrita en INSTALACION.md. El instalador vuelve a escanear ambos manifiestos con Trivy local; conservar informes root-only. Si falla un análisis o hay un HIGH/CRITICAL bloqueante, no activar.
3. En el servidor:

```bash
cd /opt/networld-vpn
bash scripts/pihole.sh enable
```

Elegir subred privada /24 a /29 que no se solape con VPN, rutas del host o redes Docker. `172.31.254.0/29` es solo ejemplo. Confirmar que tampoco coincide con redes privadas remotas (no detectables localmente). Seleccionar un puerto TCP local libre, por defecto 18081. Seleccionar IPv4 upstream; por defecto 1.1.1.1 y 1.0.0.1. La contraseña se genera aleatoriamente y se muestra una vez en consola root. Guardarla en un gestor de contraseñas. Permitir una interrupción breve de la VPN. No ejecutar la activación desde una sesión que depende de esta VPN. El script guarda `.env` anterior, verifica rutas y puerto, audita, despliega y comprueba DNS TCP/UDP. Si falla, intenta restaurar el entorno anterior conservando el volumen y el respaldo. Comprobar el estado antes de reintentar.

En instalación nueva, el asistente pregunta al final; por defecto no lo instala. Los requisitos y auditorías son iguales. No se publica puerto 53 ni 80/443 en interfaces públicas. El puerto de administración está vinculado a 127.0.0.1. No habilitar direct-routing de Docker ni cambiar a modo host para este servicio.

## Administración

Desde un equipo autorizado, con una cuenta SSH válida y conexión independiente de la VPN:

```bash
ssh -N -L 18081:127.0.0.1:18081 usuario@servidor
```

Abrir `http://127.0.0.1:18081/admin/` en ese equipo. Sustituir los dos puertos si se eligió otro; mantener acceso SSH autenticado. El panel tiene Administración → Pi-hole, muestra selección por peer y estado de resolución desde el agente, no prueba desde el cliente. El enlace local funciona cuando el túnel SSH está abierto. Gestionar listas, dominios, privacidad y Teleporter desde Pi-hole. DNS upstream, escucha, contraseña y desactivación DHCP/NTP son variables del despliegue; las opciones fijadas por entorno no pueden modificarse por la interfaz. Para cambiar una de ellas, revisar .env root-only y recrear solo Pi-hole en ventana de mantenimiento. No pegar .env en chats ni reportes.

## Peers y DNS

- Predeterminado: usa `VPN_DNS` de la configuración del panel al exportar. Personalizado: conserva el campo IPv4 individual. Pi-hole: usa la primera IP utilizable de la red VPN; el agente redirige TCP/UDP 53 en esa dirección a la IP privada de Pi-hole. Si el túnel es dividido, se añade /32 al archivo exportado únicamente cuando ninguna ruta ya cubre el DNS; no se modifica el resto de rutas almacenadas. No se añade un DNS alternativo silencioso. Los archivos y QR descargados anteriormente no cambian automáticamente: reimportar en el cliente. Los peers existentes se migran como personalizados, sin modificar su DNS.
- La selección no fuerza el uso de Pi-hole: el cliente puede usar su propio DNS, IPv6 o DoH. No se gestiona IPv6. Por NAT, las consultas pueden figurar bajo la IP del agente y no se ofrece atribución individual. El complemento no intercepta consultas a DNS ajenos; bloquea otros accesos del peer a la red DNS dedicada, incluida la web de Pi-hole. No publicar la administración en Internet.
- Portal: nuevas claves aleatorias automáticas, hash para autenticar y copia cifrada para recuperar desde configuración del peer. Los tokens históricos solo tienen hash: siguen vigentes, pero rotar manualmente si se desea incluirlos en los archivos. Rotación/revocación invalida sesiones sin cambiar WireGuard. El acceso externo al portal sigue sujeto a las ACL del proxy y a HTTPS. En Configuración → Archivos WireGuard, personalizar comentarios y controlar inclusión en QR. Ambos son confidenciales. Algunos clientes descartan comentarios; entregar datos de acceso de forma separada si hace falta.

## Verificar (laboratorio)

```bash
cd /opt/networld-vpn
bash scripts/pihole.sh status
bash scripts/verify.sh
bash scripts/maintenance.sh check
```

Esperar UDP y TCP `True` y core sano. Verificar desde un peer autorizado que usa Pi-hole: resolución normal TCP y UDP hacia la IP DNS del túnel, bloqueo de un dominio de prueba añadido a una lista, túnel dividido, acceso normal a Internet; y desde un peer con DNS normal, comportamiento sin cambios. Confirmar que no se accede a web de Pi-hole ni otros puertos desde el túnel. Desde una red externa autorizada, comprobar que 53 TCP/UDP y el puerto de administración no están disponibles en la IP pública, y que RouterOS y HTTPS original siguen funcionando. Comprobar cuotas, revocación y reimportación del QR. No asumir que el estado del agente prueba la ruta completa. Detener Pi-hole brevemente en laboratorio: solo los peers que dependen de él deben perder resolución; restaurar inmediatamente. Validar AMD64 y ARM64 reales por separado.

## Respaldos, restauración y desactivación

La copia fría de beta.3 incluye el volumen persistente completo cuando Pi-hole está activo (incluido historial DNS, si se conserva). Protege el archivo cifrado y usa Teleporter como copia adicional. La actualización desde beta.2 conserva el digest y los datos. El rollback requiere que el estado del complemento coincida. Ambas operaciones necesitan validación en clon. No restaurar archivos desconocidos.

Para desactivar: cambiar **todos** los peers Pi-hole a predeterminado o personalizado, incluidos deshabilitados; reimportar en sus dispositivos y comprobar DNS; exportar Teleporter; luego:

```bash
cd /opt/networld-vpn
bash scripts/pihole.sh disable
```

El script rechaza desactivación si queda algún peer seleccionado y conserva el volumen. No borra Docker, no toca los servicios del host. Antes de desinstalar el núcleo, seguir la guía INSTALACION.md y este procedimiento. La eliminación permanente del volumen es manual y solo tras comprobar copia recuperable. Al reactivar se vuelve a auditar la imagen y se genera una nueva contraseña administrativa. La actualización del addon a otro digest requiere revisión del código y auditoría nueva; no hay actualización automática de Pi-hole en esta beta.

## English quick guide

Install the core first. For the addon, require Docker Engine >=28, Compose >=2.33.1 and official Trivy. Run `bash scripts/pihole.sh enable` in `/opt/networld-vpn` from independent console access; choose a non-overlapping private subnet and a free localhost admin port. Both architecture audits must pass. Select Pi-hole, default or custom DNS in the peer editor; reimport client configurations after changing DNS. Split-tunnel exports add the required gateway /32 only if necessary. Access Pi-hole administration through authenticated SSH port forwarding to the local admin port; no public DNS or web port. Check `bash scripts/pihole.sh status`, then test TCP/UDP DNS and blocking from actual clients, plus public exposure and existing services. NAT can aggregate query identities. Cold core backups now include the entire enabled Pi-hole volume; retain Teleporter separately as an additional copy. Before `bash scripts/pihole.sh disable`, switch every affected peer off Pi-hole, reimport clients and export Teleporter. Data volume is retained. Core upgrade from beta.2 preserves the active addon and image digest; rollback requires matching addon state. Test on a clone first. A published release manifest containing the audited Pi-hole digest is required; the R2 lab can reuse the verified beta.2 manifest as documented. No upstream or mutable-tag fallback. No live Docker verification has been performed in the development environment.

## Cambio de contraseña (consola)

`cd /opt/networld-vpn && bash scripts/pihole.sh password` solicita una nueva contraseña sin eco, recrea solo Pi-hole y comprueba DNS. Si falla intenta restaurar el entorno previo. Hay una breve interrupción. La administración HTTPS por VPN y el cambio desde el panel aún no se han implementado. Continúa usando SSH.

## Beta.3 R1: administración privada HTTPS y contraseña

Esta sección sustituye la limitación anterior de HTTPS/cambio de contraseña. El modo por SSH permanece como recuperación. Requisitos: beta.3 R1, Pi-hole ya activo, root por consola independiente, Docker rootful, openssl y curl. Hacer respaldo/snapshot y reservar una ventana de mantenimiento. No abrir TCP 443 de Pi-hole en el proveedor, no cambiar RouterOS y no publicar DNS en Internet.

1. `cd /opt/networld-vpn; bash scripts/pihole.sh https-enable`. Introducir un FQDN distinto al panel, por ejemplo `dns.example.org` (usar uno propio), y confirmar `HTTPS`. Se genera un certificado con CA dedicada de 365 días; la clave de CA se descarta. Se valida el certificado contra la CA y el nombre sin desactivar TLS. Si falla la activación, el script intenta restaurar el entorno anterior. La URL será `https://<FQDN>/admin/`, puerto 443 **del túnel**, no el puerto público del VPS.
2. En Administración → Pi-hole de NETWORLD VPN, seleccionar exclusivamente los peers administrativos. Confirmar con la contraseña del panel y código 2FA si está habilitado. Un peer sin autorización no puede iniciar conexiones a ese HTTPS. Si el agente no confirma, no considerar aplicada la revocación. Con túnel dividido volver a exportar/importar el perfil administrativo para incorporar la ruta al gateway, si no existía. No regenerar claves salvo que sea necesario.
3. Configurar resolución del FQDN al gateway WireGuard indicado por el asistente (ejemplo 10.66.66.1). Para un peer administrativo con DNS Pi-hole, añadir un registro A en Local DNS desde la interfaz de Pi-hole accesible temporalmente por SSH. Si usa otro DNS, usar un DNS interno o entrada hosts gestionada por el administrador. No asignar la IP pública del VPS. No usar el mismo nombre que el panel de NETWORLD VPN.
4. Exportar solo la CA pública: `bash scripts/pihole.sh ca /root/pihole-ca.crt`. Copiar por SCP/WinSCP mediante SSH autenticado. Comparar huella SHA-256 con `openssl x509 -in /root/pihole-ca.crt -noout -fingerprint -sha256`. Importar únicamente esa CA en el almacén de confianza del dispositivo administrativo según su sistema. No desactivar las comprobaciones TLS ni instalar la clave privada. Conectar el peer autorizado y abrir la nueva URL; validar nombre, certificado y acceso con la contraseña de Pi-hole.
5. Comprobar el mismo nombre y puerto desde un peer NO autorizado y desde fuera del túnel: debe ser inaccesible. DNS TCP/UDP y navegación de usuarios normales deben funcionar. Confirmar RouterOS y cuotas. Revocar el peer de prueba y confirmar que no puede iniciar nuevas solicitudes. El estado de conexiones existentes requiere verificación.
6. Para habilitar cambio de contraseña desde NETWORLD VPN: `bash scripts/pihole.sh control-enable` y confirmar `CONTROL`. Se instala un socket UNIX de systemd de operación única. No se monta Docker ni se acepta un comando libre. Verificar `systemctl status networld-vpn-pihole-control.socket`. Desde Administración → Pi-hole, introducir contraseña actual del panel, 2FA si aplica y nueva contraseña Pi-hole (12–128 caracteres ASCII permitidos: letras, números y _ @ # ! % + = . , : ? - (sin espacios)). Confirmar la breve interrupción DNS. Confirmar login con la nueva contraseña y resolución. No compartir credenciales ni el archivo .env. Si el panel informa cambio no confirmado, inspeccionar servicio antes de reintentar. Alternativa de recuperación: `bash scripts/pihole.sh password`.
7. Desactivar el broker: `bash scripts/pihole.sh control-disable`. Desactivar HTTPS privado sin deshabilitar DNS: `bash scripts/pihole.sh https-disable`, confirmar `DISABLE`. Se conserva acceso SSH, datos y la lista previa de autorizaciones en la base de datos; revisar y revocar autorizaciones cuando se reactive. Para rotar la CA antes de vencer, desactivar y habilitar de nuevo; distribuir nueva CA y retirar la anterior. No reutilizar la confianza vieja.
8. Antes de rollback/desinstalar, desactivar el broker. Para retirada definitiva del broker (tras deshabilitarlo): eliminar únicamente `/etc/systemd/system/networld-vpn-pihole-control.socket` y `/etc/systemd/system/networld-vpn-pihole-control@.service`, ejecutar `systemctl daemon-reload`. Respaldar Pi-hole antes de retirar sus volúmenes. La configuración del host no forma parte de un respaldo de los volúmenes.

English: optional private HTTPS uses native FTL TLS, a dedicated CA and tunnel gateway TCP 443, without any public host port. Activate via `pihole.sh https-enable`; authorize administrative peers by public key in the panel, map the private name to the tunnel gateway, export and verify the CA, and test both allowed and denied peers. Enable the password-only host socket via `pihole.sh control-enable`, requiring administrator password and 2FA where enabled. Disable control before rollback/uninstall. See the Spanish steps above for commands and caveats. These features are laboratory code until real tests pass.

## R2: DNS privado y primer peer sin túnel SSH

Esta sección prevalece sobre los pasos manuales de R1. En una instalación nueva, al responder afirmativamente a Pi-hole y HTTPS privado, el asistente crea el registro `dns.hosts` mediante la CLI soportada de FTL v6 (https://docs.pi-hole.net/ftldns/configfile/), conserva otros registros y comprueba una consulta A real desde el contenedor. No sustituye un registro o CNAME conflictivo: revisarlo manualmente, sin realizar cambios simultáneos en Local DNS, y ejecutar `bash scripts/pihole.sh setup`. Si no confirma la resolución intenta recuperar la lista anterior; HTTPS puede permanecer activo y el acceso de recuperación SSH sigue disponible. El comando `setup` es idempotente y no regenera el certificado.

El asistente ofrece crear un primer peer administrativo solo si no existe ningún peer. La autorización queda asociada a su clave pública. Por mínimo privilegio el perfil inicial usa túnel dividido únicamente hacia el gateway VPN /32 y Pi-hole como DNS; no fuerza todo el tráfico de Internet a la VPN. El portal se provisiona como para los demás peers. No imprime las claves del peer. Si hay peers existentes, autorizar el adecuado desde el panel y volver a importar el perfil si procede.

Desde **Administración → Pi-hole**, acceder al nombre del peer autorizado para mostrar QR o descargar `.conf`. Descargar la CA pública desde el botón de esa misma sección. Comparar la huella SHA-256 DER con la consola (ignorar mayúsculas y separadores `:`). Para comprobar el archivo descargado: `openssl x509 -in pihole-ca.crt -noout -fingerprint -sha256`. Es indispensable que la conexión al panel sea de confianza y se verifique la huella por una vía independiente. Importar la CA solo en los dispositivos de administración de confianza, conectar WireGuard y abrir el dominio privado. No es necesario usar SSH forwarding en la instalación normal. No publicar TCP/UDP 53 ni el puerto administrativo de Pi-hole en Internet. Si la CA cambia, repetir verificación y retirar la CA antigua. La renovación continúa siendo manual.

Instalaciones R1 actualizadas: `cd /opt/networld-vpn; bash scripts/pihole.sh setup`. Si HTTPS ya funciona, no ejecutar `https-enable` de nuevo. La R2 no cambia las autorizaciones existentes, ni genera nuevos peers automáticamente durante una actualización. `bash scripts/pihole.sh first-admin` es opcional para un despliegue sin peers. El servicio de cambio de contraseña no cambia de alcance: activarlo por consola si todavía no estaba habilitado.

English: R2 creates and verifies the private DNS A record without replacing existing entries. Conflicts fail closed. The optional first administrative peer is created only when the peer list is empty and uses Pi-hole DNS and a gateway-only split route. Download the peer configuration and public CA from the authenticated panel; compare the DER SHA-256 fingerprint independently before trusting the CA. Existing deployments can run `pihole.sh setup` without regenerating certificates. Recovery via SSH forwarding remains available. No new public ports. Actual Pi-hole CLI, DNS, TLS, Docker and client tests remain mandatory.

## Beta.4

La R2 se conserva: HTTPS privado, peer administrativo, CA y broker de contraseña. No regenerar certificados durante actualización. La observación del panel comprueba DNS UDP/TCP cada ciclo de alertas (~60 s), genera una alerta deduplicada si la resolución no se confirma; no cambia DNS ni políticas de usuarios. El centro de mantenimiento muestra resultados de su última comprobación. Se muestra la vigencia de la CA cuando está disponible. **La CA existente fue generada descartando la clave privada; no es posible renovar el certificado bajo la misma CA.** No se cambia automáticamente la confianza; renovación automática pendiente. Se conserva el digest auditado de Pi-hole y se mantienen las auditorías estrictas. Actualización independiente de imagen pendiente de una migración reversible validada. Las consultas DNS son datos sensibles: consultar los ajustes de privacidad y retención propios de Pi-hole, limitar acceso y no exportar registros a NETWORLD VPN. No se alteran los ajustes actuales ni la retención. El respaldo cifrado incluye datos DNS cuando existen.
