# HTTPS y servidores compartidos

| Modo | Uso |
|---|---|
| `caddy` | Certificado público automático; puertos TCP 80 y 443 libres y accesibles, DNS correcto |
| `local` | CA privada Caddy; puerto alternativo libre (8443 sugerido) |
| `custom` | Certificado PEM y clave propios; puerto libre |
| `external` | Proxy HTTPS existente; backend HTTP solo en loopback |

El asistente detecta conflictos y no detiene otros servicios. Un puerto alternativo no obtiene por sí solo un certificado público. Revisa firewall y DNS. En modo externo, el proxy debe conservar el Host correcto, aplicar HTTPS y proteger el backend local.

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
