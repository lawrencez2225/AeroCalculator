# Exercise a copy of the cleaner against a disposable, isolated fixture.
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'local.ps1')
Enter-AeroToolIsolation
$fixture = Join-Path "$Dev\build" ("cleanup-" + [Guid]::NewGuid().ToString('N'))
Assert-AeroLocalPath $fixture
foreach ($d in @('src','tools','UserProjects')) {
    [void][IO.Directory]::CreateDirectory((Join-Path $fixture $d))
}
$scriptFile = Join-Path $fixture 'tools\local.ps1'
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'local.ps1') -Destination $scriptFile
$fixtureDev = Join-Path $fixture '.local-dev'
$projectFile = Join-Path $fixture 'UserProjects\user.aero'
$source = Join-Path $fixture 'src\code.py'
[IO.File]::WriteAllText($projectFile,'must survive')
[IO.File]::WriteAllText($source,'# protected')
& {
    . $scriptFile
    Enter-AeroToolIsolation
    if ($Dev -ne $fixtureDev) { throw 'Unexpected fixture root.' }
    foreach ($name in 'TEMP','TMP','PIP_CACHE_DIR','UV_CACHE_DIR','UV_PYTHON_INSTALL_DIR','AEROCALCULATOR_HOME','APPDATA','LOCALAPPDATA','MPLCONFIGDIR') {
        Assert-AeroLocalPath ([Environment]::GetEnvironmentVariable($name))
    }
    [IO.File]::WriteAllText("$Dev\cache\test",'cache')
    [IO.File]::WriteAllText("$Dev\downloads\test",'known')
    [IO.File]::WriteAllText("$Dev\tools\test",'tool')
    Register-AeroDownload "$Dev\downloads\test" 'local test'
}
$manifestPath = Join-Path $fixtureDev 'manifest.json'
$original = [IO.File]::ReadAllText($manifestPath)
function Assert-AeroRefusal([string]$Expected) {
    try {
        & $scriptFile -Action Clean
    } catch {
        if ($_.Exception.Message -match $Expected) {
            Write-Output "Expected refusal: $Expected"
            return
        }
        throw
    }
    throw 'Cleanup should have stopped.'
}
$forged = ConvertFrom-Json -InputObject $original
$forged.downloads[0].path = $projectFile
[IO.File]::WriteAllText($manifestPath,($forged | ConvertTo-Json -Depth 5))
Assert-AeroRefusal 'Outside project development root'
[IO.File]::WriteAllText($manifestPath,$original)
[IO.File]::WriteAllText("$fixtureDev\downloads\test",'changed')
Assert-AeroRefusal 'Changed download preserved'
[IO.File]::WriteAllText("$fixtureDev\downloads\test",'known')
& $scriptFile -Action Preview
if (-not (Test-Path -LiteralPath "$fixtureDev\cache\test")) { throw 'Preview changed files' }
& $scriptFile -Action Cache
if ((Test-Path -LiteralPath "$fixtureDev\cache") -or !(Test-Path -LiteralPath "$fixtureDev\tools\test")) { throw 'Partial cleanup failed' }
& $scriptFile -Action Clean
& $scriptFile -Action Preview
if ((Test-Path -LiteralPath $fixtureDev) -or
    [IO.File]::ReadAllText($projectFile) -ne 'must survive' -or
    [IO.File]::ReadAllText($source) -ne '# protected') { throw 'Unexpected cleanup result.' }
Write-Output 'Isolation, preview, cache, full cleanup, tamper, path and retention checks passed.'
