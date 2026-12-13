# Start in a dedicated pwsh process.
. (Join-Path $PSScriptRoot 'local.ps1')
Enter-AeroToolIsolation
if (-not (Test-Path -LiteralPath $Uv)) {
    $url = 'https://files.pythonhosted.org/packages/c6/3b/0c1e2fe29bb0d87f6ba80b278c70f1d6b773646b548c56e8c99c5e48ac4c/uv-0.13.15-py3-none-win_amd64.whl'
    $file = "$Dev\downloads\uv-0.13.15.whl"
    $staging = "$Dev\temp\uv-bootstrap.whl"
    curl.exe -fsSL --http1.1 --retry 3 --retry-all-errors --connect-timeout 15 --max-time 480 -o $staging $url
    if ($LASTEXITCODE) { throw 'Cannot download the uv wheel.' }
    if ((Get-FileHash -LiteralPath $staging).Hash -ne '6183584b554ee33119f58fde4fb7b30bbabc31515a8b4f6bcc7933dc9810c97b') { throw 'Unexpected uv wheel' }
    Assert-AeroLocalPath $file
    Copy-Item -LiteralPath $staging -Destination $file
    Register-AeroDownload $file $url
    $archive = [IO.Compression.ZipFile]::OpenRead($file)
    try {
        $exe = $archive.Entries | Where-Object FullName -like '*/scripts/uv.exe' | Select-Object -First 1
        [IO.Compression.ZipFileExtensions]::ExtractToFile($exe,$Uv)
    } finally { $archive.Dispose() }
}
if (-not (Test-Path -LiteralPath $Py)) {
    $runtime = "$Dev\python\cpython-3.12.16-windows-x86_64-none\python.exe"
    if (-not (Test-Path -LiteralPath $runtime)) {
        & $Uv python install 3.12.16 --no-bin --no-registry --system-certs
        # The optional Windows minor-version alias may require extra privileges.
        if (-not (Test-Path -LiteralPath $runtime)) { throw 'Standalone Python download failed.' }
    }
    & $Uv venv "$Dev\venv" --python $runtime --offline
    if ($LASTEXITCODE) { throw 'Cannot prepare virtual environment.' }
}
& $Py -B -c 'import sys, tempfile; print(sys.executable, sys.version, tempfile.gettempdir())'
$packages = Join-Path $Project 'requirements.txt'
if (Test-Path -LiteralPath $packages) {
    & $Uv pip install --python $Py --system-certs --only-binary :all: -r $packages pytest
    if ($LASTEXITCODE) { throw 'Installing project dependencies failed.' }
}
