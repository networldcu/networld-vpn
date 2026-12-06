# Portal de usuarios

El portal es independiente de WireGuard y de la administración. Cada usuario consulta únicamente sus propios datos y no puede modificar el servicio.

1. Desde Peers → Portal, habilita el acceso o comprueba el acceso ya generado.
2. Entrega la clave independiente y la URL HTTPS del portal por un canal seguro. Si la clave no está disponible, genera otra desde el panel.
3. El usuario abre la URL `/portal`, introduce su clave y consulta estado, cuotas, consumo e historial. Si utiliza una CA privada, verifica e importa la raíz según [HTTPS](HTTPS.md).
4. Desde el panel puedes regenerar o revocar la clave. Ambas operaciones invalidan sesiones previas. Eliminar el peer también revoca el acceso.

La actividad WireGuard se basa en handshakes observados, no duración exacta de sesiones. Un peer suspendido puede conservar acceso de lectura hasta que se revoque. No entregues contraseñas administrativas, PSK ni claves privadas WireGuard para entrar al portal. Mantén la separación de rutas del portal y administración si utilizas proxy externo.
