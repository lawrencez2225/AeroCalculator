# Run in a dedicated PowerShell process. Dot-source for development or use -Action to clean.
[CmdletBinding()]
param([ValidateSet('Enter','Preview','Cache','Clean')][string]$Action = 'Enter')
$ErrorActionPreference = 'Stop'
$Project = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$Dev = Join-Path $Project '.local-dev'
$Marker = Join-Path $Dev 'manifest.json'
$Parts = @('tools','python','venv','cache','downloads','temp','build','preview','home')
function Assert-AeroLocalPath([string]$Path) {
    $at = [IO.Path]::GetFullPath($Path)
    if (-not ($at -eq $Dev -or $at.StartsWith($Dev + '\',[StringComparison]::OrdinalIgnoreCase))) { throw "Outside project development root: $at" }
    while ($at) {
        if (Test-Path -LiteralPath $at) {
            $item = Get-Item -Force -LiteralPath $at
            if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Link or junction refused: $at" }
        }
        $at = [IO.Path]::GetDirectoryName($at)
    }
}
if ([Environment]::OSVersion.Platform -ne 'Win32NT' -or $Dev -notlike 'D:\*') { throw 'Local environment requires a Windows project on D:.' }
if ($Action -eq 'Enter' -and $PSVersionTable.PSVersion.Major -lt 7) { throw 'Development uses PowerShell 7. Preview/Cache/Clean also support Windows PowerShell 5.1.' }
Assert-AeroLocalPath $Dev
if (-not (Test-Path -LiteralPath $Dev)) {
    if ($Action -ne 'Enter') { Write-Output 'No project-managed environment remains.'; return }
    [void][IO.Directory]::CreateDirectory($Dev)
    [ordered]@{ owner='AeroCalculator-local-v1'; root=$Dev; directories=$Parts; downloads=@() } |
        ConvertTo-Json | Set-Content -LiteralPath $Marker -Encoding utf8NoBOM
}
Assert-AeroLocalPath $Marker
$manifest = Get-Content -LiteralPath $Marker -Raw | ConvertFrom-Json
if ($manifest.owner -ne 'AeroCalculator-local-v1' -or $manifest.root -ne $Dev -or ($manifest.directories -join '|') -ne ($Parts -join '|')) { throw "Incorrect ownership manifest: $Marker" }
foreach ($asset in $manifest.downloads) {
    Assert-AeroLocalPath $asset.path
    if ([IO.Path]::GetFullPath($asset.path) -ne $asset.path -or
        -not $asset.path.StartsWith("$Dev\downloads\",[StringComparison]::OrdinalIgnoreCase) -or
        $asset.sha256 -notmatch '^[0-9a-fA-F]{64}$') { throw 'Invalid download entry.' }
}
foreach ($part in $Parts) { Assert-AeroLocalPath (Join-Path $Dev $part) }
if ($Action -ne 'Enter') {
    # Inspect every level without following junctions or symlinks.
    function Measure-AeroFolder([string]$Folder) {
        [long]$total = 0
        foreach ($entry in ([IO.DirectoryInfo]$Folder).EnumerateFileSystemInfos()) {
            if ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Link refused: $($entry.FullName)" }
            if ($entry.Attributes -band [IO.FileAttributes]::Directory) { $total += Measure-AeroFolder $entry.FullName } else { $total += $entry.Length }
        }
        return $total
    }
    $selected = if ($Action -eq 'Cache') { @('cache','temp') } else { $Parts }
    $targets = @()
    [long]$size = 0
    foreach ($file in Get-ChildItem -LiteralPath $Dev -Force) {
        if ($file.Name -eq 'manifest.json') { continue }
        if ($file.Name -notin $Parts -or -not $file.PSIsContainer) { throw "Unmanaged entry: $($file.FullName)" }
        $amount = Measure-AeroFolder $file.FullName
        Write-Output "$($file.Name)  $amount bytes"
        if ($file.Name -in $selected) { $size += $amount; $targets += $file.FullName }
    }
    $known = @{}
    foreach ($asset in $manifest.downloads) {
        if ($known.ContainsKey($asset.path)) { throw 'Duplicate download manifest entry.' }
        $known[$asset.path] = $asset.sha256
    }
    if (Test-Path -LiteralPath "$Dev\downloads") {
        foreach ($file in Get-ChildItem -LiteralPath "$Dev\downloads" -File -Recurse -Force) {
            if (-not $known.ContainsKey($file.FullName)) { throw "Unknown download preserved: $($file.FullName)" }
            if ((Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash -ne $known[$file.FullName]) { throw "Changed download preserved: $($file.FullName)" }
        }
    }
    Write-Output "$($known.Count) registered downloads. Checked all present files."
    if ($Action -eq 'Preview') { Write-Output "$size bytes total"; return }
    foreach ($target in $targets) {
        Assert-AeroLocalPath $target
        Remove-Item -LiteralPath $target -Recurse -Force
        if (Test-Path -LiteralPath $target) { throw "Cleanup incomplete: $target" }
    }
    if ($Action -eq 'Clean') {
        if (@(Get-ChildItem -LiteralPath $Dev -Force).Count -ne 1) { throw 'Unexpected new files.' }
        Remove-Item -LiteralPath $Marker -Force
        [IO.Directory]::Delete($Dev,$false)
        if (Test-Path -LiteralPath $Dev) { throw 'Incomplete cleanup.' }
    } elseif ($Action -eq 'Cache') {
        foreach ($directory in @('cache','temp')) {
            if (Test-Path -LiteralPath (Join-Path $Dev $directory)) { throw "Residual files in $directory" }
        }
    }
    Write-Output "Cleared $size bytes of managed files."
    return
}
foreach ($part in $Parts) { [void][IO.Directory]::CreateDirectory((Join-Path $Dev $part)) }
$env:AERO_DEV = $Dev
$env:TMP = $env:TEMP = $env:TMPDIR = "$Dev\temp"
$env:SQLITE_TMPDIR = "$Dev\temp"
$env:GH_NO_UPDATE_NOTIFIER = $env:GH_NO_EXTENSION_UPDATE_NOTIFIER = $env:GH_PROMPT_DISABLED = '1'
$env:GIT_TERMINAL_PROMPT = '0'
$env:GIT_LFS_SKIP_SMUDGE = '1'
$env:PYTHONNOUSERSITE = $env:PYTHONDONTWRITEBYTECODE = $env:PYTHONUTF8 = '1'
$env:PYTHONPYCACHEPREFIX = "$Dev\cache\pyc"
$env:PYTHONUSERBASE = "$Dev\home\python"
$env:UV_CACHE_DIR = "$Dev\cache\uv"
$env:UV_PYTHON_INSTALL_DIR = "$Dev\python"
$env:UV_PYTHON_BIN_DIR = "$Dev\tools"
$env:UV_PYTHON_INSTALL_REGISTRY = '0'
$env:UV_NO_CONFIG = '1'
$env:UV_PROJECT_ENVIRONMENT = "$Dev\venv"
$env:UV_LINK_MODE = 'copy'
$env:UV_TOOL_DIR = "$Dev\tools"
$env:UV_TOOL_BIN_DIR = "$Dev\tools"
$env:PIP_CACHE_DIR = "$Dev\cache\pip"
$env:PIP_DISABLE_PIP_VERSION_CHECK = '1'
$env:MPLCONFIGDIR = "$Dev\cache\matplotlib"
$env:XDG_CACHE_HOME = "$Dev\cache"
$env:XDG_CONFIG_HOME = "$Dev\home"
$env:XDG_DATA_HOME = "$Dev\home\data"
$env:PYINSTALLER_CONFIG_DIR = "$Dev\cache\pyinstaller"
$env:AEROCALCULATOR_HOME = "$Dev\preview\data"
$env:QT_DISABLE_SHADER_DISK_CACHE = '1'
$env:QT_FORCE_STDERR_LOGGING = '1'
$env:QT_OPENGL_DLL = 'opengl32.dll'
$env:QML_DISABLE_DISK_CACHE = '1'
$env:PYTEST_ADDOPTS = "-p no:cacheprovider"
$env:PYTHONPATH = "$Project\src"
$Py = "$Dev\venv\Scripts\python.exe"
$Uv = "$Dev\tools\uv.exe"
function Enter-AeroToolIsolation {
    # For development processes only. Don't redirect an existing GitHub login.
    $env:LOCALAPPDATA = "$Dev\home\local"
    $env:APPDATA = "$Dev\home\roaming"
    $env:USERPROFILE = $env:HOME = "$Dev\home"
    $env:HOMEDRIVE = 'D:'
    $env:HOMEPATH = $env:HOME.Substring(2)
    foreach ($p in @($env:LOCALAPPDATA,$env:APPDATA)) { [void][IO.Directory]::CreateDirectory($p) }
}
function Register-AeroDownload([string]$Path,[string]$Source) {
    Assert-AeroLocalPath $Path
    if ([IO.Path]::GetFullPath($Path) -ne $Path -or
        -not $Path.StartsWith("$Dev\downloads\",[StringComparison]::OrdinalIgnoreCase)) { throw 'Download outside staging area' }
    $m = Get-Content -LiteralPath $Marker -Raw | ConvertFrom-Json
    $m.downloads = @($m.downloads | Where-Object path -ne $Path) + @([ordered]@{
        source=$Source; path=$Path; sha256=(Get-FileHash -LiteralPath $Path).Hash
    })
    $m | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $Marker -Encoding utf8NoBOM
}
