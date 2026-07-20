# Omniverse AI Context Collection README

## Purpose

This document tells future AI assistants how to provide one-paste PowerShell commands for collecting the smallest useful set of files from this project.

Typical locations:

- Parent workspace: `C:\Users\sunny\Project\202_Omniverse`
- Standalone converter: `C:\Users\sunny\Project\202_Omniverse\convert2usd`

Collector script (lives next to this README inside `convert2usd`):

`Collect-AiContextFiles.ps1`

The default output is a timestamped folder next to these two files (the script directory), no matter where they are moved:

`<script-dir>\AIContext-yyyyMMdd-HHmmss\`

Example when both files live in `convert2usd`:

`C:\Users\sunny\Project\202_Omniverse\convert2usd\AIContext-yyyyMMdd-HHmmss\`

Inside that folder:

- `AIContext-yyyyMMdd-HHmmss.md`
- `AIContext-yyyyMMdd-HHmmss.manifest.txt`

---

## 1. Project-root rule

`-ProjectRoot` is always preferred when supplied.

If the user passes an existing folder, that folder is the relative-path resolution base. The script does **not** require `JSON`, `convert2usd`, and `notes` to coexist under that folder.

### Supported roots

**A. Standalone `convert2usd` root** (recommended when working only on the converter):

```text
C:\Users\sunny\Project\202_Omniverse\convert2usd
├─ pyproject.toml
├─ src\
├─ tests\
└─ input\
```

`README.md` and `output\` may exist, but are not required for root detection.

Relative paths are then like:

- `pyproject.toml`
- `src\column_usd\converter.py`
- `tests\test_converter.py`
- `input\1F_building-columns.json`

**B. Parent Omniverse workspace root** (when collecting across sibling areas):

```text
C:\Users\sunny\Project\202_Omniverse
└─ convert2usd\
```

A parent root is valid when it contains a `convert2usd\` subdirectory. Relative paths are then like:

- `convert2usd\pyproject.toml`
- `convert2usd\src\column_usd\converter.py`

`JSON` and `notes` are optional siblings if present; they are **not** required to detect the root.

### Auto-detect order

When `-ProjectRoot` is omitted, candidates are checked in this order:

1. Script directory
2. Current working directory
3. Script directory parent
4. Current working directory parent

A candidate is accepted if it matches A or B above.

### Absolute paths

Absolute paths are accepted, but must resolve under the chosen `ProjectRoot`. Paths outside that root are rejected.

---

## 2. Output rule

For every format, the script first creates a parent folder in the same directory as `Collect-AiContextFiles.ps1` and `Collect-AiContextFilesAIReadMe.md`:

`AIContext-yyyyMMdd-HHmmss`

Example (script in `convert2usd`):

```
C:\Users\sunny\Project\202_Omniverse\convert2usd\AIContext-20260719-203000\
    AIContext-20260719-203000.md
    AIContext-20260719-203000.manifest.txt
```

If you move both files to another folder, the `AIContext-*` output follows that folder.

Output location is independent of how the project root was detected; root detection only affects relative input-path resolution.

Format behavior:

### `-Format Bundle`

Default. Inside the parent folder, produces:

- `AIContext-yyyyMMdd-HHmmss.md`
- `AIContext-yyyyMMdd-HHmmss.manifest.txt`

### `-Format Copy`

Inside the parent folder, copies the selected source files and writes the manifest.

### `-Format Both`

Inside the same parent folder, produces the Markdown bundle, the manifest, and the copied source files.

---

## 3. Standard one-paste command

When the user asks which files are needed, do not only list filenames. Provide a PowerShell command that can be pasted once.

### Standalone convert2usd (preferred)

```powershell
Set-Location "C:\Users\sunny\Project\202_Omniverse\convert2usd"

powershell -ExecutionPolicy Bypass `
  -File .\Collect-AiContextFiles.ps1 `
  -ProjectRoot "C:\Users\sunny\Project\202_Omniverse\convert2usd" `
  -Format Bundle `
  "pyproject.toml" `
  "src\column_usd\converter.py" `
  "tests\test_converter.py"
```

### Parent workspace mode

```powershell
Set-Location "C:\Users\sunny\Project\202_Omniverse\convert2usd"

powershell -ExecutionPolicy Bypass `
  -File .\Collect-AiContextFiles.ps1 `
  -ProjectRoot "C:\Users\sunny\Project\202_Omniverse" `
  -Format Bundle `
  "convert2usd\pyproject.toml" `
  "convert2usd\src\column_usd\converter.py"
```

Rules:

1. Prefer entering the `convert2usd` directory (where the script lives), or pass `-ProjectRoot` explicitly.
2. Invoke the script through:
   `powershell -ExecutionPolicy Bypass -File .\Collect-AiContextFiles.ps1`
3. When `-ProjectRoot` is set, every relative path is resolved against that folder.
4. Wrap every path in double quotes.
5. End every path except the final path with a PowerShell backtick.
6. Do not add a backtick after the final path.
7. Request the smallest useful file set first.
8. Do not request the entire project unless it is genuinely necessary.
9. Prefer exactly one fenced code block when giving reusable commands.
10. Do not use nested fenced code blocks.
11. After execution, ask the user to upload the generated `AIContext-yyyyMMdd-HHmmss.md` file from inside the `AIContext-yyyyMMdd-HHmmss` folder.

---

## 4. Project areas

### `convert2usd`

Python project that converts BIM JSON data into OpenUSD files.

Important files currently include:

- `pyproject.toml`
- `README.md`
- `src\column_usd\__init__.py`
- `src\column_usd\cli.py`
- `src\column_usd\converter.py`
- `tests\test_converter.py`
- `input\1F_building-columns.json`

Generated and environment content such as `.venv` and `output` should not normally be requested unless a specific diagnosis requires a generated USDA file or environment metadata.

When using parent-root mode, prefix these paths with `convert2usd\`.

### Optional sibling areas under `202_Omniverse`

If the parent workspace also contains `JSON` or `notes`, those may be collected in parent-root mode. They are not required for root detection and are usually unnecessary for converter-only bugs.

---

## 5. Recommended context packs

### 5.1 Column JSON to USDA implementation

Use when diagnosing:

- JSON validation
- centimetre-to-metre conversion
- column height fallback
- Prim hierarchy
- `UsdGeomCube` authoring
- Stage save and reopen verification
- CLI conversion behavior

One-paste command (standalone root):

```powershell
Set-Location "C:\Users\sunny\Project\202_Omniverse\convert2usd"

powershell -ExecutionPolicy Bypass `
  -File .\Collect-AiContextFiles.ps1 `
  -ProjectRoot "C:\Users\sunny\Project\202_Omniverse\convert2usd" `
  -Format Bundle `
  "pyproject.toml" `
  "README.md" `
  "src\column_usd\__init__.py" `
  "src\column_usd\common.py" `
  "src\column_usd\models.py" `
  "src\column_usd\floor_lines.py" `
  "src\column_usd\converter.py" `
  "src\column_usd\cli.py" `
  "tests\test_common.py" `
  "tests\test_floor_lines.py" `
  "tests\test_converter.py" `
  "input\1F_building-columns.json"
```

### 5.2 Converter test failure only

Use when a unit test fails and the runtime environment is already known to work.

```powershell
Set-Location "C:\Users\sunny\Project\202_Omniverse\convert2usd"

powershell -ExecutionPolicy Bypass `
  -File .\Collect-AiContextFiles.ps1 `
  -Format Bundle `
  "src\column_usd\converter.py" `
  "tests\test_converter.py"
```

### 5.3 CLI or command-line behavior

Use when:

- arguments are not accepted
- exit codes are wrong
- output paths are wrong
- `--default-height-cm` or `--overwrite` behaves incorrectly

```powershell
Set-Location "C:\Users\sunny\Project\202_Omniverse\convert2usd"

powershell -ExecutionPolicy Bypass `
  -File .\Collect-AiContextFiles.ps1 `
  -Format Bundle `
  "src\column_usd\cli.py" `
  "src\column_usd\converter.py" `
  "README.md"
```

### 5.4 Parent-root cross-area sample

Use when the user explicitly wants paths relative to `202_Omniverse`:

```powershell
Set-Location "C:\Users\sunny\Project\202_Omniverse\convert2usd"

powershell -ExecutionPolicy Bypass `
  -File .\Collect-AiContextFiles.ps1 `
  -ProjectRoot "C:\Users\sunny\Project\202_Omniverse" `
  -Format Bundle `
  "convert2usd\pyproject.toml" `
  "convert2usd\src\column_usd\converter.py"
```

---

## 6. Script behavior

The script:

1. Uses `-ProjectRoot` as the resolution base when that folder exists.
2. Otherwise auto-detects a standalone `convert2usd` root or a parent folder that contains `convert2usd\`.
3. Resolves relative paths from the chosen project root.
4. Rejects paths outside `ProjectRoot`.
5. Fails clearly on missing files.
6. Skips folders and duplicate files with warnings.
7. Stops without creating a bundle if no valid files remain.
8. Includes file path, language, size, line count, and full UTF-8 content in the Markdown bundle.
9. Creates `AIContext-yyyyMMdd-HHmmss` next to the script (same folder as these two files), then writes the Markdown bundle and manifest inside that folder.

Explicit project root examples:

```powershell
# Standalone convert2usd
powershell -ExecutionPolicy Bypass -File .\Collect-AiContextFiles.ps1 `
  -ProjectRoot "C:\Users\sunny\Project\202_Omniverse\convert2usd" `
  -Format Bundle `
  "src\column_usd\converter.py"

# Parent workspace
powershell -ExecutionPolicy Bypass -File .\Collect-AiContextFiles.ps1 `
  -ProjectRoot "C:\Users\sunny\Project\202_Omniverse" `
  -Format Bundle `
  "convert2usd\src\column_usd\converter.py"
```

---

## 7. How AI should choose files

Use the smallest matching context pack.

- Converter behavior: request converter, CLI when relevant, tests, and one representative JSON under `input\`.
- Unit-test failure: request the exact implementation and test file first.
- Input-data issue: request one affected JSON and the parser/converter.
- Documentation issue: request the relevant notes only when they exist and are needed.
- Cross-floor issue: request only the affected floors initially.
- New beams, walls, or slabs support: request the current converter architecture plus one sample JSON for the target element type.

Do not request `.venv`, cache files, all generated USD files, or all JSON files unless they are directly necessary.

---

## 8. Good AI response example

When the user asks:

“柱 JSON 轉成 USDA 的測試失敗，你需要哪些檔案？”

Give one copyable command:

```powershell
Set-Location "C:\Users\sunny\Project\202_Omniverse\convert2usd"

powershell -ExecutionPolicy Bypass `
  -File .\Collect-AiContextFiles.ps1 `
  -Format Bundle `
  "src\column_usd\converter.py" `
  "tests\test_converter.py" `
  "input\1F_building-columns.json"
```

Then tell the user to upload the generated Markdown file from the `AIContext-yyyyMMdd-HHmmss` folder next to `Collect-AiContextFiles.ps1`.

---

## 9. Bad AI response example

Do not only answer:

- `converter.py`
- `test_converter.py`
- `1F_building-columns.json`

That forces the user to locate and upload files manually.

Do not require the old layout that demanded `JSON`, `convert2usd`, and `notes` under one root. Do not provide CadBimBridge paths, `D:\Project\CadBimBridge`, `CadBimBridge.sln`, or a mandatory `src\` prefix from a different project.

---

## 10. Expected installation location

Save these files as:

- `C:\Users\sunny\Project\202_Omniverse\convert2usd\Collect-AiContextFiles.ps1`
- `C:\Users\sunny\Project\202_Omniverse\convert2usd\Collect-AiContextFilesAIReadMe.md`

After copying them into place, a basic canary command is:

```powershell
Set-Location "C:\Users\sunny\Project\202_Omniverse\convert2usd"

powershell -ExecutionPolicy Bypass `
  -File .\Collect-AiContextFiles.ps1 `
  -Format Bundle `
  "src\column_usd\converter.py" `
  "tests\test_converter.py"
```

Expected result:

- A new folder `AIContext-yyyyMMdd-HHmmss` appears in the same directory as these two files.
- Inside it: `AIContext-yyyyMMdd-HHmmss.md` and `AIContext-yyyyMMdd-HHmmss.manifest.txt`.
- The Markdown bundle contains both requested files.
