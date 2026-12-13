# HTTPS y servidores compartidos

| Modo | Uso |
|---|---|
| `caddy` | Certificado público automático; puertos TCP 80 y 443 libres y accesibles, DNS correcto |
| `manual` | Let’s Encrypt DNS-01 manual; puerto alternativo, registro TXT público, intervención en la renovación |
| `local` | CA privada Caddy; puerto alternativo libre (8443 sugerido) |
| `custom` | Certificado PEM y clave propios; puerto libre |
| `external` | Proxy HTTPS existente; backend HTTP solo en loopback |

El asistente detecta los puertos 80 y 443, incluidos los publicados por Docker. Si ambos están libres propone Caddy ACME automático; el DNS público y el firewall también deben permitir la validación. Si alguno está ocupado, muestra solo DNS-01 manual o CA privada local. Los modos avanzados `custom` y `external` siguen disponibles escribiendo su nombre de forma explícita. No detiene otros servicios ni publica los puertos 80/443 para DNS-01. Un puerto alternativo no obtiene por sí solo un certificado público. Revisa firewall y DNS. En modo externo, el proxy debe conservar el Host correcto, aplicar HTTPS y proteger el backend local.

## Recuperación durante la instalación

Si Caddy no inicia o no se verifica la emisión automática en un plazo acotado, el asistente ofrece `RETRY`, `LOCAL`, `TXT` o `PAUSE`. `LOCAL` configura una CA privada en un puerto alternativo libre; `TXT` usa esa CA temporal y continúa con DNS-01 manual. No se recrean usuarios, claves ni volúmenes ni se detienen servicios de otros proyectos. En caso de fallo al cambiar el modo, se intenta restaurar la configuración anterior.

Un HTTPS local verificado con SNI y cadena válida no implica acceso público desde otros equipos. Si falla únicamente la ruta DNS normal, el asistente permite conservar el certificado (`KEEP`, predeterminado) o cambiar método (`CHANGE`); comprueba DNS, NAT, puertos y firewall desde otra red. La CA privada no resuelve problemas de encaminamiento. No se usa `curl -k`.

## CA local

```bash
sudo -i
cd /opt/networld-vpn
bash scripts/export-ca.sh
openssl x509 -in tls-trust/root.crt -noout -subject -fingerprint -sha256
```

Copia únicamente `tls-trust/root.crt` por un canal autorizado. Compara la huella por un canal independiente antes de confiar en esa CA en tu navegador o sistema. Nunca exportes su clave privada ni desactives TLS. Accede a la URL HTTPS y puerto que muestra el instalador.

## Certificado propio

Selecciona `custom` y proporciona las rutas de cadena PEM y clave coincidente sin passphrase. El propietario gestiona renovación; protege los PEM y conserva respaldos. En modo `external`, configura los certificados en tu proxy. No expongas el backend HTTP públicamente.

La restricción IP del panel es una opción avanzada; la autenticación sigue siendo obligatoria. La administración privada de Pi-hole tiene permisos independientes por peer. Ver [Pi-hole](PIHOLE.md) y [Actualización](ACTUALIZACION.md).

## Let's Encrypt mediante TXT manual

1. Elige `manual` o la primera opción cuando 80/443 están ocupados, y un puerto HTTPS libre. Tras confirmar `INSTALL`, se levanta inicialmente el panel con CA privada. El asistente solicita correo ACME y confirmación `ACME` para aceptar [las condiciones](https://letsencrypt.org/repository/) e instalar las dependencias APT `certbot` y `dnsutils` si faltan. No se solicitan credenciales de DNS.
2. Crea en el DNS **público** el TXT exacto que muestra la consola (nombre `_acme-challenge.<tu dominio>`; TTL 300 si es posible). No borres otros valores TXT. Pulsa Enter cuando esté publicado. El controlador compara el valor exacto en dos resolutores públicos (1.1.1.1 y 8.8.8.8) antes de permitir que Let's Encrypt valide; la CA decide finalmente si la validación es correcta. El host necesita acceso saliente a esos DNS y a ACME.
3. Si no aparece, vuelve a comprobar sin crear otra solicitud. El desafío espera hasta 15 minutos. Si falla o cancelas, se conserva la CA privada. Escribe `LOCAL` para continuar explícitamente con ella, `RETRY` para reintentar o `PAUSE` para reanudar más tarde. Si estás reintentando, espera al menos un minuto desde el inicio anterior.
4. Cuando se obtiene un certificado, se comprueba nombre, vigencia, clave y cadena pública antes de instalarlo. Se recrea únicamente Caddy al migrar por primera vez (puede haber una breve reconexión web); WireGuard y Pi-hole no se reinician por el cambio TLS. Las renovaciones recargan Caddy y verifican el certificado presentado por HTTPS. Si falla la comprobación, se intenta recuperar el certificado y la configuración anterior. Si el proceso se interrumpe, comprueba desde SSH antes de repetir. El certificado y su clave se conservan en el volumen privado `caddy-data`, incluido en los respaldos existentes de Caddy. Elimina únicamente el valor TXT utilizado cuando el proceso termine.

### Activar desde una instalación existente con CA privada

Después de actualizar a una versión compatible, sin reinstalar:

```bash
sudo bash /opt/networld-vpn/scripts/certificates.sh enable
```

El comando habilita un socket Unix restringido a solicitudes DNS-01. Los datos de la cuenta ACME se guardan en `/var/lib/networld-vpn/acme` (root-only); guarda una copia privada adicional si necesitas conservar la cuenta ACME al migrar de host. El panel no recibe credenciales, claves privadas ni acceso a Docker. En **Servidor VPN → Let's Encrypt · DNS-01 manual**, solicita emitir/renovar, autentícate con la contraseña actual y TOTP si está habilitado, espera la actualización automática del estado, copia el TXT y pulsa comprobar. También puedes emitir desde SSH:

```bash
sudo bash /opt/networld-vpn/scripts/certificates.sh issue
```

Si Certbot determina que su certificado sigue vigente y no corresponde renovarlo, reutiliza el certificado almacenado. Se respetan sus ventanas de renovación y límites de emisión; no se fuerza una nueva emisión en cada clic. Una vez llegado el momento de renovar, el registro TXT suele cambiar; repetir el proceso manual. No existe renovación automática de TXT sin integración con el DNS. Las notificaciones de vencimiento utilizan las preferencias existentes de panel y SMTP; se avisa al llegar a un tercio de la vida útil (mínimo 15 días), 15, 7 y los últimos tres días. Si vence el certificado, el panel dará error TLS; el túnel WireGuard no depende de él. Usa SSH directo para renovar si no puedes entrar al panel.

### Recuperación y desactivar el control

```bash
sudo bash /opt/networld-vpn/scripts/certificates.sh disable
```

Esto desactiva el socket y detiene una solicitud en curso, pero no elimina el certificado activo. No se cambia el modo HTTPS automáticamente. Antes de actualizar o revertir, desactiva el control si estaba habilitado y vuelve a habilitarlo solo en una versión que lo soporte. Si Caddy no se recupera después de un fallo, revisa `docker compose logs caddy` y `journalctl -u networld-vpn-certificate.service` desde SSH. Los registros privados de Certbot están bajo `/var/lib/networld-vpn/acme/logs`. No publiques claves ni esos registros completos.

R2 comprueba y normaliza los permisos del código del anfitrión al instalar, actualizar o habilitar el controlador. El plazo del TXT (15 minutos) se muestra en el panel; si expira, inicia una nueva solicitud. Si estás escribiendo la contraseña o el TOTP, no se recarga la página automáticamente. Los detalles de errores de rutas se registran en el journal del anfitrión; no se exponen claves ni credenciales.

Para protección contra abuso y configuración segura de proxies, consulta [Autenticación](AUTENTICACION.md).

Beta.13 aplica HSTS en Caddy automático, certificado personalizado y certificado manual. El modo CA privada temporal no lo fuerza, para no interferir en la recuperación de certificados. Si se usa un proxy externo, el administrador debe configurar allí HSTS cuando HTTPS esté estable. No se usa `includeSubDomains` ni preload. Caddy integrado elimina las capacidades Linux salvo NET_BIND_SERVICE; comprobar los cuatro modos y ACME en laboratorio.
