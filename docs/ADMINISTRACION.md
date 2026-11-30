# NETWORLD VPN — actualización 0.3.0-beta.1 → 0.4.0-beta.1

Beta para laboratorio autorizado, no producción. Solo se admite esta ruta directa. Se conservan volúmenes, claves, contraseña, peers, cuotas, histórico y Caddy; la migración añade tablas y columnas SQLite. Las sesiones antiguas se invalidan. El usuario inicial de la cuenta migrada es `admin`, el correo está vacío y 2FA desactivado; no hay contraseña nueva ni predeterminada. Las cuotas y perfiles existentes se conservan; los perfiles aplicados como copia en versiones anteriores no se vinculan automáticamente. La zona horaria manual anterior se respeta. El actualizador añade `NWV_HOST_ZONE` con el valor detectado del anfitrión. No modifica NAT ni firewall. Realizar las pruebas en una VM clonada y conservar snapshot; la integración real no se ha validado en el entorno de generación.

## 1. Preparación

Como root, comprobar versión, contenedores, espacio libre y reloj:

```bash
cd /opt/networld-vpn
cat VERSION
docker compose ps
bash scripts/verify.sh
df -h /opt /root /var/lib/docker
timedatectl
```

La versión debe ser `0.3.0-beta.1`. Comprobar que el reloj está sincronizado antes de habilitar TOTP. Anotar acumulados, cuotas, número de peers y claves públicas desde el panel. No compartir claves privadas, QR, contraseñas ni backups. El actualizador construye imágenes antes de detener el servicio; necesita Internet, espacio para las imágenes, código y ambos volúmenes respaldados. Hay interrupción temporal. No ejecutar `install.sh` ni eliminar volúmenes. Subir ZIP y SHA-256 a `/root/` con un método de transferencia autorizado.

## 2. Actualizar

```bash
cd /root
sha256sum -c networld-vpn-0.4.0-beta.1.zip.sha256
unzip networld-vpn-0.4.0-beta.1.zip
cd networld-vpn-0.4.0-beta.1
less upgrade.sh
```

Salir de `less` con `q`. Solo continuar si el hash devuelve OK. Ejecutar:

```bash
bash upgrade.sh
```

Escribir `UPGRADE`. El script guarda código y etiquetas de las imágenes antiguas, compila imágenes nuevas, prepara el directorio de exportaciones cifradas, detiene panel y agente, obtiene respaldos fríos de los volúmenes, intercambia código e inicia el mismo proyecto Docker. Conservar la ruta de backup impresa. Los certificados Caddy permanecen en sus volúmenes. Ante interrupción, no repetir ciegamente: comprobar qué directorio y versión están activos y si el backup contiene el marcador `complete`. Si falta el directorio activo o el marcador, utilizar snapshot o recuperar manualmente con el administrador; no usar rollback a ciegas.

## 3. Verificar

```bash
cd /opt/networld-vpn
cat VERSION
docker compose ps
bash scripts/verify.sh
docker compose logs --tail=60 agent panel
```

Esperado: `0.4.0-beta.1`, agente y panel healthy, `Agent socket OK: True`, `History OK: True`, `Quotas OK: True`, forwarding `1`. El diagnóstico muestra último handshake, zona anfitriona, DNS y HTTPS local/LAN. Un fallo DNS público aislado no equivale a fallo del panel. Un handshake cero no prueba conectividad; la validación externa de WireGuard y cuotas permanece pendiente. No cambiar las reglas de red desde el actualizador.

## 4. Primer acceso y configuración

1. Abrir la URL administrativa habitual con certificado HTTPS válido. Iniciar sesión con `admin` y la contraseña anterior. Si se tenía una sesión abierta, volver a autenticar.
2. En Configuración → Mi cuenta, completar nombre, usuario y correo (opcional). Guardar con contraseña actual; se cierran todas las sesiones. Entrar con el nuevo usuario o correo. No se verifica titularidad del correo; no se usa para recuperar contraseña automáticamente.
3. En Configuración → Zona horaria elegir `auto` o una zona IANA de la lista. `auto` usa la zona detectada en el host durante instalación/actualización; se respeta el ajuste manual anterior hasta elegir auto. Las cuotas ya creadas conservan su zona. Si cambia la zona del host después, ejecutar `bash scripts/refresh-zone.sh` en `/opt/networld-vpn` (recrea solo panel). Las fechas se guardan en UTC; las estadísticas históricas tienen precisión de buckets horarios.
4. En Configuración → Autenticación de dos factores, verificar la contraseña, escanear QR en una aplicación TOTP, volver a introducir contraseña y confirmar código de seis dígitos. Guardar los diez códigos de recuperación una sola vez fuera del servidor. Al terminar se revocan sesiones; esperar el siguiente código si se acaba de usar uno. Confirmar que contraseña sola no concede acceso y que un código usado no se reutiliza. Verificar cierre de sesión y revocación desde Configuración.
5. No compartir QR TOTP, códigos ni capturas de configuración de autenticador. Si no hay recuperación, usar procedimiento local descrito abajo.

## 5. Validar administración avanzada

- Revisar datos, claves públicas, consumo y cuotas anteriores. No se asignan vencimientos ni perfiles dinámicos a peers migrados por defecto.
- Editar un peer de laboratorio: categoría y vencimiento opcional. Confirmar filtro de categorías. Un vencimiento bloquea el peer independientemente de suspensión manual; cambiar o eliminar fecha no levanta suspensión ni cuota agotada. El agente guarda vencimientos y los aplica aun con panel detenido tras una sincronización exitosa.
- En Cuotas, crear perfil y vincular un peer; cambiar el perfil y verificar en el plazo de reconciliación del panel (aprox. 30 s). El consumo de período se conserva; guardar cuota individual desvincula el perfil. No se permite eliminar un perfil vinculado. Control por muestreo de aproximadamente 5 s, no límite estricto por bytes. Probar primero el bloqueo real en laboratorio, después de resolver el problema de conectividad externa.
- En Notificaciones, elegir canales por evento. Correo desactivado inicialmente. SMTP requiere host, puerto, TLS/STARTTLS validado, remitente y destinatario; credenciales opcionales según servidor. Enviar prueba y comprobar recepción. Los avisos se observan aproximadamente cada minuto mientras el panel está activo; no son monitorización independiente, no hay reintento automático de envíos fallidos y los eventos de renovación muy antiguos no se reconstruyen.
- En Diagnóstico comprobar forwarding, NAT del contenedor, puerto, actividad reciente y TLS; no equivale a una prueba UDP externa. En Registros buscar por acción/ID y exportar CSV.
- En Copias de seguridad probar creación cifrada, descarga y restauración en clon, siguiendo [RESPALDOS.md](RESPALDOS.md). La creación, programación, retención y restauración se administran desde consola; el panel solo lista/descarga archivos cifrados y estado. No tiene socket Docker ni contraseña de respaldo.

## 6. Recuperación administrativa

Desde consola autorizada del anfitrión, root, en `/opt/networld-vpn`:

```bash
docker compose run --rm --no-deps panel python app.py create-admin
```

Introduce y confirma una contraseña nueva de al menos 14 caracteres. Conserva usuario, correo y 2FA; revoca sesiones. Para recuperar acceso si se perdieron autenticador y códigos de recuperación, el administrador del anfitrión puede ejecutar:

```bash
docker compose run --rm --no-deps panel python app.py reset-2fa
```

Confirmar `RESET-2FA`. Se revocan sesiones y se invalidan los códigos de recuperación; vuelve a activar TOTP tras recuperar el acceso. Para conocer el usuario registrado sin ver secretos:

```bash
docker compose exec -T panel python -c 'import account,model as m; c=m.db(); print(account.get(c)["username"]); c.close()'
```

## 7. Rollback a 0.3.0-beta.1

Usar el backup generado por esta actualización y verificar que tiene marcador `complete`. Los cambios posteriores (incluidos contraseña, 2FA, peers, cuotas e historial nuevo) no quedarán activos; se guarda copia separada de los volúmenes y código nuevos. Las exportaciones cifradas quedan fuera del directorio del proyecto. Antes de rollback, si habilitaste el temporizador de respaldo nuevo, deshabilítalo:

```bash
cd /opt/networld-vpn
bash scripts/backup-schedule.sh disable
```

Si nunca lo habilitaste, omite el comando. Ejecuta con la ruta real impresa por el actualizador:

```bash
cd /root/networld-vpn-0.4.0-beta.1
bash scripts/rollback.sh /root/networld-vpn-upgrade-YYYYMMDDTHHMMSSZ
```

Escribir `ROLLBACK`. El script restaura el código, imágenes anteriores y ambos volúmenes. Comprobar:

```bash
cd /opt/networld-vpn
cat VERSION
docker compose ps
bash scripts/verify.sh
```

Debe regresar a `0.3.0-beta.1`. Volver a utilizar su autenticación por contraseña. Revisar revocaciones, claves y contraseña restauradas antes de permitir acceso. No eliminar la copia posterior al rollback hasta comprobar todo. El rollback no ha sido probado con Docker real en esta entrega.

## Beta.3 (desarrollo)
Peers permite buscar nombre, IP, descripción y categoría, filtrar estado y DNS, ordenar y recordar tabla/tarjetas. Selecciona filas de la página (máximo 50) y confirma la acción masiva. Los iconos tienen ayuda y etiqueta accesible. En configuración del peer se crea/revoca el enlace de descarga temporal (1–1440 min); se consume una sola vez. Envía por canal seguro y no lo pegues en registros. En edición puedes generar o deshabilitar PSK y definir CIDR IPv4 permitidos. PSK nueva exige reimportar config/QR; conservar respaldo. AllowedIPs es ruta de cliente, no sustituye ACL. La ACL de servidor no reemplaza el firewall del host; verificar en laboratorio. Estadísticas individuales muestran tasas recientes cada cinco segundos. Tema automático en Configuración. Ver REVISION-073.md antes de instalar.
