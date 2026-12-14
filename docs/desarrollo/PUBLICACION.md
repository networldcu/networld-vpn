# Publicación interna NETWORLD VPN — DEV / PROD / Windows

Este procedimiento es para mantenedores, no para usuarios. La instalación rápida está en [INSTALACION](../INSTALACION.md).

## Operador NETWORLD: publicar desde Windows

CI en PROD genera un candidato auditado y, para un tag autorizado, deja **un borrador** sin publicar. Descarga el artefacto `distribution-candidate` de esa ejecución y los cuatro assets del borrador con una cuenta autorizada. Comprueba SHA/árbol, manifiesto de imágenes, informes y hashes contra la ejecución aprobada y el laboratorio; no firmes una distribución simplemente porque llegó de GitHub. Si la auditoría bloquea hallazgos, detén el proceso. No reutilices ni sustituyas assets de un borrador parcial: revisa y usa un nuevo candidato/versionado, no `--clobber`.

En el PC Windows confiable, sitúate en el directorio con los cuatro assets y usa GnuPG. Solo después de cotejar los hashes de cada asset contra los auditados:

```powershell
$ErrorActionPreference = 'Stop'
$V = '0.7.0-beta.15'
$N = "networld-vpn-$V"
$FP = '0A5F53C6F5BF8F6445E862658404EE9360B5EBAA'
$Files = @("$N.zip", "$N.zip.sha256", "$N.bootstrap.sh", "$N.security-report.zip")
$M = "$N.signed.sha256"
if ((Test-Path $M) -or (Test-Path "$M.sig")) { throw 'No sobrescribir' }
$Lines = foreach ($F in $Files) { "$((Get-FileHash -LiteralPath $F -Algorithm SHA256).Hash.ToLowerInvariant())  $F" }
[IO.File]::WriteAllText((Join-Path (Get-Location).Path $M), (($Lines -join "`n") + "`n"), [Text.UTF8Encoding]::new($false))
gpg --local-user "$FP!" --digest-algo SHA256 --detach-sign --output "$M.sig" $M
if ($LASTEXITCODE -ne 0) { throw 'Firma fallida' }
gpg --verify "$M.sig" $M
if ($LASTEXITCODE -ne 0) { throw 'Verificacion fallida' }
```

Adjunta exclusivamente los dos archivos de firma al borrador. Antes de publicar, descarga los seis assets del borrador desde una segunda máquina autorizada y verifícalos con la clave pública fijada, sin ejecutar instalador; usa [FIRMAS](../FIRMAS.md) hasta `sha256sum`, sin ejecutar el bootstrap. Publica manualmente solo después de comprobar firma, hashes y resultados CI. Repite verificación pública sin credenciales tras publicar. Nunca subas la clave privada a GitHub, Actions, servidores ni al kit. Conserva el certificado de revocación y copias offline comprobadas. La release pública no debe editarse ni sobrescribir assets; activa inmutabilidad de releases en GitHub si está disponible y valida la configuración por separado.

## Rotación y revocación

La huella es deliberadamente fija. No se acepta una clave distinta mediante una variable ni se confía en una clave empaquetada con la distribución. Si hay sospecha de exposición, suspende publicación, investiga, revoca y publica una nueva huella por canales independientes. Actualiza y autentica el verificador por esos canales antes de firmar con otra clave; no confíes solo en una firma de transición emitida por una clave posiblemente comprometida. La rotación automática y la protección global contra replay/freeze requieren un diseño separado; no se afirman implementadas.

La clave pública se versiona en `security/networld-release.gpg` para que la instalación rápida solo dependa de GitHub. Comprueba la huella fijada con un canal independiente antes de incorporar el archivo. La clave privada nunca se copia.
