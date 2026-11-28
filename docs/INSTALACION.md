# Instalación, mantenimiento y rollback

## 1. Requisitos y preparación

VM Ubuntu Server 24.04 LTS o 26.04 LTS, 64 bits, kernel con WireGuard, Docker Engine con Compose v2, acceso administrativo, conectividad con registros y repositorios de paquetes. Recomendación de laboratorio: 2 vCPU, 2 GB RAM, 10 GB libres (estimación, no benchmark). No se ha probado LXC, rootless, Docker Desktop ni hosting compartido. Usar una VM desechable inicialmente. Debe existir una red IPv4 RFC1918 /20–/29 sin conflictos con LAN, redes Docker o redes de los clientes. El servidor recibe la primera IP utilizable. No modificar red/puerto a posteriori sin migración. Preparar DNS A del dominio administrativo y endpoint VPN; si hay AAAA sin servicio IPv6, retirarlo del dominio de laboratorio o corregirlo. Caddy en modo ACME público necesita TCP 80/443 accesibles, y WireGuard el puerto UDP elegido. En un servidor detrás de NAT, el administrador debe gestionar el encaminamiento de red y cortafuegos. Revisar firewall Docker, host, proveedor y router; Docker puede publicar puertos al margen de reglas UFW. No deshabilitar el cortafuegos.

Docker ya instalado: comprobar `sudo docker info` y `sudo docker compose version`. Si falta solo Compose, el instalador ofrece instalar únicamente el complemento compatible con el motor existente tras simular APT; si falta el motor, ofrece instalar desde el repositorio oficial de Docker (revisar previamente https://docs.docker.com/engine/install/ubuntu/); no desinstala paquetes conflictivos. Si los hay, resolver manualmente antes. El instalador solicita aprobación antes de tocar APT. No ejecutar en un host con Docker rootless.

## 2. Instalar desde ZIP

```sh
unzip networld-vpn-0.7.0-beta.2.zip
cd networld-vpn-0.7.0-beta.2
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

La instalación del núcleo funciona sin Pi-hole. Si se elige el complemento al final del asistente, requiere Docker Engine >=28, Compose >=2.33.1 y Trivy; no modifica los paquetes del host automáticamente. Antes de desinstalar el núcleo, exportar Pi-hole mediante Teleporter y desactivar el complemento siguiendo [PIHOLE.md](PIHOLE.md). El volumen `networld-vpn_pihole-data` se conserva tras desactivarlo y no está incluido en el respaldo del núcleo. No borrarlo sin respaldo y confirmación explícita.

## Nota de seguridad R1 (0.7.0-beta.2)

Pi-hole sigue siendo opcional. Solo se habilita desde un ZIP publicado con digest auditado en `release-images.json`; no se permite usar directamente la imagen oficial vulnerable ni un tag mutable. Consultar [PIHOLE.md](PIHOLE.md). Antes de actualizar o revertir el núcleo, desactivar el addon siguiendo esa guía y reconfigurar todos los clientes afectados. Conservar Teleporter y respaldo cifrado.
