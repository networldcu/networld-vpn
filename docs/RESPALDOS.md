# Copias de seguridad cifradas y restauración

La beta ofrece respaldo frío por consola root, cifrado simétrico GnuPG AES256 con comprobación de integridad, retención por número de archivos, temporizador systemd opcional y vista/descarga de archivos cifrados en el panel. No hay ejecución privilegiada desde web. El panel solo monta `/var/lib/networld-vpn/exports` en lectura. La clave de cifrado se guarda fuera de esa ruta, modo 0600, propiedad root. Esta copia incluye `.env`, VERSION, volúmenes agent-data y panel-data y, si Pi-hole está habilitado, pihole-data (incluido historial DNS si existe), incluidas claves, perfiles, 2FA, SMTP, histórico y cuotas. No incluye volúmenes Caddy, imágenes, código ni NAT/firewall; conserva ZIP y SHA-256 y snapshot por separado. El backup de actualización es diferente y contiene datos sin cifrar dentro de `/root`; protegerlo.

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
