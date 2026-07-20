# 00_Omniverse-Startup-and-Architecture
This document explains how to launch My USD Composer in this project, the Kit architecture, and how it relates to USDA scene data.

Project root:

```text
202_Omniverse
```

**Bilingual HTML:** [00_Omniverse-Startup-and-Architecture.html](./00_Omniverse-Startup-and-Architecture.html) · **Traditional Chinese:** [00_Omniverse-Startup-and-Architecture.zh_tw.md](./00_Omniverse-Startup-and-Architecture.zh_tw.md)

---

## 1. What Omniverse Is in This Project

In this project, "Omniverse" is not a single installed desktop application. It is a development framework built around **NVIDIA Omniverse Kit** and assembled into a runnable app.

The app in use today is:

```text
my_company.my_usd_composer
```

It is a **USD Composer–style viewing app** built from the Kit App Template, used to open and inspect OpenUSD scenes (including USDA).

A separate Python tool, `convert2usd`, converts BIM JSON to USDA. My USD Composer then opens the converted files.

---

## 2. Why Installation Differs from Typical Software

Typical software follows:

```text
Installer → Start menu shortcut → Launch
```

A Kit App is closer to a development project:

1. Define the app with the Kit App Template (`.kit`, Extensions).
2. Use Packman to download and cache the SDK, Python, dependencies, and Extensions.
3. Run `repo.bat build` to produce the runnable bundle under `_build`.
4. Launch with `kit.exe` plus the built `.kit` App Configuration.

Therefore:

* There is no single install path that equals the full app by itself.
* `_build` is build output, not source code.
* After moving the project, you usually need to rebuild.
* Dependency cache lives in `PM_PACKAGES_ROOT`, separate from the project directory.

---

## 3. Omniverse Kit Architecture

```mermaid
flowchart TD
    USER[User] --> BAT[Open-My-USD-Composer.bat]
    BAT --> KITEXE[Kit Kernel<br/>kit.exe]
    BAT --> APPCONFIG[App Configuration<br/>my_company.my_usd_composer.kit]

    KITEXE --> EXTMGR[Extension Manager]
    APPCONFIG --> EXTMGR

    EXTMGR --> USD[omni.usd / OpenUSD]
    EXTMGR --> UI[omni.ui]
    EXTMGR --> VIEWPORT[Viewport / Hydra]
    EXTMGR --> RTX[RTX Renderer]
    EXTMGR --> CUSTOM[Custom Setup Extension]

    USD --> STAGE[1F_building-columns.usda]
    VIEWPORT --> STAGE
    RTX --> VIEWPORT
```

Plain-text fallback (for Markdown viewers without Mermaid):

```text
User
  │
  ▼
Open-My-USD-Composer.bat
  │
  ├── kit.exe
  │
  └── my_company.my_usd_composer.kit
           │
           ▼
     Extension Manager
       ├── omni.usd
       ├── omni.ui
       ├── Viewport / Hydra
       ├── RTX Renderer
       └── Custom Setup Extension
           │
           ▼
  1F_building-columns.usda
```

### Project data flow

```text
JSON → convert2usd Python → USDA → USD Composer → Viewport / RTX
```

Build and launch flow:

```mermaid
flowchart LR
    SOURCE[source/apps/*.kit] --> BUILD[repo.bat build]
    EXT[source/extensions/*] --> BUILD
    BUILD --> BUILDKIT[_build/.../kit.exe]
    BUILD --> BUILDAPP[_build/.../apps/*.kit]
    BUILDKIT --> RUN[Launch Kit App]
    BUILDAPP --> RUN
    RUN --> OPEN[File → Open USDA]
```

---

## 4. Current Project Folder Layout

```text
202_Omniverse
├── Open-My-USD-Composer.bat          ← daily launcher
├── convert2usd\                      ← JSON → USDA Python project
│   └── output\1F_building-columns.usda
├── JSON\                             ← BIM JSON sources
├── notes\                            ← learning notes
└── kit-app-template\                 ← Kit App Template project
    ├── source\apps\                  ← original .kit definitions
    ├── source\extensions\            ← Extension source
    └── _build\windows-x86_64\release\
        ├── kit\kit.exe               ← Kit kernel
        └── apps\my_company.my_usd_composer.kit
```

Packman cache (not part of the project directory):

```text
%LOCALAPPDATA%\NVIDIA\packman-repo
```

---

## 5. Three Ways to Launch

### Method 1: Double-click the launcher (recommended for daily use)

```text
202_Omniverse\Open-My-USD-Composer.bat
```

The launcher checks build artifacts and passes both `kit.exe` and `my_company.my_usd_composer.kit`.

### Method 2: PowerShell direct launch (debugging)

See section 6. Useful for verifying paths and error messages.

### Method 3: `repo.bat launch` (interactive dev tool)

```powershell
Set-Location "202_Omniverse\kit-app-template"
.\repo.bat launch
```

Then select `my_company.my_usd_composer`. This is not the primary daily launch method.

---

## 6. Most Important Direct Launch Command

```powershell
Set-Location "202_Omniverse\kit-app-template"

$env:PM_PACKAGES_ROOT = "$env:LOCALAPPDATA\NVIDIA\packman-repo"

.\_build\windows-x86_64\release\kit\kit.exe `
  .\_build\windows-x86_64\release\apps\my_company.my_usd_composer.kit
```

**You must** provide both `kit.exe` and the `.kit` App Configuration. Launching bare `kit.exe` usually shows `kit Usage`.

---

## 7. How kit.exe, .kit, Extensions, and USD Relate

| Component | Role |
|-----------|------|
| `kit.exe` | Minimal runtime kernel—not a full USD Composer by itself |
| `.kit` | App Configuration / manifest declaring which Extensions to load |
| Extension | Feature modules (UI, USD, Viewport, RTX, custom setup, etc.) |
| USD / USDA | Scene data files—not the application |

Simplified relationship:

```text
kit.exe (kernel)
  + .kit (what to load)
  → Extension Manager loads modules
  → full application
  → File → Open to load USDA scenes
```

---

## 8. What repo.bat Is For

`repo.bat` is the **development workflow entry point** for the Kit App Template:

* `repo.bat build` — build the app; produces `kit.exe` and `.kit` under `_build`
* `repo.bat launch` — interactively select and launch an app (development)
* `repo.bat package` — package release artifacts (depends on project settings)

For daily column-model viewing, double-click the launcher; you do not need `repo.bat launch` first.

---

## 9. PM_PACKAGES_ROOT and Packman Cache

`PM_PACKAGES_ROOT` points to the Packman package cache, for example:

```text
%LOCALAPPDATA%\NVIDIA\packman-repo
```

Notes:

* Packman downloads and caches the SDK, Python, Extensions, and dependencies.
* `PM_PACKAGES_ROOT` is **not** the project directory.
* The launcher sets this variable only for the current batch process; it does not change permanent user environment variables.
* Deleting the project does not automatically delete the Packman cache.

---

## 10. Build, Launch, and Package Compared

| Action | Purpose |
|--------|---------|
| Build | Build `source` `.kit` / Extensions into `_build` |
| Launch | Start a built app |
| Package | Package build output for distribution |

**Rebuild when:**

* You change `.kit`
* You change an Extension
* You move the project
* `_build` was deleted
* You update the Kit App Template
* The launcher cannot find `kit.exe` or the App Configuration

**No rebuild needed when:**

* You only open a different USDA
* You only inspect the Stage
* You only adjust the Viewport
* You did not change `.kit` or Extensions

---

## 11. Opening 1F_building-columns.usda

1. Double-click:

   ```text
   202_Omniverse\Open-My-USD-Composer.bat
   ```

2. In the app:

   ```text
   File → Open
   ```

3. Select:

   ```text
   202_Omniverse\convert2usd\output\1F_building-columns.usda
   ```

USDA is scene data; opening it does not require a rebuild.

---

## 12. Common Errors

### Seeing `kit Usage`

Usually means only `kit.exe` was started without a `.kit` App Configuration.

### Launcher cannot find `kit.exe` or App Configuration

`_build` was never built, was deleted, or the project was just moved. In `kit-app-template`, run:

```powershell
.\repo.bat build
```

### Interactive menu is unexpected

Running only `repo.bat launch` opens an interactive menu. Use the launcher for daily work.

### Treating USDA as the application

USDA / USD are scene files. They must be opened from a running Kit App.

---

## 13. Daily Usage Recommendations

1. **Normally:** double-click `Open-My-USD-Composer.bat`.
2. **Open the column model:** `File → Open` → `1F_building-columns.usda`.
3. **Debug:** use the PowerShell direct launch in section 6.
4. **After changing `.kit` or Extensions:** run `repo.bat build`, then launch.
5. **After moving the project:** rebuild is usually required.
6. **Do not** launch bare `kit.exe`.
7. **Do not** treat the Packman cache as project content to move or commit.
