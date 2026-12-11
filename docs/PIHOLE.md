# Pi-hole opcional

Pi-hole proporciona DNS filtrado para clientes VPN. Puedes elegirlo en el asistente inicial o activarlo posteriormente. Usa una distribución oficial con su manifiesto de imágenes intacto. Requiere Docker >=28, Compose >=2.33.1; sin escáner de vulnerabilidades en el servidor. Las dos arquitecturas se auditan en GitHub Actions antes de publicar; la activación descarga únicamente el digest del manifiesto oficial y comprueba las versiones mínimas de paquetes localmente. No se realiza un análisis de vulnerabilidades posterior a la publicación.

## Activar después de instalar

Desde SSH directo, con un respaldo verificado y en ventana de mantenimiento:

```bash
sudo -i
cd /opt/networld-vpn
bash scripts/pihole.sh enable
```

Selecciona una subred privada sin solapamientos, un puerto administrativo local (18081 sugerido) y DNS ascendentes. Confirma `ENABLE`. Guarda de forma segura la contraseña inicial mostrada en consola. Comprueba `bash scripts/pihole.sh status`. En nuevos peers Pi-hole aparece preseleccionado cuando está activo; los perfiles existentes no cambian automáticamente.

## HTTPS privado

Si el instalador no confirma el DNS/HTTPS privado, `RETRY` repite la fase, `SKIP` conserva Pi-hole DNS y la administración local por SSH sin HTTPS privado, y `PAUSE` deja la instalación pendiente. No se sobrescriben registros DNS existentes en conflicto. Para recuperar después, ejecuta `pihole.sh https-enable` o `pihole.sh setup` según el estado.


```bash
bash scripts/pihole.sh https-enable
```

Indica un dominio privado y confirma `HTTPS`. El nombre debe resolver a la puerta de enlace de la VPN. No se abre un puerto público de administración. Autoriza los peers administrativos desde el panel NETWORLD VPN; si no hay peers puedes crear el primero con `bash scripts/pihole.sh first-admin`. Conecta el peer autorizado y abre la URL privada indicada. Para exportar la CA pública:

```bash
bash scripts/pihole.sh ca /root/pihole-ca.crt
openssl x509 -in /root/pihole-ca.crt -noout -fingerprint -sha256
```

Verifica la huella antes de importar la CA. No compartas la clave privada ni desactives HTTPS. Comprueba que un peer no autorizado no accede a administración.

## Contraseña y mantenimiento

`bash scripts/pihole.sh control-enable` habilita el cambio de contraseña desde el panel NETWORLD VPN; confirma `CONTROL`. La contraseña de Pi-hole es diferente de la de NETWORLD VPN. Para deshabilitar el control: `bash scripts/pihole.sh control-disable`. No se monta el socket Docker en el panel.

`bash scripts/pihole.sh status` comprueba salud y DNS TCP/UDP. La monitorización opcional del certificado y de estadísticas agregadas puede programarse con `scripts/pihole-cert-schedule.sh` y `scripts/pihole-summary-schedule.sh` (`enable`, `status`, `disable`, según corresponda). El certificado privado no se renueva automáticamente. No sustituyas manualmente los digests de las imágenes.

La desactivación del complemento debe hacerse desde consola con `bash scripts/pihole.sh disable` tras verificar respaldos y configurar DNS alternativo para los peers afectados. Lee las confirmaciones y comprueba resolución después.
