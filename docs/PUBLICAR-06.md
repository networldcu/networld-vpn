# Publicar 0.6.0-beta.6 en el repositorio existente

No reinicializar Git ni forzar el push. Trabajar desde un clon limpio de `https://github.com/networldcu/networld-vpn`, nunca desde `/opt/networld-vpn` ni un respaldo. Desde un directorio nuevo con ZIP y SHA-256:

```bash
sha256sum -c networld-vpn-0.6.0-beta.6.zip.sha256 && \
unzip networld-vpn-0.6.0-beta.6.zip && \
git clone https://github.com/networldcu/networld-vpn.git nwv-publicacion-066 && \
cd nwv-publicacion-066 && \
test "$(git remote get-url origin)" = https://github.com/networldcu/networld-vpn.git && \
cp -a ../networld-vpn-0.6.0-beta.6/. . && \
test "$(cat VERSION)" = 0.6.0-beta.6 && \
git diff --check && git status --short && git diff --stat
```

Revisar archivos nuevos y modificados; no incluir `.env`, llaves, bases de datos, tokens ni respaldos. Configurar autor local si es necesario. Después:

```bash
git add -A
git diff --cached --stat
git commit -m 'NETWORLD VPN 0.6.0-beta.6'
git push origin main
```

En Actions → Tests, comprobar el último commit. Solo después de pasar CI:

```bash
git tag -a v0.6.0-beta.6 -m 'NETWORLD VPN 0.6.0-beta.6'
git push origin v0.6.0-beta.6
```

Comprobar workflow Publish beta or stable release. Ya no hay aprobación manual del borrador: el tag autoriza la publicación automática después de las pruebas, build, verificación del ZIP y acceso público a GHCR. Revisar los tres assets públicos, su hash y el manifiesto. Validar en clones de versiones de origen compatibles y en una VM con Docker compartido. Si falla, inspeccionar los logs; no reutilizar un tag publicado ni promover una beta a estable. Conservar snapshot y respaldo.
