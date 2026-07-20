# Sync note starting titles from filename stems.
# Stem rules:
#   Foo.html       -> Foo
#   Foo.zh_tw.md   -> Foo
#   Foo.en.md      -> Foo
#   Foo.md         -> Foo
#
# HTML: <title>, .brand, page-intro <h1>
# MD:   first H1 (# ...)
#
# Usage:
#   .\Sync-NoteTitles.ps1
#   .\Sync-NoteTitles.ps1 -Path "notes\openusd-omniverse\01_openusd-omniverse-notes.html"

[CmdletBinding()]
param(
  [Parameter(ValueFromRemainingArguments = $true)]
  [string[]]$Path
)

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
  $current = $m.Groups[1].Value
  if ($current -eq $Stem) { return $false }
  $updated = $raw.Remove($m.Index, $m.Length).Insert($m.Index, "# $Stem")
  Write-TextPreservingNewline -FilePath $FilePath -Content $updated -Original $raw
  return $true
}

$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
if (-not (Test-Path (Join-Path $root "notes"))) {
  $root = Split-Path $PSScriptRoot -Parent
}

$targets = @()
if ($Path -and $Path.Count -gt 0) {
  foreach ($p in $Path) {
    if ([string]::IsNullOrWhiteSpace($p)) { continue }
    $full = if ([System.IO.Path]::IsPathRooted($p)) { $p } else { Join-Path (Get-Location) $p }
    if (Test-Path -LiteralPath $full -PathType Leaf) { $targets += (Resolve-Path -LiteralPath $full).Path }
  }
} else {
  $targets = Get-ChildItem -Path (Join-Path $root "notes") -Recurse -File -Include *.html,*.md |
    Where-Object { $_.FullName -notmatch '[\\/]_templates[\\/]|[\\/]_scripts[\\/]' } |
    ForEach-Object { $_.FullName }
}

$changed = 0
foreach ($file in $targets) {
  $stem = Get-NoteStem -FilePath $file
  if (-not $stem) { continue }
  if ($stem -eq "NN_Note-Title") { continue }

  $did = $false
  if ($file -match '\.html$') {
    $did = Sync-HtmlTitle -FilePath $file -Stem $stem
  } elseif ($file -match '\.md$') {
    $did = Sync-MarkdownTitle -FilePath $file -Stem $stem
  }

  if ($did) {
    $rel = $file.Substring($root.Length).TrimStart('\', '/')
    Write-Host "synced: $rel -> $stem"
    $changed++
  }
}

Write-Host "done. updated $changed file(s)."
exit 0
