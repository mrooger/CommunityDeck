param([string]$Directory='dist')
$ErrorActionPreference='Stop'
$root=(Resolve-Path $Directory).Path
$m=Get-Content -LiteralPath (Join-Path $root 'community-deck-release.json') -Raw | ConvertFrom-Json
$target=Join-Path $root ('CommunityDeck-'+$m.version+'-Windows-x64')
$custom=Join-Path $root 'Deck teste João'
Move-Item -LiteralPath $target -Destination $custom;$target=$custom
$exe=Join-Path $target 'CommunityDeck.exe'
$version=(Get-Item -LiteralPath $exe).VersionInfo.ProductVersion
if ($version -ne $m.version) { throw 'Executable version mismatch.' }
Set-Content -LiteralPath (Join-Path $target 'old-installation.txt') -Value 'recovery marker'
$p=Start-Process -FilePath $exe -WorkingDirectory $target -PassThru
Start-Sleep -Seconds 8
if ($p.HasExited) { throw 'Application exited during Windows startup.' }
$receipt=Join-Path $root 'install-result.json'
$config=Join-Path $root 'install-test.json'
@{target=$target;zip=(Join-Path $root $m.file);sha256=$m.sha256;folder=('CommunityDeck-'+$m.version+'-Windows-x64');version=$m.version;pid=$p.Id;receipt=$receipt} | ConvertTo-Json | Set-Content -LiteralPath $config -Encoding UTF8
# Preserve the published ZIP: the installer deletes its downloaded input on success.
$testZip=Join-Path $root 'install-test.zip';Copy-Item -LiteralPath (Join-Path $root $m.file) -Destination $testZip
$c=Get-Content $config -Raw | ConvertFrom-Json;$c.zip=$testZip;$c | ConvertTo-Json | Set-Content $config -Encoding UTF8
$install=Start-Process powershell.exe -ArgumentList @('-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',(Join-Path $root 'update-install.ps1'),'-Config',$config) -PassThru
if (!$p.CloseMainWindow()) { & taskkill.exe /PID $p.Id /T /F | Out-Null }
if (!$install.WaitForExit(180000)) { throw 'Installer timeout.' }
$r=Get-Content -LiteralPath $receipt -Raw | ConvertFrom-Json
if ($r.error -or $r.version -ne $m.version) { throw ('Installer failed: '+$r.error) }
if (!(Test-Path -LiteralPath (Join-Path $r.backup 'old-installation.txt'))) { throw 'Recovery copy not created.' }
Start-Sleep -Seconds 5
$running=Get-Process CommunityDeck -ErrorAction SilentlyContinue
if (!$running) { throw 'Application did not restart after update.' }
$running | Stop-Process -Force -ErrorAction SilentlyContinue
Write-Output 'PASS: Windows startup, executable metadata, verified installation, recovery copy and restart.'
