# 02_OpenUSD-Formats-and-Omniverse-Loading

本文件說明 **OpenUSD**（Universal Scene Description）常見的檔案副檔名差異、與其他 3D／BIM 相關格式的比較，以及 **NVIDIA Omniverse** 實際「讀取一份檔案」時概念上會發生什麼事。內容刻意不深入教 USDA 語法細節（Prim／Attribute／Reference 怎麼寫），語法教學請見筆記三；本篇聚焦在「格式怎麼選」與「讀檔流程怎麼理解」。

專案根目錄：

```text
202_Omniverse
```

雙語 HTML 版：[02_OpenUSD-Formats-and-Omniverse-Loading.html](./02_OpenUSD-Formats-and-Omniverse-Loading.html) · 英文版：[02_OpenUSD-Formats-and-Omniverse-Loading.en.md](./02_OpenUSD-Formats-and-Omniverse-Loading.en.md)

USDA 語法教學：[03_USDA-Format-Guide.zh_tw.md](./03_USDA-Format-Guide.zh_tw.md) · [03_USDA-Format-Guide.en.md](./03_USDA-Format-Guide.en.md)

相關筆記：[01_openusd-omniverse-notes.zh_tw.md](./01_openusd-omniverse-notes.zh_tw.md) 與 [00_Omniverse-Startup-and-Architecture.zh_tw.md](./00_Omniverse-Startup-and-Architecture.zh_tw.md)

---

## 目錄

1. [OpenUSD 是什麼](#1-openusd-是什麼)
2. [Stage 不是單一檔案](#2-stage-不是單一檔案)
3. [OpenUSD 與 Omniverse 的關係](#3-openusd-與-omniverse-的關係)
4. [USD 相關副檔名比較](#4-usd-相關副檔名比較)
5. [與其他相關格式比較](#5-與其他相關格式比較)
6. [Omniverse 如何讀取檔案](#6-omniverse-如何讀取檔案)
7. [開啟不同格式時的差異](#7-開啟不同格式時的差異)
8. [Asset Resolver 與相對路徑](#8-asset-resolver-與相對路徑)
9. [Sublayer、Reference、Payload 讀檔差異](#9-sublayerreferencepayload-讀檔差異)
10. [載入 Payload](#10-載入-payload)
11. [Stage、Layer 與檔案儲存](#11-stagelayer-與檔案儲存)
12. [本專案建議的檔案工作流](#12-本專案建議的檔案工作流)
13. [常見讀檔問題](#13-常見讀檔問題)
14. [重點摘要與延伸閱讀](#14-重點摘要與延伸閱讀)

---

## 1. OpenUSD 是什麼

**OpenUSD**（Open Universal Scene Description，常簡稱 USD）是 Pixar 開源、目前由 Alliance for OpenUSD（AOUSD）持續發展的場景描述框架。第一個必須建立的觀念：

> **提示：** OpenUSD **不只是一種檔案格式**。它是一套「多份資料如何組合成同一個世界」的系統，檔案格式只是它的其中一層。

### 為什麼不是「另一種 .fbx」

單一模型檔案通常只回答「這個東西長什麼樣子」。OpenUSD 額外提供：

- **Scenegraph**（場景圖）：以節點階層描述整個世界。
- **Composition**（組合）：多個檔案可以對同一個物件疊加、覆寫意見，最後合成一份結果。
- **延遲載入**：大型場景可以只載入目前需要的部分。
- **跨應用互通**：同一份 Stage 可被多個工具同時開啟、編輯、模擬。

這些能力合在一起，才是 OpenUSD 真正的核心價值；檔案格式（`.usda`／`.usdc`／`.usd`／`.usdz`）只是把上述資料**序列化到磁碟**的手段。

### 核心詞彙一覽

以下詞彙在筆記一已有完整說明，本篇只列出定義供快速對照：

| 術語 | 一句話說明 |
| ---- | ---------- |
| Scenegraph | 場景的樹狀節點結構，OpenUSD 的資料骨架 |
| Stage | 應用程式所見、**組合完成**的場景 |
| Prim | 場景樹中的節點／物件（primitive） |
| Property | Prim 上資料的總稱，涵蓋 Attribute 與 Relationship |
| Attribute | 有型別的數值（如座標、顏色、風量） |
| Relationship | 指向其他路徑的關聯（如「這個感測器監看哪台泵」） |
| Layer | 儲存與編輯單位，通常對應一個 `.usd`／`.usda`／`.usdc` 檔 |
| Layer Stack | 多個 Layer 依強弱順序疊起來的組合鏈 |
| Composition | 多份意見合成最終 Stage 的整體機制 |

### 建立場景樹的簡單例子

OpenUSD 的 Scenegraph 可以依專業分區組織建築場景。概念示意：

```text
/Building
├── /Architecture
│   ├── /Walls
│   ├── /Doors
│   └── /Windows
├── /Structure
│   ├── /Columns
│   └── /Beams
└── /MEP
    ├── /Pipes
    ├── /Ducts
    └── /Equipment
```

本專案 `202_Omniverse\convert2usd` 目前實際輸出的階層更接近「樓層 → 構件類型」：

```text
/Building
/Building/Levels/Level_1F
/Building/Levels/Level_1F/Columns/Column_C01
/Building/Levels/Level_1F/Columns/Column_C01/Geometry
/Building/Levels/Level_1F/Slabs/Slab_S01
```

也就是 `Building → Levels → Level_XX → Columns / Beams / Slabs → 個別構件 → Geometry`。兩種組織都合法：前者偏專業分區，後者偏樓層交付。你不需要先懂 USDA 逐字語法，先能看懂這棵樹在描述什麼，就已經掌握了 OpenUSD 的 Scenegraph 精神。完整語法見 [03_USDA-Format-Guide.zh_tw.md](./03_USDA-Format-Guide.zh_tw.md)。

---

## 2. Stage 不是單一檔案

初學者最容易犯的錯誤，是把「開啟一個 Stage」想成「開啟一個檔案」。實際上：

> **注意：** Stage 是**組合出來的結果**，不是磁碟上某一個檔案的原始內容。你在 Viewport 看到的畫面，可能是好幾個 Layer 疊加後才出現的樣子。

### Stage 的組成來源

一個 Stage 在概念上可能同時由下列來源合成：

- **Root Layer**：開啟 Stage 時指定的主要檔案，是整個 Layer Stack 的起點。
- **Sublayers**：Root Layer 內宣告、要疊進同一個命名空間的其他 Layer。
- **References**：從別處引入的外部資產或 Prim。
- **Payloads**：可延遲載入的重型外部資產。
- **Session Layer**：只存在於**目前應用程式執行期間**的暫時性 Layer，通常放在 Layer Stack 最上層（最強），用來承載「這次開啟時的臨時覆寫」，例如選取狀態、暫時隱藏、臨時調色，預設不會被寫回磁碟上的 Root Layer。

### 組合示意圖

概念上可把 Root Layer 想成入口，再掛上其他意見來源：

```text
Root Layer
├── Sublayer：建築
├── Sublayer：材質
├── Reference：結構模型
└── Payload：大型設備模型
        ↓
    Composed Stage
```

```mermaid
flowchart TD
    SESSION[Session Layer<br/>暫時覆寫，不落地存檔] --> STAGE[Composed Stage<br/>應用程式最終看到的世界]
    ROOT[Root Layer<br/>例如 1F_building-columns.usda] --> STAGE
    SUB1[Sublayer: structure.usdc] --> STAGE
    SUB2[Sublayer: operations.usda] --> STAGE
    REF[Reference: 外部資產] --> STAGE
    PAYLOAD[Payload: 重型資產，可載入/卸載] --> STAGE
```

純文字備援圖：

```text
Session Layer（暫時覆寫，最強、不落地）
        │
        ▼
Composed Stage ◄── Root Layer（開啟時指定的主檔）
        ▲          ├── Sublayer A
        │          └── Sublayer B
        ├── Reference（外部資產，引入新路徑）
        └── Payload（重型資產，可 Loaded/Unloaded）
```

> **重點：** 記住這句話——「Layer 是意見來源，Stage 是合成結果」。Root Layer 是 Stage 的入口之一，不代表全部內容都寫在同一個檔案裡。當畫面跟你預期不一樣時，第一個該問的問題永遠是：「這個結果是哪些 Layer 疊出來的？」而不是「這個檔案裡寫了什麼？」

---

## 3. OpenUSD 與 Omniverse 的關係

這是本篇最重要、也最容易被混淆的一點：

> **警告：** **OpenUSD ≠ Omniverse**。OpenUSD 是開放的場景描述規範／函式庫，任何工具都可以實作它；Omniverse 是 NVIDIA 建立在 OpenUSD 之上的**產品與平台**。兩者是不同層級的東西，不能互換使用。

### 兩者的角色差異

| 項目 | OpenUSD | Omniverse |
| ---- | ------- | --------- |
| 本質 | 開放場景描述規範／函式庫（`pxr` 系列 API） | NVIDIA 的平台與應用生態（Kit、App、Connector） |
| 授權與治理 | Alliance for OpenUSD（AOUSD）主導的開放標準 | NVIDIA 的商業產品與工具鏈 |
| 是否綁定廠商 | 不綁定；Autodesk、Apple、Adobe 等都有支援 | 綁定 NVIDIA 的 Kit 框架與相關工具 |
| 你能拿到什麼 | Stage、Layer、Composition、Schema 等核心能力 | 上述能力 **加上** 渲染、模擬、協作等應用層功能 |

### Omniverse 在 OpenUSD 之上多加了什麼

單靠 OpenUSD 本身，你只有「資料如何組合」的規則；Omniverse 額外提供的是**執行環境與工具**：

- **RTX 渲染**：即時光線追蹤 Viewport，讓 Stage 內容可視化。
- **物理模擬**：透過 PhysX 解讀 USD 物理相關 Schema（Collision、Rigid Body 等）。
- **Kit 框架**：Extension 化的應用開發平台，`my_company.my_usd_composer` 就是用它建置出來的。
- **多人協作**：多個使用者／工具同時對同一個 Stage 提出意見（Live Session 等機制）。
- **數位孿生應用**：把 OpenUSD 的組合能力延伸到即時營運資料、感測器串流等場景。

### 本專案的檔案流程

```mermaid
flowchart LR
    JSON[BIM JSON<br/>202_Omniverse\JSON] --> CONVERT[convert2usd<br/>202_Omniverse\convert2usd]
    CONVERT --> USDA[USDA 輸出<br/>202_Omniverse\convert2usd\output]
    USDA --> COMPOSER[my_company.my_usd_composer<br/>Kit App]
    COMPOSER --> VIEW[Viewport 檢視/驗證]
```

純文字版本：

```text
BIM JSON（202_Omniverse\JSON，單位 cm）
        │
        ▼
convert2usd（202_Omniverse\convert2usd，Python 轉換工具）
        │  柱／梁／樓板 → Z-up、公尺、userProperties:* 屬性
        ▼
USDA 輸出（202_Omniverse\convert2usd\output\*.usda）
        │
        ▼
my_company.my_usd_composer（Kit App，File → Open 開啟 USDA）
```

`convert2usd` 是**獨立於 Omniverse 的 Python 專案**，它只依賴 OpenUSD 的 `pxr` 函式庫來寫出 USDA；它不需要 Omniverse Kit 執行環境。My USD Composer 才是 Omniverse 端負責「打開檔案、渲染、檢視」的角色。這正好示範了 OpenUSD 與 Omniverse 分工的具體樣子。

---

## 4. USD 相關副檔名比較

`.usd`、`.usda`、`.usdc`、`.usdz` 四個副檔名經常被混用，但語意各不相同。

> **提示：** 選副檔名前先問自己：「我現在要的是人類可讀、極速讀寫，還是打包交付？」三個目的分別對應 USDA、USDC、USDZ。`.usd` 則是刻意保持模糊的通用副檔名。

| 副檔名 | 內部表示 | 人類可讀 | 讀寫效能 | 可否直接編輯存回 | 典型用途 | 備註 |
| ------ | -------- | -------- | -------- | ---------------- | -------- | ---- |
| `.usda` | ASCII 純文字（USD Text Format） | 高 | 中／低（大型幾何較慢） | 可以，文字編輯器即可開 | 學習、除錯、版本控管、程式產出後人工檢視 | 適合 Git diff／code review |
| `.usdc` | Crate 二進位格式（USD Crate） | 否，二進位 | 高，支援高效隨機存取 | 需透過 USD API 存回，不能用文字編輯器改 | 正式大型幾何、生產環境資產 | 檔案通常較小、開檔較快 |
| `.usd` | **不固定**：可能是文字，也可能是二進位 Crate | 視實際內容而定 | 視實際內容而定 | 視實際內容而定 | 通用交換用副檔名 | 應用程式靠**檔案內容判斷**實際格式，不是靠副檔名本身 |
| `.usdz` | 未壓縮 ZIP 封裝，內含一個或多個 Layer 與相依資源（貼圖等） | 否，屬封裝格式 | 視內容而定 | 一般視為**封裝後不易原地編輯**，多數工具會先解包 | 交付、分享、AR 檢視 | 是**封裝格式**，不是新的場景模型規則；內部語意仍是 OpenUSD |

### 常見誤解澄清

- `.usd` 不代表「一定是文字」或「一定是二進位」——它是刻意保留彈性的通用副檔名，實際格式由檔案內容（magic header）與已註冊的 File Format Plugin 決定。
- `.usdz` 不會發明另一套 Stage／Prim／Composition 規則；它只是把既有 USD 資料與相依資源包成單一可分發檔案。
- USDC 不代表「一定比 USDA 好」；USDA 在協作、審查、教學上有 USDC 拿不到的優勢，兩者是互補、不是取代關係。

---

## 5. 與其他相關格式比較

OpenUSD 常被拿來跟 OBJ、FBX、glTF、GLB、IFC 比較。這裡用中立角度列出差異，**沒有任何一種格式能完全取代其他格式**——它們原本就是為不同目的設計的。

| 格式 | 主要設計目的 | 場景圖／階層 | 材質 | 動畫／骨架 | Composition（分層組合） | BIM／營建語意 |
| ---- | ------------ | ------------ | ---- | ---------- | ------------------------ | -------------- |
| OBJ | 幾何交換的最小公分母 | 幾乎沒有，僅幾何列表 | 需搭配 `.mtl`，功能簡單 | 不支援 | 不支援 | 不支援 |
| FBX | DCC／遊戲管線之間的資產交換 | 有，支援節點階層 | 支援，含較完整的材質資訊 | 支援，含骨架動畫 | 不支援（單一檔案為主） | 不支援 |
| glTF | 高效率、即時渲染／網頁傳輸用的場景交換 | 有，JSON 描述節點階層 | 支援 PBR 材質 | 支援動畫與蒙皮 | 不支援 | 不支援 |
| GLB | glTF 的**單一二進位封裝**版本 | 與 glTF 相同 | 與 glTF 相同 | 與 glTF 相同 | 不支援 | 不支援 |
| IFC | openBIM 建築／營建領域的中立資料交換 | 有，含建築領域階層 | 有限 | 基本不支援 | 不支援（傳統上為單一模型交換） | **強**，原生具備牆、門、材料、屬性集、分類等語意 |
| OpenUSD | 大型場景的分層協作、組合與跨應用互通 | 有，且可跨檔案組合 | 支援（`UsdShadeMaterial`） | 支援（time-sampled Attribute） | **強**，是核心能力 | **原生沒有**，需靠自訂 Schema／Attribute 補上 |

### 對本專案特別重要的一點

> **注意：** OpenUSD **原生沒有**完整的 IFC／Revit BIM 語意（例如標準化的屬性集、分類系統、營建領域關係）。本專案目前是透過 `userProperties:*` 這個自訂屬性命名空間，把 BIM JSON 裡的資訊（`sourceId`、`columnMark`、`baseLevel`、`revitCategory` 等）搬到 OpenUSD Attribute 上，這是**專案自己的映射方式**，不是 OpenUSD 官方標準 BIM Schema。

也因此，「BIM JSON → convert2usd → USDA」這條路線，本質上是把 IFC／Revit 風格的營建資料，**重新表達**成 OpenUSD 的 Prim／Attribute，而不是讓 OpenUSD 自動理解 IFC 語意。

---

## 6. Omniverse 如何讀取檔案

這一節把「開啟一個 USD 檔案」拆成概念上的步驟。以下流程是**簡化過的概念模型**，用來建立直覺，不是 Omniverse／OpenUSD 內部實作的逐行說明。

> **提示：** 讀這節時，把自己想成正在追蹤 `File → Open` 之後、畫面出現模型之前，到底發生了哪些事。

### 14 步概念流程

1. 使用者在 My USD Composer 執行 `File → Open`，或應用程式啟動時指定要開啟的檔案。
2. Kit App 內的 USD 相關 Extension（`omni.usd`）呼叫 `Usd.Stage.Open()`，把檔案路徑交給 OpenUSD。
3. OpenUSD 先確定這是**哪一個 Root Layer**——也就是這次組合的起點。
4. **Asset Resolver** 介入，把使用者給的路徑（可能是相對路徑、`@...@` 語法、或搜尋路徑）解析成實際可讀取的位置。
5. 根據副檔名與檔案內容，選擇對應的 **File Format Plugin**（USDA 文字解析器／USDC Crate 讀取器／USDZ 的 ZIP 解包器）。
6. 讀入 Root Layer 的原始內容，解析出這個 Layer 宣告了哪些 PrimSpec（尚未合成，只是「這個檔案自己寫了什麼」）。
7. 掃描 Root Layer 中宣告的 **Sublayers** 清單（如果有）。
8. 對每個 Sublayer 路徑，再次透過 Asset Resolver 解析位置，遞迴讀取其內容，逐一加入 Layer Stack。
9. 依規則排出 **Layer Stack 的強弱順序**（概念上：較靠前／較強的意見會在之後的合成階段勝出）。
10. 逐層掃描 PrimSpec，建立初步的 **Composition 結構**——這時候 Reference／Payload 還只是「待處理的引用清單」，內容尚未展開。
11. 針對每個 **Reference**，透過 Asset Resolver 解析目標資產路徑，讀入其內容並掛到指定的 Prim 路徑下（可能再遞迴觸發該資產自己的 Sublayer／Reference）。
12. 針對每個 **Payload**，先檢查目前的 Load Rules（載入規則）：需要載入的才真正讀取內容，其餘只建立「未載入」的佔位節點。
13. 把以上所有意見依組合規則合成（compose）出最終結果，決定每個 Prim 最終要顯示哪些 Attribute 值、哪些子階層——這就是使用者最終看到的 **Composed Stage**。
14. Hydra（渲染委派層）讀取 Composed Stage 的幾何、材質、燈光資料，交給 RTX 等渲染器畫出畫面；之後任何互動（切換 Variant、載入 Payload、編輯 Attribute）都會觸發局部的重新合成（recomposition），而不是整份重新讀檔。

### 流程圖

```mermaid
flowchart TD
    A[使用者 File - Open] --> B[Usd.Stage.Open]
    B --> C[確定 Root Layer]
    C --> D[Asset Resolver 解析路徑]
    D --> E[選擇 File Format Plugin]
    E --> F[讀取 Root Layer PrimSpec]
    F --> G[掃描 Sublayers 清單]
    G --> H[遞迴讀取每個 Sublayer]
    H --> I[排出 Layer Stack 強弱順序]
    I --> J[建立初步 Composition 結構]
    J --> K[展開 Reference]
    K --> L[檢查 Payload 載入規則]
    L --> M[合成 Composed Stage]
    M --> N[Hydra 渲染委派]
    N --> O[RTX Viewport 顯示畫面]
```

純文字備援圖：

```text
使用者開啟 main.usda
        ↓
解析檔案與資產路徑
        ↓
開啟 Root Layer
        ↓
讀取 Sublayer／Reference／Payload
        ↓
組合 Layer Stack 與 Prim Opinions
        ↓
建立 Composed Stage
        ↓
Stage Tree 顯示 Prim
        ↓
Viewport／Physics／Extensions 使用 Stage 資料
```

較細的管線：

```text
File → Open
  │
  ▼
Usd.Stage.Open()
  │
  ▼
確定 Root Layer ──► Asset Resolver 解析路徑 ──► 選擇 File Format Plugin
  │
  ▼
讀取 Root Layer PrimSpec
  │
  ▼
掃描 Sublayers ──► 遞迴讀取每個 Sublayer ──► 排出 Layer Stack 強弱順序
  │
  ▼
建立 Composition 結構
  ├── 展開 Reference（讀入外部資產）
  └── 檢查 Payload 載入規則（Loaded / Unloaded）
  │
  ▼
合成 Composed Stage
  │
  ▼
Hydra 渲染委派 → RTX Viewport 顯示畫面
```

> **重點：** 「讀檔」不是一次性的單一動作，而是「解析路徑 → 選格式 → 讀 Layer → 疊 Sublayer → 展開 Reference → 檢查 Payload → 合成 → 渲染」一整條管線。之後任何一步出錯（路徑、格式、單位、載入規則），畫面都可能「看起來不對但沒有明確錯誤訊息」。

---

## 7. 開啟不同格式時的差異

同樣是「開啟一個檔案」，實際發生的事情依格式不同會有明顯差異。

| 格式 | 開啟時的主要行為 | 對使用者的影響 |
| ---- | ---------------- | -------------- |
| USDA | 逐行解析文字語法，建立 PrimSpec | 開檔時間隨檔案大小線性增加；可直接用文字編輯器對照除錯 |
| USDC | 以 Crate 格式做記憶體對映（memory-mapped）讀取，支援隨機存取 | 大型幾何開檔通常較快、較省記憶體；但完全不能用文字工具檢查內容 |
| `.usd`（未指定內部格式） | 應用程式先偵測實際內容，再交給對應的 File Format Plugin | 使用者無法只看副檔名判斷效能／可讀性，必須知道實際內部格式 |
| USDZ | 先當作 ZIP 容器解包，取出內部的 Root Layer 與相依資源，再走一般 USD 開檔流程 | 開檔多一層解包成本；一般視為交付用途，不適合當作可反覆編輯的工作檔 |
| 非 USD 格式（OBJ／FBX／glTF／IFC 等） | **不會**被 OpenUSD 原生當作 Layer 讀取；需要透過對應的 Importer／Converter Extension 先轉換或匯入成 USD 資料 | 這是「匯入」而非「開啟」——轉換後的資料才會進入 Stage；原始檔案的分層／組合語意不會被保留 |

> **注意：** 對非 USD 格式而言，「開啟」實際上是「先匯入、再產生對應的 USD Prim」，這與直接開啟 `.usda`／`.usdc`／`.usd`／`.usdz` 這種「原生走 Composition 管線」的行為本質不同。本專案的 `convert2usd` 正是扮演這個「先轉換、再交給 Omniverse 開啟」的角色，只是它在 Omniverse 之外、以獨立 Python 流程完成轉換。

---

## 8. Asset Resolver 與相對路徑

**Asset Resolver** 是 OpenUSD 用來把「一個路徑字串」轉換成「實際可讀取位置」的機制。它在 Reference、Payload、Sublayer 宣告相對路徑時特別重要。

### `@...@` 語法

USDA 中，資產路徑習慣寫在 `@` 符號之間。相對路徑通常相對於**擁有該資產路徑的 Layer**，不要把它當成普通字串處理：

```usda
def Xform "Building" (
    prepend references = @./models/building.usdc@</Building>
)
{
}
```

上面這段的意思是：把 `./models/building.usdc` 內的 `/Building` Prim 組合到目前的 `Building` Prim。完整語法見 [03_USDA-Format-Guide.zh_tw.md](./03_USDA-Format-Guide.zh_tw.md)。

重點在於，這個相對路徑**不是相對於使用者目前的工作目錄**，而是：

> **提示：** 相對路徑預設是相對於**引用它的那個 Layer 檔案所在的位置**，不是相對於目前開啟的 Stage 的 Root Layer，也不是相對於執行程式的目錄。

### 為什麼這件事很容易出錯

如果你把一個 USDA 檔案從 `202_Omniverse\convert2usd\output\` 搬到別的資料夾，但它內部用相對路徑引用了 `./assets/ahu.usdc`，Asset Resolver 會依照**檔案的新位置**重新計算相對路徑——如果 `assets` 資料夾沒有跟著移動，引用就會解析失敗。

常見的解析結果分類：

| 情況 | Resolver 行為 |
| ---- | -------------- |
| 相對路徑，目標檔案存在於預期位置 | 正常解析並讀取 |
| 相對路徑，目標檔案不存在 | 該 Reference／Payload／Sublayer 解析失敗，通常在 Composition 或 Console 出現警告 |
| 絕對路徑 | 直接使用，不受檔案搬移影響，但失去可攜性 |
| 搜尋路徑（search path，依環境設定） | 依應用程式或 Resolver 設定的搜尋順序尋找，行為依設定而異 |

> **注意：** 本專案目前的 USDA 輸出以單一檔案為主（柱／梁／樓板各自輸出、暫不含跨檔案 Reference），但只要日後開始拆分資產檔案，就必須認真規劃資料夾結構與相對路徑策略，否則搬動專案很容易讓引用全部失效。

---

## 9. Sublayer、Reference、Payload 讀檔差異

三者常被放在一起討論，因為它們都是「把其他資料帶進目前 Stage」的機制，但讀檔行為不同。完整語法範例請見筆記三；這裡只比較概念與讀檔時機。

| 機制 | 主要用途 | 命名空間行為 | 讀檔時機 | 是否可延遲載入 |
| ---- | -------- | ------------ | -------- | --------------- |
| Sublayer | 同一命名空間下疊加專業／覆寫資料 | 通常共享同一路徑空間 | 隨 Layer Stack 一起讀取，開啟 Root Layer 時就會讀 | 否，屬於基本組合的一部分 |
| Reference | 把外部資產／Prim 引入新的路徑 | 可被引入到新的 Prim 路徑下 | 一般在合成階段就會展開讀取 | 否（沒有內建的載入／卸載開關） |
| Payload | 把「重型」外部資產掛進場景樹 | 與 Reference 類似 | 依 Load Rules 決定；未載入時只建立佔位節點 | **是**，這是它與 Reference 最大的差異 |

### 三者的簡單心智模型

```text
Sublayer  = 同一份世界的多層意見疊加（像透明圖層疊圖）
Reference = 把外部資產「掛」進場景樹的新位置（像插入一個連結元件）
Payload   = 跟 Reference 很像，但多了「先掛位置、內容晚點再載入」的開關
```

> **重點：** 判斷該用哪一個，先問：「這是不是同一份世界的疊層意見？」是 → Sublayer；「這是不是要重複使用的外部資產？」是，且不大 → Reference；「這是不是很重、不想一開始就整包載入？」是 → Payload。

---

## 10. 載入 Payload

Payload 存在的核心理由就是**延遲載入**，因此它有一個 Reference 沒有的狀態概念：

- **Loaded**（已載入）：Payload 指向的內容已經被讀取並合成進 Stage，Viewport 可以看到實際幾何。
- **Unloaded**（未載入）：場景樹裡仍存在這個 Prim 的位置與基本資訊，但內部細節內容尚未讀取，通常也不會出現在渲染畫面中。

### 為什麼這對大型場景重要

想像一座工廠有數十條產線，每條都是一個掛了 Payload 的重型資產：

- 全部 Loaded：開檔時間與記憶體用量會隨場景規模顯著增加。
- 只 Loaded 目前要檢視／模擬的那幾條：開檔快、記憶體用量低，其餘產線仍「知道自己在場景樹的哪裡」，需要時再載入。

> **提示：** 可以把 Unloaded Payload 想成「地圖上畫了這個建築物的輪廓與位置，但還沒把裡面的裝修細節搬進來」；真正要進去看細節時，才把內容「搬進來」（載入）。

### 概念層級的操作方式

在 `pxr` API 層面，載入與卸載大致對應 `Usd.Stage` 上的載入相關方法與 Load Rules 設定（例如指定要載入哪些路徑、全部載入、或全部保持未載入）。具體方法名稱與參數屬於語法細節，若要動手操作，建議對照官方 `pxr` API 文件與筆記三的範例一併閱讀，本篇只建立「Loaded／Unloaded 是兩種明確狀態」這個概念。

---

## 11. Stage、Layer 與檔案儲存

「存檔」這個動作在 OpenUSD 裡比一般應用程式複雜一點，因為一個 Stage 背後可能牽涉多個 Layer。

### Edit Target（編輯目標）

當你在 Composed Stage 上做修改（例如改一個 Attribute 的值），這個修改實際上必須被寫到**某一個具體的 Layer** 裡——這個「目前修改會寫進哪個 Layer」的設定，就是 **Edit Target**。

> **注意：** 如果 Edit Target 設定的不是你以為的那個 Layer，你做的修改可能寫進了 Session Layer（不會被存檔）、或寫進了某個你沒打算修改的 Sublayer，而不是你預期的 Root Layer。

### Save Stage 與 Save Layer 的差異

| 動作 | 行為 |
| ---- | ---- |
| Save Layer（儲存單一 Layer） | 只把指定的那個 Layer 的變更寫回它自己對應的檔案 |
| Save Stage（儲存整個 Stage） | 概念上會走訪目前 Layer Stack 中「有對應檔案路徑、且有未儲存變更」的 Layer，逐一儲存 |

兩者的共同前提：**只有已經有實際檔案路徑的 Layer 才能被存檔**。

### 匿名 Layer（Anonymous Layer）

- Session Layer 預設就是一種匿名 Layer：它存在於記憶體中，**沒有對應的磁碟檔案路徑**。
- 匿名 Layer 無法被「Save」——因為 Save 需要一個目標檔案路徑；如果要保留匿名 Layer 的內容，通常需要透過「匯出（Export）」成一個具名檔案，或者把內容合併／攤平（flatten）到其他有路徑的 Layer 上。

> **重點：** 看到修改「消失了」，優先檢查兩件事：一、Edit Target 是不是指到了 Session Layer 或其他匿名 Layer；二、有沒有真的執行儲存動作，還是只是在記憶體中的 Composed Stage 上暫時看到結果。

---

## 12. 本專案建議的檔案工作流

結合前面幾節，本專案目前實際可行、也建議遵循的檔案工作流如下：

```mermaid
flowchart LR
    A[BIM JSON<br/>202_Omniverse\JSON] --> B[驗證 schemaVersion / unit]
    B --> C[convert2usd 轉換<br/>202_Omniverse\convert2usd]
    C --> D[USDA 輸出<br/>202_Omniverse\convert2usd\output]
    D --> E[pxr 直接檢查<br/>或 My USD Composer 開啟]
    E --> F[Viewport 檢視與驗證]
```

純文字版本：

```text
BIM JSON（202_Omniverse\JSON）
        │  單位 cm、schemaVersion 需相符
        ▼
驗證輸入（converter 內建檢查：schemaVersion、unit、必要欄位）
        │
        ▼
convert2usd 轉換（202_Omniverse\convert2usd）
        │  柱／梁／樓板 → Z-up、公尺、userProperties:* 屬性
        ▼
USDA 輸出（202_Omniverse\convert2usd\output\*.usda）
        │
        ├── 用 pxr（Python）直接開啟、Traverse 檢查
        │
        └── 用 My USD Composer（File → Open）開啟檢視
```

### 各格式在此工作流中的角色

- **USDA**：目前 `convert2usd` 的唯一輸出格式，也是最適合學習、除錯、版本控管與人工檢查的階段。
- **USDC**：當幾何量或屬性數量大幅增加，檔案變大、開檔變慢時，可以考慮把正式資產轉存成 USDC；這是**未來可能的優化方向**，目前 converter 尚未實作。
- **USDZ**：若日後需要把模型交付給不方便安裝完整 Omniverse／USD 工具的對象（例如行動裝置 AR 檢視），USDZ 是合適的封裝目標；目前專案尚未有這個交付需求。

> **警告：** 不要為了「聽起來更快」而幫任何格式編出具體的效能倍數（例如「USDC 比 USDA 快 10 倍」）。實際效能差異取決於場景規模、幾何複雜度、硬體與 I/O 環境，本篇刻意只用「通常較快／較省記憶體」這種相對描述，避免給出未經實測、可能誤導的數字。

### converter 目前的已知限制

寫工作流時務必記得 `202_Omniverse\convert2usd` 目前的實際能力邊界：

- 只處理**柱（Column）、梁（Beam）、樓板（Slab）**三種構件類型。
- 輸入單位固定為**公分（cm）**，輸出固定轉換為**公尺、Z-up**。
- BIM 屬性一律寫入 `userProperties:*` 這個自訂命名空間下的 Attribute。
- 目前**不會**產生材質（Material）、Reference、Payload 或 Variant——構件之間彼此獨立，沒有跨檔案引用。

在讀檔或除錯前，先確認你面對的 USDA 是不是就是上述能力範圍內的產出，可以避免去找一個「converter 本來就還沒做」的功能。

---

## 13. 常見讀檔問題

以下是實務上最常遇到、也最容易花時間排查的讀檔問題。

### 1. 副檔名與實際內容不一致

把檔案改名成 `.usda` 但內容其實是二進位 Crate（或反過來），部分工具可能仍嘗試依內容判斷格式而正常開啟，但更保險的做法是保持副檔名與實際格式一致，避免依賴「猜測」行為。

### 2. 搬動專案後 Reference／Payload／Sublayer 失效

如第 8 節所述，相對路徑是相對於**引用它的 Layer 檔案位置**。搬動了主檔但沒搬動被引用的資產資料夾，會導致解析失敗。

### 3. Asset Resolver 搜尋路徑沒設定好

如果專案改用搜尋路徑（search path）而非單純相對路徑，換一台機器或換一個環境時，搜尋路徑設定沒有對應調整，也會造成解析失敗。

### 4. Up Axis 不一致（Y-up／Z-up 搞混）

來源資料是 Y-up、但目標 Stage 設成 Z-up（或反過來）卻沒做對應軸轉換，會讓模型看起來「倒下」或「躺平」。本專案 converter 固定輸出 Z-up，若要接其他 Y-up 來源的資產，需要額外處理軸轉換。

### 5. 單位不一致（cm／mm／m 混用）

只改 `metersPerUnit` 中繼資料，不會自動換算已經寫入的座標數值；來源是公分、卻忘記乘上換算係數，模型會變成「巨大」或「極小」。

### 6. 忘記 `defaultPrim`

Stage 沒有正確的 `defaultPrim` 時，某些以 Reference／Payload 方式引入這個 Stage 的情境會找不到預期的根節點，導致引用位置不如預期。

### 7. Payload 未載入，畫面看起來「空的」

如第 10 節所述，Unloaded 的 Payload 不會顯示內容，但 Prim 位置仍存在。容易被誤判成「檔案壞了」或「轉換漏掉構件」，實際上只是還沒載入。

### 8. 跨平台的大小寫與路徑分隔字元問題

Windows 對路徑大小寫不敏感，但某些跨平台流程／版本控管系統可能敏感；資料夾與檔名大小寫不一致，在別的環境下可能造成解析失敗。

### 9. 把 USDZ 當成可直接編輯的工作檔

USDZ 是封裝格式，一般流程是「解包才能編輯，改完再重新封裝」，不建議把它當成日常持續編輯的主檔案。

### 10. 用文字編輯器打開 USDC 看到亂碼

USDC 是二進位格式，這是預期行為，不是檔案損毀；需要用 USD 相關工具（例如 `usdcat`、`pxr` API 或 Omniverse 內的檢視工具）才能以可讀方式檢查內容。

### 11. 循環引用（A 引用 B、B 又引用 A）

理論上應避免，一旦發生，合成階段可能出現無法解析或行為未定義的狀況；設計資產結構時應保持引用方向單一、避免環狀依賴。

### 12. 自訂 Attribute 命名空間造成的警告

像本專案使用的 `userProperties:*` 這種自訂命名空間屬性，如果搭配的工具沒有對應的 Schema／UI 支援，開啟時可能只顯示為「未知的 Custom Attribute」或在 Console 出現提示——這通常是正常現象，只是該工具沒有針對這個命名空間做特別呈現，資料本身仍完整存在於 Layer 中。

### 13. Layer 被 Mute 或 Sublayer 順序造成覆寫結果不同

某個 Sublayer 若被 Mute（靜音），其中的意見會暫時不參與 Composition；Sublayer 在清單中的順序也會改變強弱意見，導致「同一個 Prim Path」最後看到不同結果。

### 14. Reference 指向不存在的 Prim／非法 Prim Path

引用路徑寫錯、目標 Prim 被刪除，或 Prim 名稱含非法字元／清理後撞名，都可能讓 Reference 展開失敗或部分內容消失。

### 15. 外掛／Importer 不存在、貼圖找不到、權限不足

開啟非 USD 來源時若沒有對應 Importer／Connector，轉換不會發生；貼圖資產路徑失效、檔案權限不足或網路資產不可用，也會造成「開得了 Stage 但 Viewport 沒有預期畫面」。

### 16. 修改寫入錯誤的 Edit Target

畫面上看得到變更，但存檔後消失，常見原因是 Edit Target 指到 Session Layer 或其他非預期 Layer。另見：開啟成功但沒有可見幾何、只看到 Stage Tree 卻 Viewport 空白——通常要回頭查單位、軸向、Payload、Mute 與材質／顯示設定。

> **提示：** 遇到「畫面不對但沒有明確錯誤訊息」時，建議依序檢查：路徑解析 → 格式判斷 → 單位／軸向 → Payload 載入狀態 → Edit Target／儲存狀態。這五項幾乎涵蓋本節列出的大多數問題。

---

## 14. 重點摘要與延伸閱讀

### 重點摘要

- **OpenUSD ≠ Omniverse**：OpenUSD 是開放的場景描述規範／函式庫；Omniverse 是建立在其上的 NVIDIA 平台與應用生態（RTX、物理模擬、Kit、協作、數位孿生）。
- OpenUSD 是**組合系統（Composition）**，不只是模型檔案格式；Stage 是合成結果，Layer 是意見來源。
- OpenUSD **原生不含**完整 IFC／Revit BIM 語意；本專案透過 `userProperties:*` 自訂屬性命名空間搬運 BIM 資料，這是專案自訂的映射，不是官方標準。
- `.usda`／`.usdc`／`.usd`／`.usdz` 各有明確定位：文字可讀、二進位高效、通用不定型、封裝交付。
- OBJ、FBX、glTF、GLB、IFC、OpenUSD 各有原本設計目的，**沒有一種格式能完全取代其他格式**。
- Omniverse 讀檔是一條管線：路徑解析 → 格式判斷 → 讀 Layer → 疊 Sublayer → 展開 Reference → 檢查 Payload 載入規則 → 合成 → 渲染。
- Sublayer 偏「同世界疊層」、Reference 偏「掛入外部資產」、Payload 是「可延遲載入的 Reference」。
- Edit Target 決定你的修改實際寫進哪個 Layer；匿名 Layer（如 Session Layer）無法直接存檔。
- 本專案的檔案工作流：BIM JSON → 驗證 → `convert2usd` → USDA → `pxr` 檢查或 `my_company.my_usd_composer` 開啟。

### 格式選擇快速表

| 你現在的目的 | 建議格式 |
| ------------ | -------- |
| 學習 OpenUSD、對照著看語法 | USDA |
| 需要在 Git 上做 code review／diff | USDA |
| 幾何量大、要正式生產環境使用 | USDC（本專案尚未實作此輸出） |
| 要交付給行動裝置／AR 檢視或外部分享 | USDZ（本專案目前尚無此需求） |
| 不確定、只是通用交換 | `.usd`（但要清楚知道實際內部格式） |

### 讀檔檢查清單

開啟一份 USD 檔案卻不如預期時，依序確認：

- [ ] 路徑是否正確解析（相對路徑相對於哪個 Layer？）
- [ ] 副檔名與實際內部格式是否一致
- [ ] 單位（`metersPerUnit`）與座標數值是否已同步換算
- [ ] Up Axis（Y-up／Z-up）是否與來源資料一致
- [ ] 需要的 Payload 是否已經 Loaded
- [ ] Edit Target 是否指向你預期的 Layer
- [ ] 修改是否真的執行了 Save（而不是只停留在記憶體中的 Composed Stage）
- [ ] 自訂 Attribute（如 `userProperties:*`）是否只是缺少工具端顯示支援，而非資料遺失

### 延伸閱讀

USDA 完整語法教學（Prim、Attribute、Reference、Payload、Variant 怎麼寫）請見：[03_USDA-Format-Guide.zh_tw.md](./03_USDA-Format-Guide.zh_tw.md)。

---

*本筆記聚焦格式比較與讀檔流程的概念理解，作為銜接 USDA 語法細節（筆記三）與 Omniverse 啟動架構（筆記零）之間的橋樑。*
