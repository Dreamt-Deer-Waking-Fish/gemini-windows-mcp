param(
    [Parameter(Mandatory)][string]$Origin,
    [Parameter(Mandatory)][string]$GitHubClientId,
    [Parameter(Mandatory)][string]$GitHubUserId,
    [switch]$UpdateCredentials
)

$ErrorActionPreference = 'Stop'
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$launcher = Join-Path $PSScriptRoot 'start_gemini.py'
$store = Join-Path $PSScriptRoot '.runtime\credentials'
$credentialFile = Join-Path $store 'gemini-desktop.clixml'

if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Python was not found. Run install-local.ps1 first.'
}

if ($UpdateCredentials -or -not (Test-Path -LiteralPath $credentialFile -PathType Leaf)) {
    Write-Host 'First setup: paste both credentials into the hidden prompts.'
    $secrets = [pscustomobject]@{
        GitHub = Read-Host 'GitHub OAuth Client Secret' -AsSecureString
        Ngrok = Read-Host 'ngrok Authtoken' -AsSecureString
    }
    if ($secrets.GitHub.Length -eq 0 -or $secrets.Ngrok.Length -eq 0) {
        throw 'Both credentials are required.'
    }
    New-Item -ItemType Directory -Force -Path $store | Out-Null
    $staged = Join-Path $store ([guid]::NewGuid().ToString('N') + '.clixml')
    $secrets | Export-Clixml -LiteralPath $staged
    if ($UpdateCredentials -and (Test-Path -LiteralPath $credentialFile -PathType Leaf)) {
        [IO.File]::Replace($staged, $credentialFile, [NullString]::Value)
    } else {
        [IO.File]::Move($staged, $credentialFile)
    }
    Write-Host 'Credentials saved using Windows encryption for this account.'
} else {
    $secrets = Import-Clixml -LiteralPath $credentialFile
}

if ($secrets.GitHub -isnot [Security.SecureString] -or $secrets.Ngrok -isnot [Security.SecureString] `
        -or $secrets.GitHub.Length -eq 0 -or $secrets.Ngrok.Length -eq 0) {
    throw 'The stored credentials are invalid. Run this script with -UpdateCredentials.'
}

$previousGitHub = $env:GEMINI_MCP_GITHUB_CLIENT_SECRET
$previousNgrok = $env:NGROK_AUTHTOKEN
try {
    $env:GEMINI_MCP_GITHUB_CLIENT_SECRET = [Net.NetworkCredential]::new('', $secrets.GitHub).Password
    $env:NGROK_AUTHTOKEN = [Net.NetworkCredential]::new('', $secrets.Ngrok).Password
    & $python $launcher --profile desktop --origin $Origin `
        --github-client-id $GitHubClientId --github-user-id $GitHubUserId
    if ($LASTEXITCODE) {
        throw "The launcher exited with code $LASTEXITCODE. Stop any existing Gemini gateway before retrying."
    }
} finally {
    $env:GEMINI_MCP_GITHUB_CLIENT_SECRET = $previousGitHub
    $env:NGROK_AUTHTOKEN = $previousNgrok
    $secrets.GitHub.Dispose()
    $secrets.Ngrok.Dispose()
}
