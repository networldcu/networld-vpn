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
