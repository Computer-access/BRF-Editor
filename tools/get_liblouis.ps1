# Downloads liblouis (64-bit Windows build, from its GitHub release) into data\liblouis:
# liblouis.dll and the tables folder. The zip is checked with SHA-256.
# Used by build.cmd and by the GitHub build. -IfNeeded: does nothing when data\liblouis already is this version.
param(
    [switch]$IfNeeded,
    [string]$Version = "3.40.0",
    [string]$Sha256 = "3a72c502598f3eff4692a26421754491818b280f6b8f858ef148baaa1d076bb6"
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$dest = Join-Path $root "data\liblouis"
$stamp = Join-Path $dest "version.txt"
if ($IfNeeded -and (Test-Path $stamp) -and (Get-Content $stamp -TotalCount 1).Trim() -eq $Version -and
    (Test-Path (Join-Path $dest "liblouis.dll")) -and (Test-Path (Join-Path $dest "tables\en-us-g2.ctb"))) { exit 0 }
$zip = Join-Path $env:TEMP "liblouis-$Version-win64.zip"
$url = "https://github.com/liblouis/liblouis/releases/download/v$Version/liblouis-$Version-win64.zip"
Write-Host "[..] downloading $url"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
Invoke-WebRequest $url -OutFile $zip -UseBasicParsing
$hash = (Get-FileHash $zip -Algorithm SHA256).Hash.ToLower()
if ($hash -ne $Sha256) { throw "liblouis zip has the wrong SHA-256: $hash" }
$tmp = Join-Path $env:TEMP "liblouis-$Version"
if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
Expand-Archive $zip $tmp -Force
$dll = Get-ChildItem $tmp -Recurse -Filter liblouis.dll | Select-Object -First 1
$tables = Get-ChildItem $tmp -Recurse -Directory -Filter tables |
    Where-Object { Test-Path (Join-Path $_.FullName "en-us-g2.ctb") } | Select-Object -First 1
if (-not $dll -or -not $tables) { throw "liblouis.dll or the tables folder is not in the zip" }
New-Item -ItemType Directory -Force $dest | Out-Null
Copy-Item $dll.FullName $dest -Force
if (Test-Path (Join-Path $dest "tables")) { Remove-Item (Join-Path $dest "tables") -Recurse -Force }
Copy-Item $tables.FullName (Join-Path $dest "tables") -Recurse
Set-Content $stamp $Version -Encoding ascii
Write-Host "[ok] liblouis $Version in data\liblouis ($((Get-ChildItem (Join-Path $dest 'tables')).Count) tables)"
