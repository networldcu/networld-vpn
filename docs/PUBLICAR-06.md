# Archivo histórico — beta.7

Para la 0.7.0-beta.1 usar [PUBLICAR-07.md](PUBLICAR-07.md). No repetir etiquetas ya publicadas.

# Publicar 0.6.0-beta.7 en el repositorio existente

No reinicializar Git ni forzar el push. Trabajar desde un clon limpio de `https://github.com/networldcu/networld-vpn`, nunca desde `/opt/networld-vpn` ni un respaldo. Desde un directorio nuevo con ZIP y SHA-256:

```bash
sha256sum -c networld-vpn-0.6.0-beta.7.zip.sha256 && \
unzip networld-vpn-0.6.0-beta.7.zip && \
git clone https://github.com/networldcu/networld-vpn.git nwv-publicacion-067 && \
cd nwv-publicacion-067 && \
test "$(git remote get-url origin)" = https://github.com/networldcu/networld-vpn.git && \
cp -a ../networld-vpn-0.6.0-beta.7/. . && \
test "$(cat VERSION)" = 0.6.0-beta.7 && \
git diff --check && git status --short && git diff --stat
```

Revisar archivos nuevos y modificados; no incluir `.env`, llaves, bases de datos, tokens ni respaldos. Configurar autor local si es necesario. Después:

```bash
git add -A
git diff --cached --stat
git commit -m 'NETWORLD VPN 0.6.0-beta.7'
git push origin main
```

En Actions → Tests, comprobar el último commit. Revisar además Security audit (report) y sus artefactos: pip-audit y Trivy. El workflow de release exige que la auditoría reutilizable termine correctamente antes de compilar/publicar. No etiquetar si la política bloquea hallazgos, el análisis no se ha ejecutado o no aceptas el riesgo residual explícito de la beta.7. Revisar `REVISION-SEGURIDAD-067-R3.md` y `security/beta-exceptions.json`. Solo después de pasar CI y revisar seguridad:

```bash
git tag -a v0.6.0-beta.7 -m 'NETWORLD VPN 0.6.0-beta.7'
git push origin v0.6.0-beta.7
```

Comprobar workflow Publish beta or stable release. Ya no hay aprobación manual del borrador: el tag autoriza la publicación automática después de las pruebas, build, verificación del ZIP y acceso público a GHCR. Revisar los tres assets de distribución, el informe adicional de seguridad, el hash y el manifiesto. Validar en clones de versiones de origen compatibles y en una VM con Docker compartido. Si falla, inspeccionar los logs; no reutilizar un tag publicado ni promover una beta a estable. Conservar snapshot y respaldo.

## Revisión de seguridad previa al tag

Si main ya contiene la primera beta.7 y no existe el tag ni el release, usar el mismo clon limpio y copiar encima los archivos del kit revisado después de verificar su SHA-256. Crear un nuevo commit, sin reescribir historia. Ver `REVISION-SEGURIDAD-067.md` y `REVISION-SEGURIDAD-067-R3.md`. Si el tag existe, no reutilizarlo ni modificar un release ya publicado.

**R4:** consultar REVISION-SEGURIDAD-067-R4.md. El release introduce el paquete GHCR networld-vpn-caddy; hacerlo público si GitHub lo crea privado y repetir el job fallido. No crear el tag antes de que pasen Tests y Security audit.
