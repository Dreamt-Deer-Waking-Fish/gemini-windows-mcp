param([string]$UvPath, [switch]$Dev)

$ErrorActionPreference = 'Stop'
$runtime = Join-Path $PSScriptRoot '.runtime'
$env:UV_PYTHON_INSTALL_DIR = Join-Path $runtime 'python'
$env:UV_CACHE_DIR = Join-Path $runtime 'cache'
$python = 'cpython-3.14-windows-x86_64-none'

Push-Location -LiteralPath $PSScriptRoot
try {
    if (-not $UvPath) {
        $uvCommand = Get-Command uv.exe -ErrorAction SilentlyContinue
        if ($uvCommand) {
            $UvPath = $uvCommand.Source
        } else {
            $bootstrap = Join-Path $runtime 'bootstrap'
            $UvPath = Join-Path $bootstrap 'bin\uv.exe'
            if (-not (Test-Path -LiteralPath $UvPath)) {
                py -m pip install --disable-pip-version-check --target $bootstrap 'uv==0.13.12'
                if ($LASTEXITCODE) { throw 'Could not install the project-local uv bootstrap.' }
            }
        }
    }

    & $UvPath python install $python --no-bin
    if ($LASTEXITCODE) { throw 'Could not install the project-local Python runtime.' }

    $syncArgs = @('sync', '--locked', '--python', $python)
    if ($Dev) { $syncArgs += @('--extra', 'dev') }
    & $UvPath @syncArgs
    if ($LASTEXITCODE) { throw 'Could not synchronize the locked dependencies.' }
} finally {
    Pop-Location
}
