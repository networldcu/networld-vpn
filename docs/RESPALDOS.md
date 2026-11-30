# R4 — sin cambios en el motor de respaldos R3

Conservar respaldo frío predeterminado y frase de paso de al menos 20 caracteres. La captura caliente R3 ha sido verificada por el administrador en un servidor real (creación y verificación); la restauración en clon y la continuidad del tráfico de un peer aún deben probarse. R4 no altera ese mecanismo. Las instrucciones anteriores siguen aplicando. No habilitar automáticamente copias calientes programadas.

> R3 corrige el fallo de apertura WAL observado en CI R2. La captura de panel se hace desde una copia privada mientras está detenido. Los volúmenes activos de agente y Pi-hole requieren montaje RW para coordinación SQLite; no se escriben datos lógicos mediante el helper. Se conserva aislamiento de red y no se concede socket Docker. El modo continúa experimental; consultar REVISION-074-R3.md. No sustituye la copia fría.

# R3 — respaldo en caliente experimental (DEV)

**El respaldo frío sigue siendo el predeterminado y el recomendado hasta validar restauración real.** R2 ofrece un modo manual optativo que no detiene el agente WireGuard ni Pi-hole ni Caddy; pausa el panel para impedir cambios de peers durante la captura. El panel puede estar inaccesible durante varios minutos con bases grandes. El modo no es una transacción atómica global: cada SQLite se captura en un estado transaccional consistente mediante su API de backup; los distintos volúmenes tienen instantes de captura diferentes. No sustituye una copia fría verificada ni un snapshot de VM. Para Pi-hole requiere gravity.db y pihole-FTL.db presentes, y acceso de lectura a sus WAL/SHM si existen. Si la configuración de privacidad deshabilita DB, si se modifica un archivo no SQLite durante captura, si se detectan enlaces, otros tipos de miembros o volúmenes no locales, el modo falla sin recurrir automáticamente al frío. Solo se publica el archivo después de validarlo y cifrarlo. Requiere Docker local, proyecto networld-vpn, los volúmenes estándar y el agente en ejecución. Usa su imagen local como helper sin red, sin NET_ADMIN ni Docker socket, raíz de contenedor de solo lectura, panel y Caddy montados de solo lectura, agente/Pi-hole montados RW para coordinación WAL/SHM de SQLite (conexiones mode=ro y query_only, identidad del propietario de la DB) y directorio de salida aislado. No ejecutarlo en PROD.

```bash
cd /opt/networld-vpn
# Solo si no existe frase configurada: bash scripts/backup-encrypted.sh --configure
bash scripts/backup-encrypted.sh --hot
bash scripts/backup-verify.sh
bash scripts/maintenance.sh status
```

El temporizador existente continúa frío. No habilitamos programación de modo experimental. No confundir con los respaldos de actualización, que siguen fríos. Si falla, revisar salida y `docker compose ps`; el script intenta volver a levantar exclusivamente el panel. Si no lo consigue y el lock está libre, desde consola independiente usar `docker compose up -d --no-deps --no-build --pull never --wait panel`. No borrar el lock ni reiniciar agente/Pi-hole por defecto. Conservar el respaldo frío previo; probar restauración del archivo nuevo solo en clon desechable, con mismo VERSION y `.env`. Los datos posteriores a la captura no quedan incluidos. La copia incluye histórico DNS si existe: cifrar, proteger frase y limitar acceso. Si se usa `--hot`, no asumir continuidad de tráfico hasta probar con un peer conectado antes, durante y después.

### Retención opcional por edad

`NWV_BACKUP_KEEP` sigue siendo el número máximo, predeterminado 7. `NWV_BACKUP_MAX_DAYS` es máximo de días (0 = desactivado), basado en mtime del archivo; se aplica únicamente después de publicar y verificar el respaldo nuevo, conservándolo aunque cambie el reloj. Ejemplo frío, con interrupción programada: `NWV_BACKUP_KEEP=14 NWV_BACKUP_MAX_DAYS=30 bash scripts/backup-encrypted.sh`. El asistente `backup-schedule.sh enable` permite configurar ambas; no cambia timers existentes automáticamente. Conserva copias fuera del servidor. No purgar históricos necesarios.

---

# Copias de seguridad cifradas y restauración

La beta ofrece respaldo frío por consola root, cifrado simétrico GnuPG AES256 con comprobación de integridad, retención por número de archivos, temporizador systemd opcional y vista/descarga de archivos cifrados en el panel. No hay ejecución privilegiada desde web. El panel solo monta `/var/lib/networld-vpn/exports` en lectura. La clave de cifrado se guarda fuera de esa ruta, modo 0600, propiedad root. Esta copia incluye `.env`, VERSION, volúmenes agent-data y panel-data y, si Pi-hole está habilitado, pihole-data (incluido historial DNS si existe), incluidas claves, perfiles, 2FA, SMTP, histórico y cuotas. En beta.4 añade los volúmenes Caddy gestionados cuando están presentes; no incluye imágenes, código, certificados PEM personalizados del host ni NAT/firewall; conserva ZIP y SHA-256 y snapshot por separado. El backup de actualización es diferente y contiene datos sin cifrar dentro de `/root`; protegerlo.

## Nota beta.4 R1

Se mantiene el respaldo frío cifrado y la verificación independiente. La R1 modifica el reinicio posterior al respaldo/restauración para arrancar Pi-hole antes del núcleo. El archivo `.env` de R1 contiene una nueva variable derivada `NWV_PIHOLE_AGENT_IP` si Pi-hole está instalado. Las copias cifradas anteriores que no contengan esa variable no pasan la comprobación de configuración idéntica de restore.sh; no editar el archivo de respaldo ni saltar esa protección. Conservar copias anteriores y su kit correspondiente, y generar un nuevo respaldo después de validar R1. El rollback específico de actualización conserva la configuración anterior y es distinto de la restauración de un respaldo cifrado. No eliminar locks ni interrumpir una copia activa. Un diagnóstico rápido no sustituye la verificación de respaldos.

## Crear primer respaldo

En Ubuntu, root, si no tienes GnuPG: `apt install gnupg`. No hay dependencia de servicios NETWORLD. El respaldo detiene temporalmente la VPN; realizar en ventana de mantenimiento y revisar que los contenedores vuelven a estar sanos. El archivo temporal sin cifrar queda en un directorio root privado durante la operación; una interrupción abrupta puede dejarlo en disco. Usar almacenamiento cifrado y revisar la ruta `/var/lib/networld-vpn` si falla el proceso.

```bash
cd /opt/networld-vpn
bash scripts/backup-encrypted.sh --configure
bash scripts/backup-encrypted.sh
```

Introduce una frase de paso fuerte (20 caracteres como mínimo), consérvala por separado en un lugar seguro. No la compartas. Si se pierde, no se puede recuperar el respaldo. El segundo comando imprime la ruta del `.gpg`; comprueba el estado en Administración → Copias de seguridad y descarga el archivo cifrado. Por defecto se conservan siete copias. La programación es optativa:

```bash
bash scripts/backup-schedule.sh enable
bash scripts/backup-schedule.sh status
```

El asistente pide hora local del anfitrión y número de copias. Es una copia fría diaria; se producirá una interrupción diaria. No ejecuta copias omitidas al arrancar. Para deshabilitar: `bash scripts/backup-schedule.sh disable`. Antes de desinstalación o rollback, desactivar el temporizador. Eliminar copias manualmente solo después de verificar otra copia. El panel puede mostrar último resultado exitoso/fallido; errores antes de iniciar la operación (por ejemplo, falta de frase de paso) pueden no actualizar ese estado. Consultar `journalctl -u networld-vpn-backup.service` si hay fallos.

## Restaurar

Haz snapshot y respaldo del estado actual. Usar solo un archivo propio autenticado y de la misma versión y configuración `.env` exacta; el proceso sustituye los datos. Si cambia la zona detectada o el dominio, preparar un clon compatible antes de restaurar. El código no restaura `.env` automáticamente. Para restaurar, como root:

```bash
cd /opt/networld-vpn
bash scripts/restore-encrypted.sh /ruta/real/del/respaldo.tar.gz.gpg
```

Introduce la frase de paso, confirma `RESTORE` tras verificar que es el archivo correcto. El script exige descifrado satisfactorio antes de restaurar. Revisar `docker compose ps` y `bash scripts/verify.sh`. El respaldo contiene credenciales antiguas; cambia o revoca credenciales restauradas cuando corresponda. No habilitar acceso externo hasta validar. El resultado puede requerir nueva emisión de certificado si se perdieron los volúmenes Caddy. La restauración y el temporizador deben probarse en una VM clonada: no se han ejecutado con Docker real en el entorno de generación.

## Validación desde beta.6

Antes de sobrescribir los datos, el restaurador comprueba los miembros permitidos del archivo, la versión/configuración exactas, los dos archivos internos y la integridad SQLite. Guarda el estado actual en `/root/networld-vpn-before-restore-*/recovery.tar.gz` y muestra su ruta. Ese archivo es sensible y no cifrado; protegerlo y conservarlo hasta validar. Puede restaurarse con `bash scripts/restore.sh RUTA_REAL` si la versión/configuración coinciden. No es una copia en caliente; no incluye datos de Caddy. La restauración real sigue requiriendo prueba en clon.

## 0.6.0-beta.7

La copia cifrada programada o manual ahora comprueba la integridad SQLite de los dos archivos internos después de la captura fría y antes del cifrado y la publicación. La copia anterior no se elimina si falla esta nueva validación; la retención solo se ejecuta después de crear y verificar una nueva copia cifrada. El módulo de notificaciones existente consume `status.json` y puede avisar de fallos cuando el administrador lo activa. No se comprueban automáticamente las copias antiguas, ni se incluyen volúmenes Caddy en el respaldo de datos. Usar snapshot separado. No se implementa todavía respaldo en caliente.

## 0.7.0-beta.3
La copia fría incluye el addon activo. La restauración exige coincidencia exacta de .env y versión, valida rutas y archivos regulares, rechaza enlaces en el tar y revoca enlaces temporales restaurados. El validador de Pi-hole comprueba la estructura y pihole.toml, no la integridad de todas sus bases. Guardar también Teleporter y snapshot. Validar restauración real en clon.

R1: el volumen Pi-hole incluye la CA y la clave TLS privada, por lo que el respaldo debe ser cifrado y confidencial. El socket de systemd se instala en el anfitrión y no se restaura desde los volúmenes. La restauración exige entorno .env coincidente (incluida contraseña); guardar el respaldo protegido y la configuración correspondiente. Desactivar el broker antes del rollback. Verificar CA/host y permisos privados después de restaurar.

R2: el certificado público exportado a `/var/lib/networld-vpn/exports/pihole-ca.crt` es derivado, no es necesario respaldarlo por separado. La restauración/rollback elimina esa copia antes de recuperar datos y la vuelve a exportar únicamente si el script de la revisión restaurada lo soporta y el certificado HTTPS verifica contra el servicio real. No confundir el archivo público con la clave TLS privada del volumen Pi-hole. Verificar la huella y repetir `pihole.sh setup` si la exportación no está confirmada. Los archivos de respaldo y `.env` siguen siendo confidenciales.

## Beta.4: verificación y Caddy

Se conserva la copia fría como opción segura y predeterminada. **Todavía no existe copia completa en caliente**: SQLite online backup por separado no garantiza coherencia entre peers, claves, cuotas, políticas y Pi-hole. Caddy gestionado incorpora `caddy-data` y `caddy-config`; contiene material privado. El respaldo cifrado es el recomendado. No incluye `tls-private/` ni certificados de un proxy externo: respaldarlos de forma independiente. La restauración de un archivo de beta.4 requiere la versión y .env coincidentes, y recupera los volúmenes Caddy solo si ambos archivos están presentes y el servicio existe. Respaldos antiguos sin Caddy siguen conservando los volúmenes actuales. Verificar restauración en clon.

Verificar el último respaldo cifrado, sin detener la VPN: `bash scripts/backup-verify.sh`. Comprueba GPG, estructura y SQLite, incluyendo `gravity.db` y `pihole-FTL.db` si existen en el respaldo. No equivale a una prueba de restauración. El último resultado aparece en Mantenimiento. Activar verificación semanal opcional `bash scripts/backup-verify-schedule.sh enable` (domingo 05:00 local), consultar `status` o desactivar `disable`. Requiere frase de paso configurada y espacio temporal root-only; nunca compartir archivos o frase. No se cambia automáticamente la frecuencia de los respaldos existentes.
