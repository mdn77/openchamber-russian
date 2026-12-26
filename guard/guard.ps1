param(
  [switch]$Force,
  [switch]$NoWait,
  [switch]$CheckOnly,
  [switch]$IgnoreBusy,
  [int]$WaitMinutes = 480,
  [string]$InstallPath = ''
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$logFile = Join-Path $root 'guard.log'
$installerDir = Join-Path $env:TEMP 'openchamber-ru-guard'
$sourceBase = if ($env:OC_RU_SOURCE) { $env:OC_RU_SOURCE } else { 'https://raw.githubusercontent.com/mdn77/openchamber-russian/main' }

function Log {
  param([string]$Message)
  $line = '[{0}] {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Message
  Write-Host $line
  try { Add-Content -LiteralPath $logFile -Value $line -Encoding UTF8 -ErrorAction SilentlyContinue } catch { }
}

function Get-InstallPath {
  if ($InstallPath) {
    if (Test-Path -LiteralPath (Join-Path $InstallPath 'resources\web-dist\assets')) { return (Resolve-Path -LiteralPath $InstallPath).Path }
    return $null
  }
  $p = Join-Path $env:LOCALAPPDATA 'Programs\@openchamberelectron'
  if (Test-Path -LiteralPath (Join-Path $p 'resources\web-dist\assets')) { return $p }
  try {
    $keys = @(
      'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
      'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
      'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*'
    )
    foreach ($k in $keys) {
      Get-ItemProperty $k -ErrorAction SilentlyContinue | Where-Object { $_.DisplayName -like '*OpenChamber*' -and $_.InstallLocation } | ForEach-Object {
        if (Test-Path -LiteralPath (Join-Path $_.InstallLocation 'resources\web-dist\assets')) { return $_.InstallLocation }
      }
    }
  } catch { }
  return $null
}

function Get-AppVersion {
  param([string]$Path)
  try {
    $v = (Get-Item -LiteralPath (Join-Path $Path 'OpenChamber.exe') -ErrorAction Stop).VersionInfo.FileVersion
    if ($v) { return $v }
  } catch { }
  return 'unknown'
}

function Read-Text {
  param([string]$Path)
  return [System.IO.File]::ReadAllText($Path, [System.Text.Encoding]::UTF8)
}

function Get-PatchState {
  param([string]$Assets, [string]$Version)
  $stampPath = Join-Path $Assets '.ru-patch.json'
  if (-not (Test-Path -LiteralPath $stampPath)) { return @{ Healthy = $false; Reason = 'no patch stamp' } }
  $stamp = $null
  try { $stamp = Get-Content -LiteralPath $stampPath -Raw -Encoding UTF8 | ConvertFrom-Json } catch { return @{ Healthy = $false; Reason = 'bad patch stamp' } }
  if ($stamp.appVersion -and $Version -ne 'unknown' -and $stamp.appVersion -ne $Version) {
    return @{ Healthy = $false; Reason = ("app updated: {0} -> {1}" -f $stamp.appVersion, $Version) }
  }
  foreach ($name in @($stamp.chunk, $stamp.core, $stamp.intl, $stamp.tips)) {
    if ($name -and -not (Test-Path -LiteralPath (Join-Path $Assets $name))) {
      return @{ Healthy = $false; Reason = ("patch file missing: {0}" -f $name) }
    }
  }
  if (-not $stamp.core) { return @{ Healthy = $false; Reason = 'stamp has no core file' } }
  $core = Read-Text -Path (Join-Path $Assets $stamp.core)
  $markers = @(
    'common\.language\.russian',
    '(?:,"ru"\]|,`ru`\])',
    '(?:ru:"common\.language\.russian"|ru:`common\.language\.russian`)',
    'startsWith\((?:`ru-`|"ru-"\))'
  )
  if ($stamp.chunk) { $markers += [regex]::Escape($stamp.chunk) }
  foreach ($m in $markers) {
    if ($core -notmatch $m) { return @{ Healthy = $false; Reason = ("core marker lost: {0}" -f $m) } }
  }
  if ($stamp.intl) {
    $intl = Read-Text -Path (Join-Path $Assets $stamp.intl)
    if ($intl -notmatch 'ru:(?:"ru-RU"|`ru-RU`)') { return @{ Healthy = $false; Reason = 'intl map lost' } }
  }
  if ($stamp.tips) {
    $tips = Read-Text -Path (Join-Path $Assets $stamp.tips)
    if ($tips -notmatch 'ru:\(\)=>Promise\.resolve\(') { return @{ Healthy = $false; Reason = 'tips map lost' } }
  }
  # A newer translation in the repository means the installed chunk is stale.
  if ($stamp.dictHash) {
    $remote = Get-RemoteDictHash
    if ($remote -and $remote -ne $stamp.dictHash) {
      return @{ Healthy = $false; Reason = ("translation outdated: installed {0}, repo {1}" -f $stamp.dictHash, $remote); Stamp = $stamp }
    }
  }
  return @{ Healthy = $true; Reason = 'ok'; Stamp = $stamp }
}

function Get-RemoteDictHash {
  # Hash of the translation keys currently published in the repository. Used to
  # notice that the repo carries a newer translation than the installed one.
  try {
    $body = $null
    if ($sourceBase -eq 'https://raw.githubusercontent.com/mdn77/openchamber-russian/main') {
      # raw.githubusercontent.com is served through a cache that can keep an old
      # live_keys.json for hours, even with a cache-buster. The GitHub contents API
      # returns the current file, so use it for the official source.
      $api = 'https://api.github.com/repos/mdn77/openchamber-russian/contents/translations/live_keys.json?ref=main&cb=' + [guid]::NewGuid().ToString('N')
      $headers = @{ 'User-Agent' = 'openchamber-ru-guard'; 'Accept' = 'application/vnd.github+json' }
      try {
        $resp = Invoke-RestMethod -Uri $api -Headers $headers -TimeoutSec 20
        $body = [System.Text.Encoding]::UTF8.GetString([Convert]::FromBase64String(($resp.content -replace '\s', '')))
      } catch {
        $body = $null
      }
    }
    if (-not $body) {
      $url = "$sourceBase/translations/live_keys.json?cb=$([guid]::NewGuid().ToString('N'))"
      $body = (Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 20 -Headers @{ 'Cache-Control' = 'no-cache' }).Content
    }
    $keys = ($body | ConvertFrom-Json)
    # Sort ordinally so the hash does not depend on the PowerShell locale.
    $sorted = [string[]]@($keys | ForEach-Object { [string]$_ })
    [Array]::Sort($sorted, [System.StringComparer]::Ordinal)
    $joined = $sorted -join '|'
    $sha = [System.Security.Cryptography.SHA256]::Create()
    $bytes = [System.Text.Encoding]::UTF8.GetBytes($joined)
    $hash = $sha.ComputeHash($bytes)
    return (-join ($hash | ForEach-Object { $_.ToString('x2') })).Substring(0, 8)
  } catch {
    return $null
  }
}

function Get-BusyReasons {
  $reasons = @()
  $app = @(Get-Process -Name 'OpenChamber', 'OpenChamber Server' -ErrorAction SilentlyContinue)
  if ($app.Count -gt 0) { $reasons += 'OpenChamber is running' }
  try {
    $updater = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {
      $_.Name -eq 'installer.exe' -and $_.ExecutablePath -like '*@openchamberelectron-updater*'
    })
    if ($updater.Count -gt 0) { $reasons += 'OpenChamber updater is running' }
  } catch { }
  return $reasons
}

function Stop-App {
  $names = @('OpenChamber', 'OpenChamber Server')
  Stop-Process -Name $names -Force -ErrorAction SilentlyContinue
  $waited = 0
  while (@(Get-Process -Name $names -ErrorAction SilentlyContinue).Count -gt 0 -and $waited -lt 20) {
    Start-Sleep -Seconds 1
    $waited++
  }
  if (@(Get-Process -Name $names -ErrorAction SilentlyContinue).Count -gt 0) {
    throw 'Cannot stop OpenChamber. Close it manually and retry.'
  }
  Log 'OpenChamber closed by guard.'
}

function Invoke-Repair {
  param([string]$Path, [string]$Assets, [string]$Version)
  if (-not (Test-Path -LiteralPath $installerDir)) { New-Item -ItemType Directory -Path $installerDir -Force | Out-Null }
  $installer = Join-Path $installerDir 'install-desktop-ru.ps1'
  $url = "$sourceBase/install-desktop-ru.ps1?$([DateTimeOffset]::UtcNow.ToUnixTimeSeconds())"
  Log "Downloading installer from $sourceBase"
  Invoke-WebRequest -Uri $url -OutFile $installer -UseBasicParsing -TimeoutSec 45 -Headers @{ 'Cache-Control' = 'no-cache' }
  $oldSkip = $env:OC_RU_SKIP_APPCHECK
  $env:OC_RU_SKIP_APPCHECK = '1'
  try {
    Log 'Applying Russian patch...'
    $out = & $installer -OpenChamberPath $Path -Force 2>&1
    foreach ($line in $out) { Log ("installer: " + $line) }
  } finally {
    $env:OC_RU_SKIP_APPCHECK = $oldSkip
  }
  $state = Get-PatchState -Assets $Assets -Version $Version
  if (-not $state.Healthy) { throw ("Patch verification failed: " + $state.Reason) }
  Log ("Russian patch OK. Version: {0}, chunk: {1}" -f $Version, $state.Stamp.chunk)
}

$acquired = $false
$mutex = $null
try {
  $mutex = New-Object System.Threading.Mutex($false, 'Local\OpenChamberRUGuard')
  $acquired = $mutex.WaitOne(0, $false)
  if (-not $acquired) { Log 'Another guard instance is active; exit.'; exit 0 }

  $install = Get-InstallPath
  if (-not $install) { Log 'OpenChamber installation not found; nothing to do.'; exit 1 }
  $assets = Join-Path $install 'resources\web-dist\assets'
  $version = Get-AppVersion -Path $install
  $state = Get-PatchState -Assets $assets -Version $version

  if ($state.Healthy) {
    Log ("Russian patch healthy. Version: {0}, chunk: {1}" -f $version, $state.Stamp.chunk)
    if ($CheckOnly) { exit 0 }
    exit 0
  }

  Log ("Russian patch needs repair: " + $state.Reason)
  if ($CheckOnly) { exit 2 }

  $deadline = (Get-Date).AddMinutes($WaitMinutes)
  while ($true) {
    $busy = @()
    if (-not $IgnoreBusy) { $busy = @(Get-BusyReasons) }
    if ($busy.Count -eq 0) { break }
    Log ("Busy: " + ($busy -join '; '))
    if ($Force -and $busy -contains 'OpenChamber is running') { Stop-App; continue }
    if ($NoWait) { Log 'Deferred (busy). No patch applied.'; exit 0 }
    if ((Get-Date) -ge $deadline) { Log 'Timed out waiting for OpenChamber to close. No patch applied.'; exit 0 }
    Start-Sleep -Seconds 20
    $state = Get-PatchState -Assets $assets -Version $version
    if ($state.Healthy) { Log 'Patch was restored by another process; exit.'; exit 0 }
  }

  $version = Get-AppVersion -Path $install
  Invoke-Repair -Path $install -Assets $assets -Version $version
  Log 'Done. Restart OpenChamber to see Russian.'
  exit 0
} catch {
  Log ("ERROR: " + $_.Exception.Message)
  exit 1
} finally {
  if ($acquired -and $mutex) { $mutex.ReleaseMutex() | Out-Null }
  if ($mutex) { $mutex.Dispose() }
}
