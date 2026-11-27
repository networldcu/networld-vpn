# Publicar 0.6.0-beta.1 en el repositorio existente

No reinicializar Git ni forzar el push. Trabajar desde un clon limpio de `https://github.com/networldcu/networld-vpn`, nunca desde `/opt/networld-vpn` ni un respaldo. Desde un directorio nuevo con ZIP y SHA-256:

```bash
sha256sum -c networld-vpn-0.6.0-beta.1.zip.sha256
unzip networld-vpn-0.6.0-beta.1.zip
git clone https://github.com/networldcu/networld-vpn.git nwv-publicacion-06
cd nwv-publicacion-06
git status --short
cp -a ../networld-vpn-0.6.0-beta.1/. .
git status --short
git diff --check
git diff --stat
```

Revisar archivos nuevos y modificados; no incluir `.env`, llaves, bases de datos, tokens ni respaldos. Configurar autor local si es necesario. Después:

```bash
git add -A
git diff --cached --stat
git commit -m 'NETWORLD VPN 0.6.0-beta.1'
git push origin main
```

En Actions → Tests, comprobar el último commit. Solo después de pasar CI:

```bash
git tag -a v0.6.0-beta.1 -m 'NETWORLD VPN 0.6.0-beta.1'
git push origin v0.6.0-beta.1
```

Comprobar workflow Publish beta or stable release; descargar del borrador ZIP, SHA-256 y bootstrap. Inspeccionar ambas imágenes y comparar sus digests con `release-images.json`. Validar en una VM clonada desde 0.5.0-beta.1 conforme a ACTUALIZACION.md. Publicar únicamente como pre-release tras verificar. No sustituir los tags anteriores. El instalador remoto depende de publicar el release. Conservar respaldo y snapshot.
