# Utilidad de desarrollo: no forma parte del motor de Lexora.
# No cambia políticas de PowerShell ni solicita tokens en texto plano.
$ErrorActionPreference = 'Stop'
$source = Split-Path -Parent $PSScriptRoot
$target = Join-Path $HOME ('lexora-publicacion-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
$repo = 'https://github.com/MaraMaqueira/lexora.git'
if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw 'Instalá Git o usá GitHub Desktop/interfaz web.' }
git clone --branch main $repo $target
if ($LASTEXITCODE -ne 0) { throw 'No se pudo clonar el repositorio.' }
$files = @('README.md','QA.md','CHANGELOG.md','main.py','requirements.txt','requirements-build.txt','iniciar_windows.bat','iniciar_linux.sh','.gitignore','.github/workflows/build.yml','examples/espanso-demo.yml','lexora/__init__.py','lexora/core.py','lexora/store.py','lexora/platforms.py','lexora/instance.py','lexora/ui.py','lexora/activation.py','lexora/uia_context.py','lexora/win_hotkeys.py','scripts/build_linux.sh','scripts/build_windows.bat','scripts/portable_linux.sh','scripts/portable_windows.bat','scripts/publicar_github.ps1','tests/test_core.py','tests/test_regression.py','tests/test_ui.py','tests/test_platform_03.py')
foreach ($f in $files) {
    $dest = Join-Path $target $f
    New-Item -ItemType Directory -Force (Split-Path -Parent $dest) | Out-Null
    Copy-Item -LiteralPath (Join-Path $source $f) -Destination $dest -Force
}
Push-Location $target
try {
    git status --short
    git diff --stat
    if ((Read-Host 'Publicar estos archivos en el repositorio público (escribí PUBLICAR)') -cne 'PUBLICAR') { Write-Host "Cancelado. Copia local en $target"; exit 0 }
    git add -- $files
    if ($LASTEXITCODE -ne 0) { throw 'No se pudieron preparar los archivos.' }
    git diff --cached --stat
    git commit -m 'Lexora 0.3.0 - Windows 11 and Manjaro validation candidate'
    if ($LASTEXITCODE -ne 0) { throw 'No se creó el commit. Revisá identidad Git o cambios existentes.' }
    git push origin main
    if ($LASTEXITCODE -ne 0) { throw "No se publicó. Revisá permisos y el repositorio local: $target. No forzar push." }
    Write-Host 'Publicación finalizada: https://github.com/MaraMaqueira/lexora'
} finally { Pop-Location }
