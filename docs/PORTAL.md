# Portal de usuario / User portal — 0.6.0-beta.4

Beta para laboratorio. Requiere HTTPS confiable. El portal permite únicamente consultar el peer asociado a una clave independiente. No necesita crear una cuenta con usuario y contraseña. No utilizar las claves públicas, privadas o PSK de WireGuard. No es acceso administrativo.

## 1. Habilitar un peer de prueba

1. Entrar a NETWORLD VPN como administrador y abrir **Peers → Portal** del dispositivo correspondiente (también accesible desde Editar).
2. Verificar el nombre del peer y la URL generada; marcar la confirmación y pulsar **Habilitar y generar clave**.
3. Copiar la clave de 43 caracteres que se muestra una sola vez. Entregarla solo al usuario autorizado mediante un canal seguro. No colocarla en URLs, logs, tickets ni capturas. Se guarda únicamente su hash SHA-256; no se puede recuperar su texto original.
4. Abrir la URL en un perfil de navegador separado. Ejemplo: `https://vpn.example.org:8443/portal` para una instalación local con puerto 8443. Usar dominio y puerto reales mostrados por la instalación.
5. Ingresar la clave y revisar cuota, renovación, vencimiento, consumo y actividad observada. Las sesiones vencen después de 8 horas. El portal no entrega archivos .conf, QR, secretos ni permite editar o renovar cuotas.

Si el certificado es de una CA local, cada dispositivo deberá verificar la huella SHA-256 de la raíz por un canal administrativo confiable y confiar en dicha raíz según [HTTPS.md](HTTPS.md). Nunca desactivar validación TLS. Para público externo, preferir un certificado público válido o una CA gestionada de confianza.

## 2. Acceso y restricciones IP

En instalaciones con Caddy, `PANEL_ALLOWED_CIDRS` sigue siendo la lista de administración y no se cambia al actualizar. Si el administrador ya permite todas las IP, el portal estará accesible en las mismas condiciones; no se crean claves automáticamente. Cuando administración está restringida, el acceso adicional al portal se define aparte con `PANEL_PORTAL_ALLOWED_CIDRS`. Por defecto solo añade loopback. El matcher incluye rutas exactas del portal y sus dos recursos estáticos, no rutas de administración. Caddy usa la IP que observa directamente; verificar el comportamiento con el proxy y red reales.

Si se desea permitir el portal a IP adicionales **sin ampliar acceso administrativo**, hacer respaldo de `.env` con permisos privados, y editar o agregar una sola línea `PANEL_PORTAL_ALLOWED_CIDRS` con los CIDR autorizados. Ejemplo para un origen controlado: `PANEL_PORTAL_ALLOWED_CIDRS=192.0.2.10/32` (sustituir la IP de documentación por la autorizada). Para un servicio de laboratorio explícitamente abierto a cualquier IP, `0.0.0.0/0 ::/0` permite todas las IP; no se recomienda abrirlo antes de validar seguridad. Mantener `PANEL_ALLOWED_CIDRS` sin cambios. No habilitar acceso HTTP público ni publicar el backend directamente.

```bash
cd /opt/networld-vpn
cp -p .env /root/networld-vpn-env-before-portal
# Editar .env con un editor de confianza; no mostrar su contenido completo.
docker compose config --quiet
docker compose up -d --no-deps --force-recreate caddy
docker compose ps
```

Recrea únicamente Caddy (breve interrupción web). Comprobar desde origen permitido y no permitido: `/portal` accesible según ACL, `/login` y `/` restringidos como antes, claves incorrectas rechazadas. Si falla, restaurar la copia privada de `.env` y recrear Caddy. Para proxy externo, el administrador debe implementar el mismo aislamiento de rutas en su proxy y gestionar TLS; no se cambia automáticamente. Si existe firewall del proveedor, debe permitir solo las conexiones previstas. No modificar RouterOS.

## 3. Revocar o regenerar

En Peers → Portal, marcar confirmación y pulsar Regenerar clave o Revocar acceso. Ambas operaciones revocan todas las sesiones previas del peer. Regenerar emite otra clave; revocar lo deja sin acceso. Eliminar peer también revoca su acceso. No cambia la clave WireGuard ni la cuota. Un peer suspendido, vencido o bloqueado conserva acceso de lectura al portal hasta que se revoque explícitamente, para poder consultar su situación. Revisar revocaciones después de restaurar un respaldo. La clave es una credencial de portador; si se comparte o extravía, regenerar inmediatamente.

## 4. Datos y límites

- Cuotas de subida, descarga y combinadas, valores usados/restantes, renovación y estado según el último muestreo del agente. Si no se confirma el agente, no se indica que la cuota está vigente.
- Transferencia histórica por peer, últimos 7 días y totales; se filtra por su identidad y claves públicas históricas, que no se muestran al usuario.
- Handshakes observados y deduplicados desde esta beta (90 días; hasta 100 visibles). No son sesiones de inicio/cierre ni permiten determinar duración exacta. No se registran endpoints públicos, DNS ni contenido. Eventos de cuota (hasta 100).
- La autenticación utiliza cookies HTTPS HttpOnly, SameSite Strict, sesión almacenada como hash y protección CSRF. Límite global de 60 solicitudes de login por minuto, independiente de administración; podría provocar bloqueo temporal del portal por abuso. El proxy debe mitigar abusos adicionales. No se registran claves.
- Las consultas se realizan al cargar la página o al pulsar Actualizar. No hay gráficas de duración de conexiones ni actualización automática del portal en esta beta.

## 5. User portal (English)

In Peers → Portal, confirm and issue a unique access key; copy it once and deliver it securely. Open the displayed HTTPS `/portal` URL using a separate browser profile and enter that key. The peer sees only their own quotas, lifetime and seven-day usage, observed handshakes and quota events. The portal is read-only, disabled per peer by default, and independent of WireGuard credentials. Rotate/revoke the key to terminate all peer portal sessions; deletion also revokes access. Sessions expire after eight hours. Keep the existing admin CIDRs; the optional portal-only CIDR setting extends access only to exact portal routes and static assets. Validate allow and deny cases, TLS trust, two-peer isolation, logout, rotation and revocation before deployment. Handshakes do not represent session start/end or duration; retained for 90 days. See the Spanish instructions above for configuration and the upgrade guide for rollback.

## 0.6.0-beta.5

El portal muestra el isotipo oficial NETWORLD, favicon, consumo relativo a cada límite y transferencia restante con avisos visuales. Los límites independientes y combinados no se suman. Los recursos estáticos adicionales `/static/mark.png` y `/static/favicon.ico` están incluidos en la lista de rutas permitidas del portal Caddy; no se amplía el acceso a administración.

## 0.6.0-beta.6

En Configuración → Servicio VPN y portal personalizar el nombre comercial, mensaje y enlace de soporte HTTPS o mailto (por ejemplo un enlace HTTPS de WhatsApp o Telegram proporcionado por el administrador). Los textos se escapan; no se permite HTML. La marca NETWORLD permanece. El contenido autenticado consulta cada 15 segundos mientras la pestaña está visible, sin recargar toda la página; si falla, indica que los datos no se actualizaron. Al revocar la sesión, una consulta exitosa devuelve el login y retira el contenido. Los bonos activos aparecen junto a las cuotas y los eventos; el historial no contiene importes de bonos históricos si solo están disponibles en auditoría administrativa. No se modifican ACL ni claves existentes.
