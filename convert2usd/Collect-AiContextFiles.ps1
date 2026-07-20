param(
    [ValidateSet("Bundle", "Copy", "Both")]
    [string]$Format = "Bundle",

    [string]$ProjectRoot,

    [Parameter(Position = 0, ValueFromRemainingArguments = $true)]
    [string[]]$Paths
)

$ErrorActionPreference = "Stop"

$ProjectName = "Omniverse"
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$runDir = (Get-Location).Path

function Test-IsStandaloneConvert2UsdRoot {
    param([string]$ResolvedPath)

    $hasPyproject = Test-Path -LiteralPath (Join-Path $ResolvedPath "pyproject.toml") -PathType Leaf
    $hasSrc = Test-Path -LiteralPath (Join-Path $ResolvedPath "src") -PathType Container
    $hasTests = Test-Path -LiteralPath (Join-Path $ResolvedPath "tests") -PathType Container
    $hasInput = Test-Path -LiteralPath (Join-Path $ResolvedPath "input") -PathType Container

    return ($hasPyproject -and $hasSrc -and $hasTests -and $hasInput)
}

function Test-IsParentOmniverseRoot {
    param([string]$ResolvedPath)

    return Test-Path -LiteralPath (Join-Path $ResolvedPath "convert2usd") -PathType Container
}

function Test-IsValidProjectRoot {
    param([string]$ResolvedPath)

    return (Test-IsStandaloneConvert2UsdRoot $ResolvedPath) -or (Test-IsParentOmniverseRoot $ResolvedPath)
}

function Resolve-ProjectRoot {
    param(
        [string]$ExplicitRoot,
        [string]$ScriptDirectory,
        [string]$RunDirectory
    )

    # Explicit -ProjectRoot always wins when the folder exists.
    # Do not require JSON / convert2usd / notes when the user supplies a root.
    if (-not [string]::IsNullOrWhiteSpace($ExplicitRoot)) {
        if (-not (Test-Path -LiteralPath $ExplicitRoot -PathType Container)) {
            throw @"
ProjectRoot does not exist:
$ExplicitRoot
"@
        }

        return (Resolve-Path -LiteralPath $ExplicitRoot).Path
    }

    $candidates = New-Object System.Collections.Generic.List[string]
    $candidates.Add($ScriptDirectory)
    $candidates.Add($RunDirectory)

    if (-not [string]::IsNullOrWhiteSpace($ScriptDirectory)) {
        $scriptParent = Split-Path -Parent $ScriptDirectory
        if (-not [string]::IsNullOrWhiteSpace($scriptParent)) {
            $candidates.Add($scriptParent)
        }
    }

    if (-not [string]::IsNullOrWhiteSpace($RunDirectory)) {
        $runParent = Split-Path -Parent $RunDirectory
        if (-not [string]::IsNullOrWhiteSpace($runParent)) {
            $candidates.Add($runParent)
        }
    }

    foreach ($candidate in $candidates) {
        if ([string]::IsNullOrWhiteSpace($candidate)) {
            continue
        }

        if (-not (Test-Path -LiteralPath $candidate -PathType Container)) {
            continue
        }

        $resolved = (Resolve-Path -LiteralPath $candidate).Path

        if (Test-IsValidProjectRoot $resolved) {
            return $resolved
        }
    }

    throw @"
Cannot determine the Omniverse project root.

Supported project roots:

A. Standalone convert2usd folder containing:
   - pyproject.toml
   - src\
   - tests\
   - input\

   Example:
   C:\Users\sunny\Project\202_Omniverse\convert2usd

B. Parent Omniverse folder containing a convert2usd\ subdirectory

   Example:
   C:\Users\sunny\Project\202_Omniverse

Place this script in the convert2usd folder, run it from there, or pass:
-ProjectRoot "C:\Users\sunny\Project\202_Omniverse\convert2usd"
"@
}

$projectRoot = Resolve-ProjectRoot `
    -ExplicitRoot $ProjectRoot `
    -ScriptDirectory $scriptDir `
    -RunDirectory $runDir

function Normalize-InputPath {
    param([string]$PathText)

    if ([string]::IsNullOrWhiteSpace($PathText)) {
        return $null
    }

    $normalized = $PathText.Trim()
    $normalized = $normalized.Trim(",")
    $normalized = $normalized.Trim('"')
    $normalized = $normalized.Trim("'")
    $normalized = $normalized.Trim()

    if ([string]::IsNullOrWhiteSpace($normalized)) {
        return $null
    }

    return $normalized
}

function Test-PathIsUnderProjectRoot {
    param([string]$AbsolutePath)

    $rootFull = [System.IO.Path]::GetFullPath(
        ($projectRoot.TrimEnd([char[]]"\/") + [System.IO.Path]::DirectorySeparatorChar)
    )
    $pathFull = [System.IO.Path]::GetFullPath($AbsolutePath)

    return $pathFull.StartsWith($rootFull, [System.StringComparison]::OrdinalIgnoreCase)
}

function Get-RelativeDisplayPath {
    param([string]$AbsolutePath)

    $rootWithSeparator = $projectRoot.TrimEnd([char[]]"\/") + [System.IO.Path]::DirectorySeparatorChar
    $rootUri = [System.Uri]::new($rootWithSeparator)
    $fileUri = [System.Uri]::new($AbsolutePath)
    $relativeUri = $rootUri.MakeRelativeUri($fileUri)

    return [System.Uri]::UnescapeDataString($relativeUri.ToString()) -replace "/", "\"
}

function Get-SafeFileNameFromRelativePath {
    param([string]$RelativePath)

    return $RelativePath `
        -replace "[:\\/]", "__" `
        -replace "\s+", "_"
}

function Resolve-AiContextFile {
    param([string]$InputPath)

    $cleanPath = Normalize-InputPath $InputPath

    if ($null -eq $cleanPath) {
        return $null
    }

    if ([System.IO.Path]::IsPathRooted($cleanPath)) {
        $sourcePath = $cleanPath
    }
    else {
        $sourcePath = Join-Path $projectRoot $cleanPath
    }

    if (-not (Test-Path -LiteralPath $sourcePath)) {
        throw "File not found: $cleanPath"
    }

    $item = Get-Item -LiteralPath $sourcePath

    if ($item.PSIsContainer) {
        Write-Warning "Skipped folder; a file path is required: $cleanPath"
        return $null
    }

    if (-not (Test-PathIsUnderProjectRoot $item.FullName)) {
        throw @"
Path is outside ProjectRoot and cannot be read:
$($item.FullName)

ProjectRoot:
$projectRoot
"@
    }

    $displayPath = $cleanPath
    if ([System.IO.Path]::IsPathRooted($cleanPath)) {
        $displayPath = Get-RelativeDisplayPath $item.FullName
    }

    return [PSCustomObject]@{
        DisplayPath = $displayPath
        SourcePath  = $item.FullName
        Item        = $item
    }
}

function Get-LanguageFromExtension {
    param([string]$Extension)

    switch ($Extension.ToLowerInvariant()) {
        ".py" { return "python" }
        ".ps1" { return "powershell" }
        ".json" { return "json" }
        ".md" { return "markdown" }
        ".html" { return "html" }
        ".css" { return "css" }
        ".js" { return "javascript" }
        ".toml" { return "toml" }
        ".yaml" { return "yaml" }
        ".yml" { return "yaml" }
        ".txt" { return "text" }
        ".usda" { return "text" }
        ".usd" { return "text" }
        default { return "text" }
    }
}

function Format-FileSize {
    param([long]$Bytes)

    if ($Bytes -lt 1024) {
        return "$Bytes B"
    }

    $kilobytes = $Bytes / 1024.0

    if ($kilobytes -lt 1024) {
        return "{0:N1} KB" -f $kilobytes
    }

    $megabytes = $kilobytes / 1024.0
    return "{0:N1} MB" -f $megabytes
}

function Copy-ResolvedAiContextFile {
    param(
        $ResolvedFile,
        [string]$CopyDirectory
    )

    $safeName = Get-SafeFileNameFromRelativePath $ResolvedFile.DisplayPath
    $targetPath = Join-Path $CopyDirectory $safeName

    Copy-Item -LiteralPath $ResolvedFile.SourcePath -Destination $targetPath -Force
    Write-Host "Copied: $($ResolvedFile.DisplayPath)"
}

function Write-AiContextBundle {
    param(
        [System.Collections.Generic.List[object]]$ResolvedFiles,
        [string]$BundlePath
    )

    $createdAt = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $separator = "============================================================"
    $lines = New-Object System.Collections.Generic.List[string]

    $lines.Add("# AI Context Bundle")
    $lines.Add("")
    $lines.Add("Project: $ProjectName")
    $lines.Add("Created: $createdAt")
    $lines.Add("ProjectRoot: $projectRoot")
    $lines.Add("")
    $lines.Add("## Files")
    $lines.Add("")

    $index = 1
    foreach ($file in $ResolvedFiles) {
        $lines.Add("$index. $($file.DisplayPath)")
        $index++
    }

    foreach ($file in $ResolvedFiles) {
        $extension = [System.IO.Path]::GetExtension($file.SourcePath)
        $language = Get-LanguageFromExtension $extension
        $sizeText = Format-FileSize $file.Item.Length
        $content = Get-Content -LiteralPath $file.SourcePath -Raw -Encoding UTF8

        if ($null -eq $content) {
            $content = ""
        }

        $lineCount = 0
        if ($content.Length -gt 0) {
            $lineCount = ($content -split "`n", [System.StringSplitOptions]::None).Count
        }

        $lines.Add("")
        $lines.Add($separator)
        $lines.Add("FILE: $($file.DisplayPath)")
        $lines.Add("LANGUAGE: $language")
        $lines.Add("SIZE: $sizeText")
        $lines.Add("LINES: $lineCount")
        $lines.Add($separator)
        $lines.Add("")
        $lines.Add($content.TrimEnd("`r", "`n"))
    }

    $lines -join "`r`n" | Out-File -LiteralPath $BundlePath -Encoding UTF8
    Write-Host "Bundled: $BundlePath"
}

if ($null -eq $Paths -or $Paths.Count -eq 0) {
    Write-Host "Paste file paths below. Press Ctrl+Z, then Enter, when finished:"
    $stdinLines = @()

    while ($line = [Console]::In.ReadLine()) {
        $stdinLines += $line
    }

    $Paths = $stdinLines
}

$resolvedFiles = New-Object System.Collections.Generic.List[object]
$seenSourcePaths = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
$skippedFileCount = 0

foreach ($path in $Paths) {
    $resolved = Resolve-AiContextFile $path

    if ($null -eq $resolved) {
        $clean = Normalize-InputPath $path
        if ($null -ne $clean) {
            $skippedFileCount++
        }
        continue
    }

    if ($seenSourcePaths.Add($resolved.SourcePath)) {
        $resolvedFiles.Add($resolved)
    }
    else {
        Write-Warning "Skipped duplicate file: $($resolved.DisplayPath)"
        $skippedFileCount++
    }
}

if ($resolvedFiles.Count -eq 0) {
    throw "No valid files were provided. No AI context file was created."
}

$timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
# Always write next to this script (and Collect-AiContextFilesAIReadMe.md), wherever they live.
$outputDirectory = Join-Path $scriptDir "AIContext-$timestamp"
$bundlePath = Join-Path $outputDirectory "AIContext-$timestamp.md"
$manifestPath = Join-Path $outputDirectory "AIContext-$timestamp.manifest.txt"
$copyDirectory = $outputDirectory

New-Item -ItemType Directory -Force -Path $outputDirectory | Out-Null

$shouldCopy = ($Format -eq "Copy") -or ($Format -eq "Both")
$shouldBundle = ($Format -eq "Bundle") -or ($Format -eq "Both")
$copiedFileCount = 0
$bundledFileCount = 0

if ($shouldCopy) {
    foreach ($file in $resolvedFiles) {
        Copy-ResolvedAiContextFile -ResolvedFile $file -CopyDirectory $copyDirectory
        $copiedFileCount++
    }
}

if ($shouldBundle) {
    Write-AiContextBundle -ResolvedFiles $resolvedFiles -BundlePath $bundlePath
    $bundledFileCount = $resolvedFiles.Count
}

"Created: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" | Out-File -LiteralPath $manifestPath -Encoding UTF8
"Project: $ProjectName" | Out-File -LiteralPath $manifestPath -Encoding UTF8 -Append
"ScriptDir: $scriptDir" | Out-File -LiteralPath $manifestPath -Encoding UTF8 -Append
"RunDir: $runDir" | Out-File -LiteralPath $manifestPath -Encoding UTF8 -Append
"ProjectRoot: $projectRoot" | Out-File -LiteralPath $manifestPath -Encoding UTF8 -Append
"Format: $Format" | Out-File -LiteralPath $manifestPath -Encoding UTF8 -Append
"OutputDirectory: $outputDirectory" | Out-File -LiteralPath $manifestPath -Encoding UTF8 -Append
"BundlePath: $(if ($shouldBundle) { $bundlePath } else { '' })" | Out-File -LiteralPath $manifestPath -Encoding UTF8 -Append
"CopyDirectory: $(if ($shouldCopy) { $copyDirectory } else { '' })" | Out-File -LiteralPath $manifestPath -Encoding UTF8 -Append
"CopiedFileCount: $copiedFileCount" | Out-File -LiteralPath $manifestPath -Encoding UTF8 -Append
"BundledFileCount: $bundledFileCount" | Out-File -LiteralPath $manifestPath -Encoding UTF8 -Append
"SkippedFileCount: $skippedFileCount" | Out-File -LiteralPath $manifestPath -Encoding UTF8 -Append
"" | Out-File -LiteralPath $manifestPath -Encoding UTF8 -Append
"Input paths:" | Out-File -LiteralPath $manifestPath -Encoding UTF8 -Append

foreach ($path in $Paths) {
    $clean = Normalize-InputPath $path

    if ($null -ne $clean) {
        $clean | Out-File -LiteralPath $manifestPath -Encoding UTF8 -Append
    }
}

Write-Host ""
Write-Host "Done."
Write-Host "Project root:"
Write-Host $projectRoot
Write-Host "Output folder:"
Write-Host $outputDirectory

if ($shouldBundle) {
    Write-Host "AI context Markdown:"
    Write-Host $bundlePath
}

if ($shouldCopy) {
    Write-Host "Copied files are in:"
    Write-Host $copyDirectory
}

Write-Host "Manifest:"
Write-Host $manifestPath
