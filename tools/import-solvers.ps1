# Import the two batch solvers from a verified portable ZIP or Native solvers artifact.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Archive,
    [Parameter(Mandatory)][ValidatePattern('^[a-fA-F0-9]{64}$')][string]$Sha256
)
. (Join-Path $PSScriptRoot 'local.ps1')
Enter-AeroToolIsolation
$zip = Get-Item -LiteralPath $Archive
if ($zip.PSIsContainer -or $zip.Extension -ne '.zip') { throw 'Expected a ZIP file' }
$target = Join-Path $Dev 'build\solvers'
Assert-AeroLocalPath $target
$stream = [IO.File]::OpenRead($zip.FullName)
try {
    $digest = (Get-FileHash -InputStream $stream -Algorithm SHA256).Hash
    if ($digest -ne $Sha256) { throw 'Solver archive SHA-256 mismatch. Nothing imported.' }
    $stream.Position = 0
    $reader = [IO.Compression.ZipArchive]::new($stream, [IO.Compression.ZipArchiveMode]::Read, $true)
    try {
        $prefix = if ($reader.GetEntry('AeroCalculator/portable.flag')) { 'AeroCalculator/_internal/solvers/' } else { '' }
        $files = @('xfoil.exe','avl.exe')
        foreach ($name in $files) {
            $entry = $reader.GetEntry($prefix + $name)
            if (!$entry -or $entry.Length -lt 10000 -or $entry.Length -gt 50000000) { throw "Missing or invalid solver: $name" }
            Assert-AeroLocalPath (Join-Path $target $name)
        }
        [void][IO.Directory]::CreateDirectory($target)
        foreach ($name in $files) {
            $out = Join-Path $target $name
            [IO.Compression.ZipFileExtensions]::ExtractToFile($reader.GetEntry($prefix + $name), $out, $true)
            Get-FileHash -LiteralPath $out -Algorithm SHA256
        }
    } finally { $reader.Dispose() }
} finally { $stream.Dispose() }
