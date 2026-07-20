# afterFileEdit hook: keep note starting titles equal to the filename stem.
# Reads JSON from stdin; writes JSON to stdout.

$ErrorActionPreference = "Stop"
$utf8NoBom = New-Object System.Text.UTF8Encoding $false

function Get-NoteStem {
  param([string]$FilePath)
  $name = [System.IO.Path]::GetFileName($FilePath)
  if ($name -match '\.zh_tw\.md$') { return ($name -replace '\.zh_tw\.md$', '') }
  if ($name -match '\.en\.md$') { return ($name -replace '\.en\.md$', '') }
  if ($name -match '\.html$') { return ($name -replace '\.html$', '') }
  if ($name -match '\.md$') { return ($name -replace '\.md$', '') }
  return $null
}

function Write-TextPreservingNewline {
  param([string]$FilePath, [string]$Content, [string]$Original)
  $nl = "`n"
  if ($Original -match "`r`n") { $nl = "`r`n" }
  elseif ($Original -match "`r") { $nl = "`r" }
  $normalized = ($Content -replace "`r`n", "`n" -replace "`r", "`n") -replace "`n", $nl
  [System.IO.File]::WriteAllText($FilePath, $normalized, $utf8NoBom)
}

function Sync-HtmlTitle {
  param([string]$FilePath, [string]$Stem)
  $raw = [System.IO.File]::ReadAllText($FilePath)
  $updated = $raw
  $titleMatch = [regex]::Match($updated, '<title>([^<]*)</title>')
  if ($titleMatch.Success -and $titleMatch.Groups[1].Value -ne $Stem) {
    $updated = [regex]::Replace($updated, '<title>[^<]*</title>', "<title>$Stem</title>", 1)
  }
  $brandMatch = [regex]::Match($updated, '<p\s+class="brand">([^<]*)</p>')
  if ($brandMatch.Success -and $brandMatch.Groups[1].Value -ne $Stem) {
    $updated = [regex]::Replace($updated, '(<p\s+class="brand">)[^<]*(</p>)', "`${1}$Stem`${2}", 1)
  }
  $h1Match = [regex]::Match($updated, '(?s)<div\s+class="page-intro">\s*<h1>([^<]*)</h1>')
  if ($h1Match.Success -and $h1Match.Groups[1].Value -ne $Stem) {
    $updated = [regex]::Replace(
      $updated,
      '(?s)(<div\s+class="page-intro">\s*<h1>)[^<]*(</h1>)',
      "`${1}$Stem`${2}",
      1
    )
  }
  if ($updated -ne $raw) {
    Write-TextPreservingNewline -FilePath $FilePath -Content $updated -Original $raw
    return $true
  }
  return $false
}

function Sync-MarkdownTitle {
  param([string]$FilePath, [string]$Stem)
  $raw = [System.IO.File]::ReadAllText($FilePath)
  $m = [regex]::Match($raw, '(?m)^#\s+(.+?)\s*$')
  if (-not $m.Success) { return $false }
  if ($m.Groups[1].Value -eq $Stem) { return $false }
  $updated = $raw.Remove($m.Index, $m.Length).Insert($m.Index, "# $Stem")
  Write-TextPreservingNewline -FilePath $FilePath -Content $updated -Original $raw
  return $true
}

try {
  $stdin = [Console]::In.ReadToEnd()
  $payload = $null
  if (-not [string]::IsNullOrWhiteSpace($stdin)) {
    $payload = $stdin | ConvertFrom-Json
  }

  $filePath = $null
  if ($payload) {
    foreach ($key in @("file_path", "filePath", "path", "uri")) {
      if ($payload.PSObject.Properties.Name -contains $key -and $payload.$key) {
        $filePath = [string]$payload.$key
        break
      }
    }
  }

  if ($filePath -and $filePath -match '^file:') {
    $filePath = [Uri]::UnescapeDataString(($filePath -replace '^file:///', '' -replace '^file://', ''))
    if ($filePath -match '^[A-Za-z]:/') { $filePath = $filePath -replace '/', '\' }
  }

  $synced = $false
  if ($filePath -and (Test-Path -LiteralPath $filePath -PathType Leaf)) {
    $norm = $filePath -replace '/', '\'
    if ($norm -match '\\notes\\' -and $norm -notmatch '\\_templates\\' -and $norm -match '\.(html|md)$') {
      $stem = Get-NoteStem -FilePath $norm
      if ($stem -and $stem -ne "NN_Note-Title") {
        if ($norm -match '\.html$') {
          $synced = Sync-HtmlTitle -FilePath $norm -Stem $stem
        } else {
          $synced = Sync-MarkdownTitle -FilePath $norm -Stem $stem
        }
      }
    }
  }

  if ($synced) {
    @{ additional_context = "Synced note starting title to filename stem." } | ConvertTo-Json -Compress
  } else {
    "{}"
  }
  exit 0
} catch {
  "{}"
  exit 0
}
