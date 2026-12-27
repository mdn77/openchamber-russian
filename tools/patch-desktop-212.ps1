param(
  [Parameter(Mandatory = $true)][string]$Install,
  [string]$MessagesDir = ''
)

# PowerShell-патчер для сборок 2.12+ (backtick-строки в минифицированном JS).
# Не требует Python — используется брендированным установщиком ai.molozin.ru.
$ErrorActionPreference = 'Stop'

$assets = Join-Path $Install 'resources\web-dist\assets'
if (-not (Test-Path -LiteralPath $assets)) { throw "assets not found: $assets" }
if (-not $MessagesDir) { $MessagesDir = Join-Path (Split-Path -Parent $PSScriptRoot) 'i18n\messages' }

function Esc([string]$s) {
  if ($null -eq $s) { return '' }
  return $s -replace '\\', '\\\\' -replace '"', '\"' -replace "`r", '\r' -replace "`n", '\n' -replace "`t", '\t'
}
function Hash8([string]$s) {
  $sha = [Security.Cryptography.SHA256]::Create()
  $bytes = [Text.Encoding]::UTF8.GetBytes($s)
  return (-join ($sha.ComputeHash($bytes) | ForEach-Object { $_.ToString('x2') })).Substring(0, 8)
}
function Write-Utf8([string]$path, [string]$text) {
  [IO.File]::WriteAllText($path, $text, (New-Object Text.UTF8Encoding $false))
}
function Read-Utf8([string]$path) {
  return [IO.File]::ReadAllText($path, [Text.Encoding]::UTF8)
}
function Find-File([string[]]$needles) {
  foreach ($f in (Get-ChildItem -LiteralPath $assets -Filter '*.js' -File)) {
    if ($f.Name -match '^ru-[0-9a-f]{8}\.js$') { continue }
    $text = Read-Utf8 $f.FullName
    $ok = $true
    foreach ($n in $needles) { if (-not $text.Contains($n)) { $ok = $false; break } }
    if ($ok) { return $f.FullName }
  }
  return $null
}

# --- dictionary -------------------------------------------------------------
$entries = @{}
foreach ($name in @('ru.ts', 'ru.settings.ts')) {
  $raw = Read-Utf8 (Join-Path $MessagesDir $name)
  foreach ($m in [regex]::Matches($raw, '"([A-Za-z0-9_.\-/]+)"\s*:\s*"((?:[^"\\]|\\.)*)"')) {
    $entries[$m.Groups[1].Value] = [regex]::Unescape($m.Groups[2].Value)
  }
}
if ($entries.Count -lt 100) { throw "too few keys: $($entries.Count)" }
$keys = [string[]]@($entries.Keys | ForEach-Object { [string]$_ })
[Array]::Sort($keys, [StringComparer]::Ordinal)
$sb = New-Object Text.StringBuilder
[void]$sb.Append('const dict={')
for ($i = 0; $i -lt $keys.Count; $i++) {
  if ($i -gt 0) { [void]$sb.Append(',') }
  $k = $keys[$i]
  [void]$sb.Append('"').Append((Esc $k)).Append('":"').Append((Esc $entries[$k])).Append('"')
}
[void]$sb.Append('};export{dict as dict};')
$chunk = $sb.ToString()
$chunkName = "ru-$(Hash8 $chunk).js"
$chunkPath = Join-Path $assets $chunkName
Write-Host "[i] keys: $($entries.Count); chunk: $chunkName"

$corePath = Find-File @('common.language.turkish', 'common.language.hebrew', 'openchamber.i18n.v1')
if (-not $corePath) { throw 'i18n core not found' }
$intlPath = Find-File @('en-US', 'en:`en-US`')
if (-not $intlPath) { $intlPath = Find-File @('en-US', 'en:"en-US"') }
if (-not $intlPath) { $intlPath = $corePath }
$tipsPath = Find-File @('byLocale:{en:', 'de:()=>', 'he:()=>')
if ($tipsPath -eq $corePath -or $tipsPath -eq $intlPath) { $tipsPath = $null }
Write-Host "[i] core: $(Split-Path -Leaf $corePath); intl: $(Split-Path -Leaf $intlPath); tips: $(Split-Path -Leaf $tipsPath)"

# --- backup -----------------------------------------------------------------
foreach ($p in @($corePath, $intlPath, $tipsPath) | Where-Object { $_ } | Select-Object -Unique) {
  $bak = "$p.bak"
  if (-not (Test-Path -LiteralPath $bak)) { Copy-Item -LiteralPath $p -Destination $bak -Force }
}

# --- core patches -----------------------------------------------------------
$core = Read-Utf8 $corePath
$states = @{}

$m = [regex]::Match($core, '\[(`en`|"en")(?:,(?:`[A-Za-z-]+`|"[A-Za-z-]+"))+\]')
if (-not $m.Success) {
  $states['locales'] = 'FAILED'
} elseif ($m.Value -match '[`"]ru[`"]') {
  $states['locales'] = 'already'
} else {
  $q = if ($m.Value.StartsWith('[`')) { '`' } else { '"' }
  $core = $core.Substring(0, $m.Index + $m.Length - 1) + ",$q" + "ru$q" + ']' + $core.Substring($m.Index + $m.Length)
  $states['locales'] = 'patched'
}

$m = [regex]::Match($core, 'tr:(`|")common\.language\.turkish\1')
if (-not $m.Success) {
  $states['labels'] = 'FAILED'
} elseif ($core -match 'ru:(`|")common\.language\.russian\1') {
  $states['labels'] = 'already'
} else {
  $q = $m.Groups[1].Value
  $core = $core.Substring(0, $m.Index + $m.Length) + ",ru:$q" + "common.language.russian$q" + $core.Substring($m.Index + $m.Length)
  $states['labels'] = 'patched'
}

if ($core -match '"common\.language\.russian":\s*[`"]Russian[`"]') {
  $states['en-label'] = 'already'
} else {
  $m = [regex]::Match($core, '"common\.language\.turkish":(`|")Turkish\1,')
  if (-not $m.Success) { $m = [regex]::Match($core, '"common\.language\.hebrew":(`|")Hebrew\1,') }
  if (-not $m.Success) {
    $states['en-label'] = 'skip'
  } else {
    $q = $m.Groups[1].Value
    $core = $core.Substring(0, $m.Index + $m.Length) + '"common.language.russian":' + "$q" + "Russian$q," + $core.Substring($m.Index + $m.Length)
    $states['en-label'] = 'patched'
  }
}

if ($core -match '===`ru`\|\|[A-Za-z_$][\w$]*\.startsWith\(`ru-`\)' -or $core -match '==="ru"\|\|[A-Za-z_$][\w$]*\.startsWith\("ru-"\)') {
  $states['normalize'] = 'already'
} else {
  $m = [regex]::Match($core, 'if\(([A-Za-z_$][\w$]*)===`tr`\|\|\1\.startsWith\(`tr-`\)\)return`tr`;')
  if ($m.Success) {
    $p = $m.Groups[1].Value
    $core = $core.Substring(0, $m.Index) + "if($p===``ru``||$p.startsWith(``ru-``))return``ru``;" + $core.Substring($m.Index + $m.Length)
    $states['normalize'] = 'patched'
  } else {
    $m = [regex]::Match($core, 'if\(([A-Za-z_$][\w$]*)==="tr"\|\|\1\.startsWith\("tr-"\)\)return"tr";')
    if (-not $m.Success) {
      $states['normalize'] = 'FAILED'
    } else {
      $p = $m.Groups[1].Value
      $core = $core.Substring(0, $m.Index) + ('if(' + $p + '==="ru"||' + $p + '.startsWith("ru-"))return"ru";') + $core.Substring($m.Index + $m.Length)
      $states['normalize'] = 'patched'
    }
  }
}

if ($core.Contains($chunkName) -and $core -match '===`ru`\?await\s+\w+\(\(\)=>import\("\./' + [regex]::Escape($chunkName) + '"\)') {
  $states['import'] = 'already'
} else {
  $core = [regex]::Replace($core, ':[A-Za-z_$][\w$]*===`ru`\?await\s+\w+\(\(\)=>import\("\./ru-[0-9a-f]{8}\.js"\),\[\]\)', '')
  $m = [regex]::Match($core, '([A-Za-z_$][\w$]*)===`(?:gl|tr|pl)`\?await\s+(\w+)\(\(\)=>import\("\./[A-Za-z-]+-[^"]+\.js"\),(\[\]|__vite__mapDeps\(\[[0-9,]*\]\))\)')
  $anchor = $core.LastIndexOf(':{dict:')
  if ($m.Success -and $anchor -ge 0) {
    $branch = ':' + $m.Groups[1].Value + '===`ru`?await ' + $m.Groups[2].Value + '(()=>import("./' + $chunkName + '"),' + $m.Groups[3].Value + ')'
    $core = $core.Substring(0, $anchor) + $branch + $core.Substring($anchor)
    $states['import'] = 'patched'
  } else {
    $states['import'] = 'FAILED'
  }
}

if ($core -match 'restoreLocale:\(\)=>\{[^{}]*?[`"]ru[`"],`startup`') {
  $states['init'] = 'already'
} else {
  $m = [regex]::Match($core, '(restoreLocale:\(\)=>\{[^{}]*?\b[A-Za-z_$][\w$]*\()([A-Za-z_$][\w$]*)\(\)(,\s*(?:`|")startup)')
  if ($m.Success) {
    $q = if ($m.Groups[3].Value.Contains('`')) { '`' } else { '"' }
    $repl = $m.Groups[1].Value + $q + 'ru' + $q + $m.Groups[3].Value
    $core = $core.Substring(0, $m.Index) + $repl + $core.Substring($m.Index + $m.Length)
    $states['init'] = 'patched'
  } else {
    $states['init'] = 'FAILED'
  }
}

$guard = 'try{if(JSON.parse(window.localStorage.getItem("openchamber.i18n.v1")||"null")?.locale==="ru")return Promise.resolve(true)}catch{}'
$m = [regex]::Match($core, 'applyProfileLocale:[A-Za-z_$][\w$]*=>\{')
if ($m.Success) {
  if ($core.Substring($m.Index + $m.Length).StartsWith($guard)) {
    $states['profile'] = 'already'
  } else {
    $core = $core.Substring(0, $m.Index + $m.Length) + $guard + $core.Substring($m.Index + $m.Length)
    $states['profile'] = 'patched'
  }
} else {
  $states['profile'] = 'skip'
}

# --- intl / tips ------------------------------------------------------------
$intl = Read-Utf8 $intlPath
if ($intl.Contains('ru:`ru-RU`') -or $intl.Contains('ru:"ru-RU"')) {
  $istate = 'already'
} else {
  $m = [regex]::Match($intl, '\{en:(`|")en-US\1[^{}]{0,500}?\}')
  if (-not $m.Success) {
    $istate = 'skip'
  } else {
    $q = $m.Groups[1].Value
    $intl = $intl.Substring(0, $m.Index + $m.Length - 1) + ",ru:$q" + "ru-RU$q" + '}' + $intl.Substring($m.Index + $m.Length)
    $istate = 'patched'
  }
}

$tips = $null
$tstate = 'skip'
if ($tipsPath) {
  $tips = Read-Utf8 $tipsPath
  if ($tips.Contains('ru:()=>Promise.resolve({copy:')) {
    $tstate = 'already'
  } else {
    $m = [regex]::Match($tips, '\{de:\(\)=>[^{}]*he:\(\)=>[^{}]*\}')
    $me = [regex]::Match($tips, 'byLocale:\{en:([A-Za-z_$][\w$]*)\}')
    if (-not $m.Success -or -not $me.Success) {
      $tstate = 'FAILED'
    } else {
      $at = $m.Index + $m.Length - 1
      $tips = $tips.Substring(0, $at) + ',ru:()=>Promise.resolve({copy:' + $me.Groups[1].Value + '})' + $tips.Substring($at)
      $tstate = 'patched'
    }
  }
}

$failed = @($states.Keys | Where-Object { $states[$_] -eq 'FAILED' })
if ($istate -eq 'FAILED' -or $tstate -eq 'FAILED') { $failed += 'intl/tips' }
if ($failed.Count -gt 0) { throw ('patch failed: ' + ($failed -join ', ')) }
Write-Host "[i] states: $(($states.GetEnumerator() | ForEach-Object { "$($_.Key)=$($_.Value)" }) -join ' '); intl=$istate; tips=$tstate"

# --- write ------------------------------------------------------------------
Write-Utf8 $chunkPath $chunk
if ($core -ne (Read-Utf8 $corePath)) { Write-Utf8 $corePath $core }
if ($intlPath -ne $corePath -and $intl -ne (Read-Utf8 $intlPath)) { Write-Utf8 $intlPath $intl }
if ($tipsPath -and $tips -ne (Read-Utf8 $tipsPath)) { Write-Utf8 $tipsPath $tips }
foreach ($old in (Get-ChildItem -LiteralPath $assets -Filter 'ru-*.js' -File | Where-Object { $_.Name -ne $chunkName -and $_.Name -match '^ru-[0-9a-f]{8}\.js$' })) {
  Remove-Item -LiteralPath $old.FullName -Force -ErrorAction SilentlyContinue
}

$node = Get-Command node -ErrorAction SilentlyContinue
if ($node) {
  foreach ($f in @($chunkPath, $corePath, $intlPath) + @($tipsPath | Where-Object { $_ })) {
    & node --check $f 2>$null | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "node --check failed: $f" }
  }
  Write-Host '[i] node --check OK'
}

$ver = 'unknown'
try { $ver = (Get-Item -LiteralPath (Join-Path $Install 'OpenChamber.exe')).VersionInfo.FileVersion } catch {}
$stamp = [ordered]@{
  appVersion = $ver
  chunk      = $chunkName
  keys       = $entries.Count
  dictHash   = Hash8 ($keys -join '|')
  date       = (Get-Date).ToString('o')
  core       = Split-Path -Leaf $corePath
  intl       = if ($intlPath -eq $corePath) { $null } else { Split-Path -Leaf $intlPath }
  tips       = if ($tipsPath) { Split-Path -Leaf $tipsPath } else { $null }
}
Write-Utf8 (Join-Path $assets '.ru-patch.json') ($stamp | ConvertTo-Json -Depth 5)
Write-Host "[+] Russian patch applied: $ver $chunkName $($entries.Count) keys"
