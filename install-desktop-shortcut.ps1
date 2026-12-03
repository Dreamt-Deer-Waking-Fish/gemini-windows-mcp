param(
    [ValidatePattern('^https://[A-Za-z0-9.:-]+/?$')][string]$Origin,
    [ValidatePattern('^[A-Za-z0-9_-]+$')][string]$GitHubClientId,
    [ValidatePattern('^\d+$')][string]$GitHubUserId,
    [ValidatePattern('^[A-Za-z0-9-]+$')][string]$GitHubLogin,
    [ValidatePattern('^[^<>:"/\\|?*]+$')][string]$ShortcutName = 'Windows MCP',
    [switch]$Replace
)

$ErrorActionPreference = 'Stop'
$desktopPath = [Environment]::GetFolderPath('DesktopDirectory')
$shortcutPath = Join-Path $desktopPath ($ShortcutName + '.lnk')
if ((Test-Path -LiteralPath $shortcutPath) -and !$Replace) {
    throw 'This shortcut already exists. Rerun with -Replace to update it.'
}

$target = Join-Path $PSScriptRoot 'runtime\pythonw.exe'
if (!(Test-Path -LiteralPath $target -PathType Leaf)) {
    $target = Join-Path $PSScriptRoot '.venv\Scripts\pythonw.exe'
}
$script = Join-Path $PSScriptRoot 'desktop_app.py'
$icon = Join-Path $PSScriptRoot 'assets\windows-mcp.ico'
foreach ($file in @($target, $script, $icon)) {
    if (!(Test-Path -LiteralPath $file -PathType Leaf)) {
        throw "Missing required file: $file"
    }
}

$arguments = '"{0}"' -f $script
if ($Origin) { $arguments += ' --origin "{0}"' -f $Origin }
if ($GitHubClientId) { $arguments += ' --github-client-id "{0}"' -f $GitHubClientId }
if ($GitHubUserId) { $arguments += ' --github-user-id "{0}"' -f $GitHubUserId }
if ($GitHubLogin) { $arguments += ' --github-login "{0}"' -f $GitHubLogin }

$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($shortcutPath)
$shortcut.TargetPath = $target
$shortcut.Arguments = $arguments
$shortcut.WorkingDirectory = $PSScriptRoot
$shortcut.IconLocation = "$icon,0"
$shortcut.Description = 'Configure and run Windows MCP'
$shortcut.Save()

$saved = $shell.CreateShortcut($shortcutPath)
if ($saved.TargetPath -ne $target -or $saved.Arguments -ne $arguments -or $saved.IconLocation -ne "$icon,0") {
    throw 'The saved desktop shortcut did not match its expected settings.'
}
Write-Output $shortcutPath
