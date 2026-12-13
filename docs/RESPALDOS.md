# Copias de seguridad y restauración

Usa respaldos cifrados y conserva una copia independiente del servidor. Contienen configuraciones, claves, credenciales y datos de uso; si Pi-hole está activo pueden incluir historial DNS. Protege también certificados propios, firewall y configuración externa con un respaldo independiente. La copia fría es la opción predeterminada y provoca una interrupción temporal.

## Crear y verificar

```bash
sudo -i
cd /opt/networld-vpn
bash scripts/backup-encrypted.sh --configure
bash scripts/backup-encrypted.sh
bash scripts/backup-verify.sh
```

La frase de paso requiere al menos 20 caracteres. Guárdala por separado; sin ella no podrás descifrar. Conserva el archivo `.gpg` que imprime el comando. La verificación de integridad no sustituye una restauración real.

Programación opcional: `bash scripts/backup-schedule.sh enable` y `bash scripts/backup-verify-schedule.sh enable`. Consulta estado con `status` y desactiva con `disable`. Las copias programadas son frías. La opción manual `bash scripts/backup-encrypted.sh --hot` es experimental: puede detener brevemente el panel y no garantiza una instantánea global atómica. No sustituye el respaldo frío ni un snapshot.

## Restaurar

Primero crea un snapshot del estado actual y usa SSH independiente. Utiliza únicamente un respaldo confiable de la misma versión y configuración `.env` exacta. Verifica que los temporizadores estén pausados. La restauración sustituye datos y puede recuperar credenciales revocadas.

```bash
cd /opt/networld-vpn
bash scripts/restore-encrypted.sh /ruta/real/del/respaldo.tar.gz.gpg
```

Confirma `RESTORE`, introduce la frase cuando se solicite y revisa el resultado. Comprueba `docker compose ps`, `bash scripts/verify.sh --strict`, DNS si corresponde y accesos de los clientes. Revoca credenciales antiguas cuando sea necesario. Prueba restauraciones en un clon antes de depender de ellas. Para revertir una actualización usa [Actualización](ACTUALIZACION.md), no este procedimiento indiscriminadamente.

## Imagen auxiliar de archivos

Desde beta.12, las copias frías, restauraciones, actualizaciones y rollback reutilizan el ID SHA-256 de la imagen local del contenedor agente existente, que en kits oficiales procede de una imagen auditada y fijada por digest. No descargan una imagen Alpine independiente. El auxiliar se ejecuta sin red, con `--pull never`, raíz de solo lectura, usuario root y capacidades limitadas para conservar propietarios y modos en los volúmenes. Si no existe un agente local o no están disponibles sus herramientas de archivo, la operación se detiene antes de parar servicios. Las pruebas de recuperación real siguen siendo imprescindibles. En una instalación construida desde fuente la identidad local es inmutable pero no representa una certificación de auditoría remota.

## Cifrado con clave pública (beta.13)

En un equipo de recuperación de confianza **fuera del servidor VPN**, genera una clave OpenPGP con capacidad de cifrado, guarda una copia segura de la privada y exporta únicamente la pública: `gpg --armor --export HUELLA > recipient.asc`. Comprueba la huella completa de 40 caracteres en el equipo de origen (`gpg --fingerprint`). Copia `recipient.asc` al servidor. Desde `/opt/networld-vpn`, ejecuta como root `bash scripts/backup-encrypted.sh --configure-public /ruta/recipient.asc HUELLA`. No se necesita ni se debe copiar una clave privada. Se valida la huella y se rechazan claves privadas y múltiples destinatarios. La configuración es de una sola vez; un cambio de destinatario requiere una rotación planificada fuera de este comando.

Deshabilita la verificación simétrica programada (`bash scripts/backup-verify-schedule.sh disable`). Crea un respaldo con `bash scripts/backup-encrypted.sh --hot` o el modo frío sin argumentos. El panel sigue ofreciendo la descarga del archivo cifrado. El servidor valida el paquete antes del cifrado, pero **no puede verificar su descifrado**; el estado `offline_required` es intencional. En el equipo de recuperación descifra a un archivo protegido con `umask 077; gpg --output recovery.tar.gz --decrypt archivo.tar.gz.gpg`. Comprueba el archivo usando una copia confiable de `scripts/validate-backup.py --bundle recovery.tar.gz`. Haz una restauración real en un clon descartable. Solo después de verificar el respaldo nuevo y custodiar la frase anterior fuera del servidor, elimina `/var/lib/networld-vpn/backup.passphrase` si ya no deseas respaldos simétricos. Las copias antiguas conservan su formato y requieren su frase anterior. El comando de respaldo automático no vuelve a la modalidad simétrica si falla el destinatario.

Para restaurar una copia asimétrica, descífrala fuera del servidor, transfiere el paquete plano por SSH a un directorio privado del servidor de recuperación, usa `bash scripts/restore.sh /ruta/recovery.tar.gz` desde la instalación de versión compatible, y elimina la copia plana al finalizar. Valida el origen del respaldo por un canal independiente: el cifrado con clave pública por sí solo no autentica al emisor. Un compromiso del host puede exponer los datos actuales o falsificar copias futuras, pero no descifrar copias externas anteriores sin la clave privada. No guardes copias planas ni la clave privada de recuperación en el host VPN.
