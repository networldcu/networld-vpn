# Instalación vigente — 0.7.0-beta.4 R4 (DEV)

En VM Ubuntu limpia, verificar el SHA-256 TXT de R4, extraer el ZIP y ejecutar `sudo bash install.sh`. Las opciones Pi-hole y HTTPS siguen siendo optativas; para probar la imagen de Pi-hole en DEV aplicar el procedimiento de manifiesto auditado descrito más abajo. El asistente puede activar el control de contraseña; ahora crea o verifica el GID anfitrión 10001 y comprueba el socket real. No sustituye grupos existentes ni habilita Docker en el panel. Si no puede confirmar, ofrece la consola como alternativa. No instalar sobre despliegues existentes: usar ACTUALIZACION.md. Las instrucciones de desinstalación de las versiones anteriores se conservan en este documento; conservar volúmenes y respaldos, y desactivar el socket de control antes de desinstalar. El grupo anfitrión se deja intacto para no eliminar grupos compartidos.

## Histórico R3 y versiones anteriores

# Instalación, mantenimiento y rollback — 0.7.0-beta.4 R3

**Kit de DEV (R3):** verificar el SHA-256 TXT de beta.4, extraer a un directorio nuevo y ejecutar `sudo bash install.sh` solo en VM limpia. Para probar Pi-hole en DEV sigue aplicándose la copia explícita del manifiesto auditado de beta.2 indicada al final; el instalador de beta.4 vuelve a auditar ambos digest por arquitectura. No usar una etiqueta mutable ni fabricar el manifiesto. Las notas de R1/R2 son históricas, no pasos adicionales necesarios.

Pi-hole obtiene dos IPs privadas distintas derivadas de su subred, sin nuevos puertos públicos. El asistente las calcula automáticamente. Para mantenimiento rápido utilizar `bash scripts/maintenance.sh status`; para integridad SQLite y totales `bash scripts/maintenance.sh check`. Para actualizar un despliegue existente consultar ACTUALIZACION.md, no ejecutar el instalador limpio.

Los modos nuevos de respaldo online, comprobación TLS Pi-hole y estadísticas son optativos y no se activan durante la instalación. Consulta RESPALDOS.md y PIHOLE.md después de verificar el núcleo. R2 no cambia la configuración de confianza existente.

## 1. Requisitos y preparación

VM Ubuntu Server 24.04 LTS o 26.04 LTS, 64 bits, kernel con WireGuard, Docker Engine con Compose v2, acceso administrativo, conectividad con registros y repositorios de paquetes. Recomendación de laboratorio: 2 vCPU, 2 GB RAM, 10 GB libres (estimación, no benchmark). No se ha probado LXC, rootless, Docker Desktop ni hosting compartido. Usar una VM desechable inicialmente. Debe existir una red IPv4 RFC1918 /20–/29 sin conflictos con LAN, redes Docker o redes de los clientes. El servidor recibe la primera IP utilizable. No modificar red/puerto a posteriori sin migración. Preparar DNS A del dominio administrativo y endpoint VPN; si hay AAAA sin servicio IPv6, retirarlo del dominio de laboratorio o corregirlo. Caddy en modo ACME público necesita TCP 80/443 accesibles, y WireGuard el puerto UDP elegido. En un servidor detrás de NAT, el administrador debe gestionar el encaminamiento de red y cortafuegos. Revisar firewall Docker, host, proveedor y router; Docker puede publicar puertos al margen de reglas UFW. No deshabilitar el cortafuegos.

Docker ya instalado: comprobar `sudo docker info` y `sudo docker compose version`. Si falta solo Compose, el instalador ofrece instalar únicamente el complemento compatible con el motor existente tras simular APT; si falta el motor, ofrece instalar desde el repositorio oficial de Docker (revisar previamente https://docs.docker.com/engine/install/ubuntu/); no desinstala paquetes conflictivos. Si los hay, resolver manualmente antes. El instalador solicita aprobación antes de tocar APT. No ejecutar en un host con Docker rootless.

## 2. Instalar desde ZIP

```sh
unzip networld-vpn-0.7.0-beta.4-r3.zip
cd networld-vpn-0.7.0-beta.4-r3
less install.sh
sudo bash install.sh
```

Introducir el dominio y endpoint propios, puerto UDP, red privada, DNS IPv4 y el idioma. Elegir `caddy` si los puertos 80/443 están libres, `local` para CA local con puerto alternativo, `custom` para certificado PEM propio o `external` si ya existe un proxy HTTPS en el mismo host. Consultar [HTTPS.md](HTTPS.md). Para `external` apuntar el proxy a `http://127.0.0.1:18080` (o el puerto elegido), conservando el encabezado Host con el dominio exacto. Ejemplo Nginx dentro de un virtualhost HTTPS ya configurado por el administrador:

```nginx
location / {
    proxy_pass http://127.0.0.1:18080;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto https;
}
```

No se expone HTTP del panel en la red pública. El proxy externo debe emitir y renovar su propio certificado. Un proxy en un contenedor separado no puede alcanzar el loopback del host sin adaptar su red: esta beta no automatiza esa variante. No se recomienda publicar el panel sin HTTPS. Caddy genera el certificado automáticamente si DNS y conectividad son correctos; verificarlo expresamente antes de iniciar sesión. Contraseña mínima de 14 caracteres, ingresada por terminal sin eco. No hay contraseña predeterminada. La instalación no sobrescribe `/opt/networld-vpn` o volúmenes existentes. Ante fallo revisar el estado antes de repetir, no eliminar volúmenes automáticamente.

## 3. Verificación

```sh
cd /opt/networld-vpn
sudo bash scripts/verify.sh
sudo docker compose logs --tail=80 agent panel
# Si se eligió Caddy:
sudo docker compose logs --tail=80 caddy
```

Visitar https://DOMINIO (añadir el puerto si no es 443) y verificar certificado y login. Crear dos peers de prueba, verificar que la IP es única y que las acciones de suspensión, reactivación, edición y eliminación se reflejan en WireGuard. Los cambios de rutas/DNS/MTU y claves requieren volver a importar la configuración en el cliente. Ver plan de pruebas. No usar configuraciones de prueba en redes que no administras o donde no tienes autorización. El panel muestra actividad según handshake reciente y bytes acumulados e históricos de WireGuard registrados por el agente (UTC, aproximados por muestreo). IPv6 no se tuneliza, ni se promete protección frente a fugas DNS/IPv6. El tráfico hacia redes privadas requiere rutas y permisos existentes; el agente realiza NAT. AllowedIPs del cliente no es una ACL, ver arquitectura.

## 4. Operaciones y contraseña

```sh
cd /opt/networld-vpn
sudo docker compose ps
sudo docker compose run --rm --no-deps panel python app.py create-admin
sudo docker compose stop
sudo docker compose up -d --wait
```

Los comandos de detener/iniciar son ejemplos separados; detener el stack interrumpe la VPN. El cambio de contraseña invalida sesiones anteriores. Un bloqueo temporal por intentos fallidos dura hasta 5 minutos; la limitación global puede causar denegación de acceso, por lo que se recomienda restringir acceso administrativo en el firewall/proxy según la red autorizada.

## 5. Respaldo y restauración

Respaldo frío: interrumpe túneles. El archivo contiene claves de servidor, clave de cifrado de peers y datos privados; almacenar fuera del host en almacenamiento cifrado. No publicar ni enviar por correo. La copia no incluye los volúmenes Caddy, certificados propios ni la CA local (conservar snapshot cifrado de ambos volúmenes Caddy y del directorio tls-private si corresponde), ni reglas externas ni código fuente: conservar también el ZIP exacto y su hash.

```sh
cd /opt/networld-vpn
sudo bash scripts/backup.sh /root/nwv-lab.tar.gz
sudo sha256sum /root/nwv-lab.tar.gz
```

Restaurar únicamente una copia propia y confiable, con misma versión, configuración y volúmenes existentes; tomar primero una copia del estado actual. Se sobreescriben los datos de ambos volúmenes, y la operación no es atómica entre volúmenes. Si falla, conservar el stack detenido y repetir con la copia válida. No restaurar copias antiguas a un servicio público sin revisar revocaciones (pueden recuperar peers revocados).

```sh
cd /opt/networld-vpn
sudo bash scripts/restore.sh /root/nwv-lab.tar.gz
sudo bash scripts/verify.sh
```

## 6. Actualización y rollback

Para actualizar desde una versión declarada en `upgrade-compatibility.json`, seguir exclusivamente [ACTUALIZACION.md](ACTUALIZACION.md). Incluye respaldo, migración y rollback. No usar `docker compose down -v` ni ejecutar el instalador inicial sobre una instalación existente. Versiones fuera de la lista requieren una migración intermedia compatible.

## 7. Desinstalación

Antes de retirar beta.4, deshabilita `bash scripts/pihole-cert-schedule.sh disable` y `bash scripts/pihole-summary-schedule.sh disable` si se activaron; deshabilita `bash scripts/backup-verify-schedule.sh disable` si lo activaste, el temporizador de copias y el broker Pi-hole si están activos. Conserva respaldo cifrado, hash y snapshot.

```sh
cd /opt/networld-vpn
sudo docker compose down
```

El comando conserva volúmenes. Para retirar la instalación de forma reversible mover el directorio (solo después de detener el stack y respaldar datos): `sudo mv /opt/networld-vpn /opt/networld-vpn-retired`. Para destrucción definitiva, volver al directorio de instalación y ejecutar `sudo docker compose down -v` **solo** tras verificar el respaldo y confirmar que desea borrar las claves y los datos. No se eliminan Docker ni paquetes del host. Retirar manualmente DNS, reglas del proveedor y configuración del proxy externo exclusivos de la instancia. No modificar reglas de otros servicios.

## 8. GitHub

Una vez creado y publicado `networldcu/networld-vpn`, el flujo `.github/workflows/release.yml` empaqueta el código de la etiqueta exacta y publica el ZIP y el SHA-256. El script `bootstrap.sh` los descarga y verifica consistencia; el hash proviene del mismo repositorio, no constituye una firma independiente. Revisar la procedencia antes de instalar. La URL no funciona hasta que la etiqueta y sus archivos existan. No ejecutar scripts remotos directamente sin revisarlos. El flujo genera imágenes GHCR y publica automáticamente el release; el ZIP de fuentes compila localmente. El ZIP publicado usa imágenes por digest. Ver [GITHUB.md](GITHUB.md).

Cuotas y limitaciones / Quota limitations: [CUOTAS.md](CUOTAS.md).

## 9. Administración 0.4

El usuario inicial es `admin`; la contraseña es la indicada durante la instalación. Configurar nombre, usuario, correo opcional, zona horaria y TOTP desde Configuración. Ver [ADMINISTRACION.md](ADMINISTRACION.md), secciones 4–6, para gestión de sesiones y recuperación. El perfil de servidor permanece en lectura; no cambiar red, puerto ni endpoint desde el panel. Para copias cifradas, retención y temporizador leer [RESPALDOS.md](RESPALDOS.md). Deshabilitar el temporizador antes de retirar la instalación; conserva los respaldos externos por separado.

## Mantenimiento (beta.7)
Tras instalar, ejecutar `bash scripts/maintenance.sh check` desde `/opt/networld-vpn`. Ver Administración → Mantenimiento. Antes de desinstalar, revisar y descargar los informes o respaldos que necesites conservar; seguir la desinstalación documentada.

## Complemento Pi-hole

La instalación del núcleo funciona sin Pi-hole. Si se elige el complemento al final del asistente, requiere Docker Engine >=28, Compose >=2.33.1 y Trivy; ofrece instalar Buildx y Trivy faltantes después de comprobar APT y obtener autorización. Antes de desinstalar el núcleo, exportar Pi-hole mediante Teleporter y desactivar el complemento siguiendo [PIHOLE.md](PIHOLE.md). El volumen `networld-vpn_pihole-data` se conserva tras desactivarlo y se incluye en las copias frías cuando está habilitado. No borrarlo sin respaldo y confirmación explícita.

## Nota de seguridad heredada de beta.2 R1

Pi-hole sigue siendo opcional. Solo se habilita desde un ZIP publicado con digest auditado en `release-images.json`; no se permite usar directamente la imagen oficial vulnerable ni un tag mutable. Consultar [PIHOLE.md](PIHOLE.md). La actualización desde beta.2 conserva el addon activo, sus datos y su digest. Para rollback a beta.2 desde un respaldo de beta.3, el estado del addon debe coincidir. Conservar Teleporter y respaldo cifrado.

## Beta.3 R1 (histórico)

Las instalaciones nuevas que elijan Pi-hole pueden habilitar HTTPS privado y el broker de contraseña como opciones adicionales del mismo asistente. Se mantiene la activación posterior para instalaciones existentes (ver PIHOLE.md). Para desinstalación/rollback desactivar el broker antes de retirar el código. El ZIP fuente no contiene una imagen Pi-hole publicada de beta.3; la activación en un servidor completamente nuevo necesita el manifest del release oficial auditado (en R2 se admite la prueba DEV explícita descrita abajo). No publicar hasta aprobar pruebas. Para laboratorio con Pi-hole activo partir de un clon de beta.2/3.

## R2: instalación inicial integral (guía vigente)

Después de publicar el release oficial (todavía no disponible en DEV), descargar y revisar el bootstrap `networld-vpn-0.7.0-beta.3.bootstrap.sh` desde la página de Releases de `networldcu/networld-vpn`. Ejecutar una sola vez:

```bash
sudo bash networld-vpn-0.7.0-beta.3.bootstrap.sh 0.7.0-beta.3 install
```

Responder a las confirmaciones de dependencias y despliegue, elegir configuración del núcleo. Si se desea Pi-hole, contestar `s` o `y` a la opción del complemento, introducir la subred, puerto administrativo local y DNS ascendentes; confirmar `ENABLE` después de la auditoría. Elegir HTTPS privado, introducir el FQDN y confirmar `HTTPS`; el asistente añade y prueba el registro local, exporta la CA y ofrece el primer peer administrativo. Elegir si se habilita el cambio de contraseña desde el panel y confirmar `CONTROL`. Al final se imprimen la URL del panel, la URL privada y la huella pública si se confirma la CA. Si una operación no se confirma, leer el aviso; el núcleo permanece desplegado. No se imprime la clave del peer. Descargar QR/.conf y la CA desde el panel autenticado. Importar el perfil, verificar/importar la CA y conectar. DNS público/NAT del panel y confianza de certificados del dispositivo siguen siendo responsabilidad del administrador. No usar un dominio ya utilizado por otro servicio.

### Prueba nueva en DEV sin release beta.3

En una VM limpia y aislada, utilizar el ZIP R2 revisado, no los servidores de producción. Para probar Pi-hole antes de publicar, descargar los archivos **oficiales publicados de beta.2** desde https://github.com/networldcu/networld-vpn/releases/tag/v0.7.0-beta.2 (ZIP y `.zip.sha256`). Revisar origen, verificar checksum y extraer el ZIP beta.2. Copiar solo `release-images.json` de ese kit a `dev-pihole-release.json` dentro del directorio R2 extraído. No renombrarlo como manifest beta.3, no fabricarlo, no incorporarlo a Git. El instalador compilará el núcleo localmente y volverá a escanear las dos arquitecturas del digest publicado de Pi-hole beta.2. Este camino se admite en beta.3 y beta.4 de fuentes, y nunca sustituye el manifest oficial si existe. Ejecutar `sudo bash install.sh` desde R2. La prueba no certifica las imágenes futuras de beta.3; la publicación real debe seguir sus auditorías completas. Para probar sin Pi-hole no se requiere ese archivo. Consultar PIHOLE.md y REVISION-073-R2.md.
