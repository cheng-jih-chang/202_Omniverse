# 00_Omniverse-Startup-and-Architecture

本文件說明本專案中 My USD Composer 的啟動方式、Kit 架構，以及與 USDA 場景資料的關係。

專案根目錄：

```text
202_Omniverse
```

雙語 HTML 版：[00_Omniverse-Startup-and-Architecture.html](./00_Omniverse-Startup-and-Architecture.html) · 英文版：[00_Omniverse-Startup-and-Architecture.en.md](./00_Omniverse-Startup-and-Architecture.en.md)

---

## 1. 這個專案中的 Omniverse 是什麼

在本專案中，「Omniverse」不是單一安裝的桌面軟體，而是以 **NVIDIA Omniverse Kit** 為核心、再組裝成可執行應用的開發框架。

目前實際使用的應用是：

```text
my_company.my_usd_composer
```

它是以 Kit App Template 建置出的 **USD Composer 風格授權／檢視應用**，用來開啟與檢視 OpenUSD（含 USDA）場景。

本專案另外有一個獨立的 Python 轉換工具 `convert2usd`，負責把 BIM JSON 轉成 USDA。轉換後的檔案再由 My USD Composer 開啟。

---

## 2. 為什麼安裝方式不像一般軟體

一般軟體通常是：

```text
安裝程式 → 開始功能表捷徑 → 直接開啟
```

Omniverse Kit App 比較像開發專案：

1. 用 Kit App Template 定義應用（`.kit`、Extensions）。
2. 用 Packman 下載／快取 SDK、Python、依賴與 Extensions。
3. 執行 `repo.bat build` 產生 `_build` 下的可執行組合。
4. 用 `kit.exe` 搭配建置後的 `.kit` App Configuration 啟動。

因此：

* 沒有傳統「單一安裝路徑」就等於完整應用。
* `_build` 是建置產物，不是原始碼。
* 移動專案後，通常需要重新 build。
* 依賴快取放在 `PM_PACKAGES_ROOT`，與專案目錄分開。

---

## 3. Omniverse Kit 架構

```mermaid
flowchart TD
    USER[使用者] --> BAT[Open-My-USD-Composer.bat]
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

純文字備援圖（部分 Markdown Viewer 不支援 Mermaid）：

```text
使用者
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

建置與啟動流程：

```mermaid
flowchart LR
    SOURCE[source/apps/*.kit] --> BUILD[repo.bat build]
    EXT[source/extensions/*] --> BUILD
    BUILD --> BUILDKIT[_build/.../kit.exe]
    BUILD --> BUILDAPP[_build/.../apps/*.kit]
    BUILDKIT --> RUN[啟動 Kit App]
    BUILDAPP --> RUN
    RUN --> OPEN[File → Open USDA]
```

---

## 4. 目前專案資料夾架構

```text
202_Omniverse
├── Open-My-USD-Composer.bat          ← 日常啟動器
├── Collect-AiContextFiles.ps1
├── convert2usd\                      ← JSON → USDA Python 專案
│   └── output\1F_building-columns.usda
├── JSON\                             ← BIM JSON 來源
├── notes\                            ← 學習筆記
└── kit-app-template\                 ← Kit App Template 專案
    ├── source\apps\                  ← 原始 .kit 定義
    ├── source\extensions\            ← Extension 原始碼
    └── _build\windows-x86_64\release\
        ├── kit\kit.exe               ← Kit 核心
        └── apps\my_company.my_usd_composer.kit
```

Packman 快取（不是專案目錄）：

```text
%LOCALAPPDATA%\NVIDIA\packman-repo
```

---

## 5. 三種啟動方法

### 方法一：雙擊啟動器（日常推薦）

```text
202_Omniverse\Open-My-USD-Composer.bat
```

啟動器會檢查建置產物，並執行：

```text
kit.exe + my_company.my_usd_composer.kit
```

### 方法二：PowerShell 直接啟動（除錯）

見下一節「最重要的直接啟動命令」。

### 方法三：`repo.bat launch`（互動式開發工具）

```powershell
Set-Location "202_Omniverse\kit-app-template"
.\repo.bat launch
```

再選擇：

```text
my_company.my_usd_composer
```

這是開發工具，不是日常主要啟動方法。

---

## 6. 最重要的直接啟動命令

```powershell
Set-Location "202_Omniverse\kit-app-template"

$env:PM_PACKAGES_ROOT = "$env:LOCALAPPDATA\NVIDIA\packman-repo"

.\_build\windows-x86_64\release\kit\kit.exe `
  .\_build\windows-x86_64\release\apps\my_company.my_usd_composer.kit
```

重點：必須同時提供 `kit.exe` 與 `.kit` App Configuration。

---

## 7. kit.exe、.kit、Extension 與 USD 的關係

| 元件 | 角色 |
|------|------|
| `kit.exe` | 最小執行核心（Kernel），不是完整 USD Composer |
| `.kit` | App Configuration／Manifest，宣告要載入哪些 Extension |
| Extension | 功能模組（UI、USD、Viewport、RTX、自訂設定等） |
| USD／USDA | 場景資料檔，不是應用程式 |

關係可簡化為：

```text
kit.exe（核心）
  + .kit（要載入什麼）
  → Extension Manager 載入模組
  → 形成完整應用
  → File → Open 開啟 USDA 場景
```

若只執行裸的 `kit.exe`、沒有傳入 `.kit`，通常會看到 `kit Usage` 畫面。這表示核心已啟動，但缺少 App Configuration。

---

## 8. repo.bat 的用途

`repo.bat` 是 Kit App Template 的**開發工作流入口**，常見用途：

* `repo.bat build`：建置應用，產出 `_build` 下的 `kit.exe` 與 `.kit`
* `repo.bat launch`：互動式選擇並啟動應用（開發用）
* `repo.bat package`：打包發佈產物（視專案設定）

日常開啟柱模型時，不需要先跑 `repo.bat launch`；雙擊 `Open-My-USD-Composer.bat` 即可。

---

## 9. PM_PACKAGES_ROOT 與 Packman 快取

`PM_PACKAGES_ROOT` 指向 Packman 套件快取目錄，例如：

```text
%LOCALAPPDATA%\NVIDIA\packman-repo
```

說明：

* Packman 負責下載及快取 SDK、Python、Extensions 和依賴。
* `PM_PACKAGES_ROOT` **不是**專案目錄。
* 啟動器只在目前批次程序中設定此變數，不會改寫使用者永久環境變數。
* 刪除專案不會自動刪除 Packman 快取。

---

## 10. Build、Launch、Package 的差異

| 動作 | 用途 |
|------|------|
| Build | 把 `source` 的 `.kit`／Extensions 建置到 `_build` |
| Launch | 啟動已建置的應用（開發工具選單或直接 `kit.exe` + `.kit`） |
| Package | 把建置結果整理成可分發的包裝 |

需要重新 Build 的情況：

* 修改 `.kit`
* 修改 Extension
* 移動專案位置
* `_build` 被刪除
* 更新 Kit App Template
* 啟動器提示找不到 `kit.exe` 或 App Configuration

不需要重新 Build 的情況：

* 只開啟不同 USDA
* 只查看 Stage
* 只調整 Viewport
* 沒有修改 `.kit` 或 Extension

---

## 11. 開啟 1F_building-columns.usda

1. 雙擊：

   ```text
   202_Omniverse\Open-My-USD-Composer.bat
   ```

2. 在應用中：

   ```text
   File → Open
   ```

3. 選擇：

   ```text
   202_Omniverse\convert2usd\output\1F_building-columns.usda
   ```

USDA 是場景資料；開啟它不會改變應用本身，也不需要為此重新 build。

---

## 12. 常見錯誤

### 看到 `kit Usage`

通常表示只啟動了 `kit.exe`，沒有傳入 `.kit` App Configuration。請改用啟動器，或確認命令同時包含：

```text
kit.exe
my_company.my_usd_composer.kit
```

### 啟動器找不到 `kit.exe` 或 App Configuration

表示 `_build` 尚未建置、被刪除，或專案剛移動。請到 `kit-app-template` 執行：

```powershell
.\repo.bat build
```

### 互動選單不是預期行為

若只執行 `repo.bat launch`，會進入互動式選單。日常請改用 `Open-My-USD-Composer.bat`。

### 把 USDA 當成應用

USDA／USD 是場景檔，必須由已啟動的 Kit App 開啟，本身不能獨立當程式執行。

---

## 13. 日常使用建議

1. **平常**：雙擊 `Open-My-USD-Composer.bat`。
2. **開啟柱模型**：`File → Open` → `1F_building-columns.usda`。
3. **除錯啟動命令**：使用第 6 節的 PowerShell 直接啟動。
4. **改了 `.kit` 或 Extension**：先 `repo.bat build`，再啟動。
5. **移動專案後**：通常需要重新 build。
6. **不要**裸啟動 `kit.exe`。
7. **不要**把 Packman 快取當成專案內容來搬移或提交。
