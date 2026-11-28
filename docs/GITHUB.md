# Guía histórica de publicación beta.7

**Para 0.7.0-beta.2 y posteriores, usar [PUBLICAR-07.md](PUBLICAR-07.md).** Los comandos siguientes documentan el flujo histórico, no etiquetar nuevamente la beta.7.

# Publicación de NETWORLD VPN 0.6.0-beta.7 en GitHub y GHCR

Repositorio oficial: `https://github.com/networldcu/networld-vpn`. Esta nueva beta aún no se ha publicado. El workflow oficial está limitado a ese repositorio. Se requiere acceso de propietario/administrador a la cuenta `networldcu` y permiso de publicar paquetes. La guía usa Git local, con autenticación ya configurada de forma segura. No subir `.env`, bases de datos, respaldos, claves, capturas de QR ni datos de instalaciones. Trabajar exclusivamente con el ZIP de código limpio, nunca con `/opt/networld-vpn` de una instalación.

Para el repositorio existente, seguir [PUBLICAR-06.md](PUBLICAR-06.md) sin reinicializar Git.

## 1. Crear el repositorio (solo si no existe)

En GitHub, New repository → owner `networldcu` → name `networld-vpn` → Public. Para un repositorio nuevo, no inicializar README, licencia o .gitignore; ya están en el kit. Si existe, clonar y revisar historial antes de integrar; no forzar push. Confirmar que Actions está habilitado y la organización permite publicar paquetes y crear releases con GITHUB_TOKEN. No crear PAT para el workflow: utiliza el token temporal y permisos limitados a contents:write y packages:write en el job de release.

## 2. Subir el código y ejecutar CI

En tu equipo de desarrollo, no en el servidor VPN:

```bash
sha256sum -c networld-vpn-0.6.0-beta.7.zip.sha256
unzip networld-vpn-0.6.0-beta.7.zip
cd networld-vpn-0.6.0-beta.7
# Revisar todos los archivos antes de git add; no debe haber secretos ni .env.
git init -b main
git add .
git status --short
git diff --cached --stat
git commit -m 'NETWORLD VPN 0.6.0-beta.7'
git remote add origin https://github.com/networldcu/networld-vpn.git
git push -u origin main
```

Abrir Actions → Tests y confirmar que pasa. El workflow prueba Python, sintaxis shell, Compose y build nativo. No equivale a una prueba de conectividad VPN ni a una auditoría. Revisar el historial de cambios y definir reglas de protección de main y etiquetas v* antes de publicar. Las acciones externas utilizan tags de versión mayor; fijar a SHAs auditados antes de producción.

## 3. Crear el tag

```bash
git tag -a v0.6.0-beta.7 -m 'NETWORLD VPN 0.6.0-beta.7'
git push origin v0.6.0-beta.7
```

Actions → Publish beta or stable release. Se comprueba que VERSION coincide con la etiqueta, se ejecutan tests, se compilan dos imágenes linux/amd64 y linux/arm64 con Buildx/QEMU y se publican con el tag `v0.6.0-beta.7`. Se publica automáticamente un release, con ZIP, SHA-256, bootstrap y manifiesto de digests dentro del ZIP. No se usa un tag latest como referencia de instalación. Los tags de beta se marcan prerelease; estable queda reservado a aprobación explícita. Si falla la publicación, revisar logs y permisos; no sobreescribir una beta ya publicada, emitir una nueva versión corregida.

## 4. Hacer públicas las imágenes y revisar

Desde la cuenta/organización, Packages → networld-vpn-agent → Package settings → Change visibility → Public. Repetir para networld-vpn-panel. Puede ser irreversible; revisar antes de confirmar. Si la organización restringe paquetes públicos, resolver con su propietario antes de publicar el release. El código no contiene secretos deliberados; comprobar igualmente el contenido y los logs. Las dos imágenes deben permitir descargas anónimas. Verificar desde una VM de prueba sin credenciales GHCR:

```bash
docker pull ghcr.io/networldcu/networld-vpn-agent:v0.6.0-beta.7
docker pull ghcr.io/networldcu/networld-vpn-panel:v0.6.0-beta.7
docker buildx imagetools inspect ghcr.io/networldcu/networld-vpn-agent:v0.6.0-beta.7
docker buildx imagetools inspect ghcr.io/networldcu/networld-vpn-panel:v0.6.0-beta.7
```

Confirmar amd64/arm64 y que los digests del índice coinciden con `release-images.json` del ZIP publicado. El workflow verifica acceso público a GHCR y el ZIP antes de publicar automáticamente como pre-release. Descargar los assets, comprobar el hash y probar instalación/actualización/rollback en un clon de laboratorio. No probar en producción. Revisar Releases y los tres archivos; si falla una subida puede quedar un borrador incompleto, no publicarlo manualmente sin revisar. La cuenta de usuario final no necesita token GHCR.

## 5. Distribuir después de publicar

Instalación nueva: descargar bootstrap del release, revisar y ejecutar de forma explícita en Ubuntu de laboratorio. `curl`, `python3` y `sha256sum` deben estar disponibles. El bootstrap ya no requiere `unzip`.

```bash
curl -fL --proto '=https' --proto-redir '=https' https://github.com/networldcu/networld-vpn/releases/download/v0.6.0-beta.7/networld-vpn-0.6.0-beta.7.bootstrap.sh -o networld-vpn-bootstrap.sh
# Opcional: revisar networld-vpn-bootstrap.sh antes de ejecutar
sudo bash networld-vpn-bootstrap.sh 0.6.0-beta.7 install
```

Para actualizar 0.6.0-beta.2 consultar [ACTUALIZACION.md](ACTUALIZACION.md). El ZIP de GitHub usa digests; el ZIP local sin manifiesto construye imágenes. En ambos casos revisar origen y conservar respaldos. El SHA-256 de un mismo repositorio y el digest de la imagen verifican integridad, no autentican independientemente al editor. Las imágenes base/dependencias no están totalmente fijadas por digest; firma independiente, attestations verificadas, SBOM, auditoría y pruebas ARM64/26.04 reales quedan pendientes.

Fuentes oficiales: https://docs.github.com/en/actions/tutorials/publish-packages/publish-docker-images ; https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry ; https://docs.docker.com/build/ci/github-actions/multi-platform/ ; https://docs.github.com/en/rest/releases/releases .
