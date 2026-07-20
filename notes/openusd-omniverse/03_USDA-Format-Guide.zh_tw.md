# 03_USDA-Format-Guide

本篇是 **USDA**（USD ASCII，OpenUSD 的純文字格式）語法參考手冊，聚焦「怎麼寫、怎麼讀 USDA」，並大量對照本專案 `convert2usd` 實際產出的柱、梁、樓板 USDA。OpenUSD 的完整歷史背景與 USDA／USDC／USD／USDZ 的格式比較，請見另一篇筆記，本篇不重複。

專案根目錄：

```text
202_Omniverse
```

雙語 HTML：[03_USDA-Format-Guide.html](./03_USDA-Format-Guide.html) · 英文版：[03_USDA-Format-Guide.en.md](./03_USDA-Format-Guide.en.md) ·
格式與載入專篇：[02_OpenUSD-Formats-and-Omniverse-Loading.zh_tw.md](./02_OpenUSD-Formats-and-Omniverse-Loading.zh_tw.md) · [02_OpenUSD-Formats-and-Omniverse-Loading.en.md](./02_OpenUSD-Formats-and-Omniverse-Loading.en.md) ·
相關概念入門：[01_openusd-omniverse-notes.zh_tw.md](./01_openusd-omniverse-notes.zh_tw.md)

---

## 目錄

1. [USDA 是什麼](#usda-1)
2. [USDA 整體架構](#usda-2)
3. [檔案格式宣告 `#usda 1.0`](#usda-3)
4. [Layer Metadata](#usda-4)
5. [Prim 基本語法](#usda-5)
6. [Attribute 與資料型別](#usda-6)
7. [Prim Metadata 與 Attribute Metadata](#usda-7)
8. [Transform](#usda-8)
9. [Cube 與矩形柱](#usda-9)
10. [Mesh](#usda-10)
11. [Primvar 與 displayColor](#usda-11)
12. [Relationship vs Attribute](#usda-12)
13. [String／Prim Path／Asset Path 比較](#usda-13)
14. [Sublayer](#usda-14)
15. [Reference](#usda-15)
16. [Payload](#usda-16)
17. [Inherit 與 Specialize](#usda-17)
18. [Variant Set](#usda-18)
19. [Time Samples](#usda-19)
20. [List Editing](#usda-20)
21. [BIM 自訂 Attribute](#usda-21)
22. [完整 BIM USDA 範例](#usda-22)
23. [USDA 閱讀順序](#usda-23)
24. [常見錯誤](#usda-24)
25. [驗證方法](#usda-25)
26. [結尾：快速參考](#usda-26)

---

<a id="usda-1"></a>

## 1. USDA 是什麼

**USDA**（USD ASCII）是 OpenUSD 的**純文字場景描述格式**。它和二進位的 **USDC**（Crate）用的是**完全相同的場景模型**：同一套 Stage／Layer／Prim／Property／Composition 規則，差別只在「怎麼把這些資料存成位元組」——USDA 存成人類可讀的文字，USDC 存成緊湊的二進位。

> **提示：** 把 USDA／USDC 想成同一份資料的兩種「存檔格式」，不是兩套不同的場景系統。用 `Usd.Stage.Open()` 開啟時，應用程式看到的 Prim／Attribute 行為完全一樣。

因為是文字檔，USDA 特別適合：

- 學習與除錯（直接用文字編輯器打開就能讀）
- 版本控制（Git diff 清楚）
- 手寫或程式產生小型場景（例如本專案 `convert2usd` 的輸出）

USDA／USDC／USD／USDZ 的完整比較、選型建議與歷史脈絡，請見 [02_OpenUSD-Formats-and-Omniverse-Loading.zh_tw.md](./02_OpenUSD-Formats-and-Omniverse-Loading.zh_tw.md)；本篇之後只談語法本身。

---

<a id="usda-2"></a>

## 2. USDA 整體架構

一份 USDA 檔案由上到下大致分三塊：

```text
#usda 1.0            ← 檔案格式宣告（必須是第一行）
( ... )               ← Layer Metadata（選填，方括號跟在檔案宣告後）
def Type "Name" { }  ← 一個或多個根層 Prim，可再巢狀子 Prim
```

最小可執行範例：

```usda
#usda 1.0
(
    defaultPrim = "World"
)

def Xform "World"
{
    def Sphere "Ball"
    {
    }
}
```

對應的場景樹：

```text
/World
/World/Ball
```

`World` 是一個 **Xform**（可承載變換的群組節點），`Ball` 是它的子 Prim，型別為 **Sphere**。路徑一律從根 `/` 開始，用 `/` 分隔父子層級——這和前一篇筆記提到的 Prim 命名空間是同一件事，本篇之後的每個範例都會用「USDA 原始碼 + 場景樹」的方式並排說明。

---

<a id="usda-3"></a>

## 3. 檔案格式宣告 `#usda 1.0`

```usda
#usda 1.0
```

規則：

- 必須是檔案的**第一行**，前面不能有空行或空白字元。
- `1.0` 是目前的 USDA cookie／版本號，實務上幾乎固定寫 `1.0`。
- 少了這一行，解析器無法辨識這是 USDA 檔，`Usd.Stage.Open()` 會直接失敗。

> **注意：** 這一行常被誤認為「只是註解」而被手動刪掉或搬到後面。它其實是格式辨識用的 magic cookie，位置與拼寫都不能錯。

---

<a id="usda-4"></a>

## 4. Layer Metadata

檔案宣告之後，可以用一組括號 `( ... )` 附上這個 **Layer** 的中繼資料。常見欄位：

```usda
#usda 1.0
(
    defaultPrim = "Building"
    metersPerUnit = 1
    upAxis = "Z"
    startTimeCode = 0
    endTimeCode = 100
    timeCodesPerSecond = 24
    subLayers = [
        @./architecture.usda@,
        @./structure.usda@
    ]
)
```

| 欄位 | 說明 |
| ---- | ---- |
| `defaultPrim` | Stage 被當作 Reference／Payload 引用時，預設代表的根層 Prim 名稱 |
| `metersPerUnit` | 1 個 Stage 單位等於多少公尺 |
| `upAxis` | 朝上軸，`"Y"` 或 `"Z"` |
| `startTimeCode` / `endTimeCode` | 動畫／時序資料的時間範圍 |
| `timeCodesPerSecond` | 每秒對應多少 time code（類似 FPS） |
| `subLayers` | 疊入的其他 Layer 清單，用 Asset Path 語法 `@...@` |

### BIM 單位注意事項

> **警告：** `metersPerUnit` 只是「告訴消費端 1 個單位代表多少公尺」的**宣告**，它**不會**回頭換算檔案裡已經寫好的座標與尺寸數字。單位換算永遠是「作者端先把數值換算好，再宣告對應的 `metersPerUnit`」，兩者必須一致。

以本專案的 `convert2usd` 為例：

- JSON 輸入單位固定是 **cm**（`SUPPORTED_INPUT_UNIT = "cm"`）。
- 轉換程式用常數 `CM_TO_M = 0.01` 把所有幾何數值（座標、寬、深、高）換算成**公尺**後才寫入 USDA。
- 同時宣告 `metersPerUnit = 1`，因為寫入的數值本身已經是「公尺」。

```usda
(
    defaultPrim = "Building"
    metersPerUnit = 1
    upAxis = "Z"
)
```

也就是說：`metersPerUnit = 1` 之所以正確，是因為程式**已經**把 cm 除以 100 換成公尺；如果只改這個欄位而沒有換算幾何數值，柱子就會變成原尺寸的 1/100 或 100 倍。

---

<a id="usda-5"></a>

## 5. Prim 基本語法

Prim 的宣告語法是：

```text
def <Type> "<Name>" ( <可選 metadata> )
{
    <properties 與子 Prim>
}
```

三種宣告關鍵字：

| 關鍵字 | 意義 |
| ------ | ---- |
| `def` | 定義一個具體的 Prim，並提出一份「意見」（會影響是否存在） |
| `over` | 對既有 Prim **覆寫**屬性，不會單獨讓 Prim 存在 |
| `class` | 定義抽象的 **Prim class**，僅供 `inherits` 使用，預設不會顯示為一般場景物件 |

常見型別（Type）：

```usda
def Xform "Column_01"
{
}

def Scope "Columns"
{
}

def Mesh "Floor"
{
}

def Cube "Geometry"
{
}
```

| 型別 | 用途 |
| ---- | ---- |
| `Xform` | 帶變換的群組節點，可承載子 Prim |
| `Scope` | 純命名空間分組，不帶變換、不帶幾何 |
| `Mesh` | 多邊形網格幾何 |
| `Cube` | 以邊長 `size` 定義的正方體幾何 |
| `Sphere` / `Cylinder` / `Cone` | 基本幾何 Primitive |
| `Material` | 材質定義（見第 12、22 節） |

`over` 範例（例如在另一個較強的 Layer 裡覆寫顏色，不重新定義幾何）：

```usda
over "Column_01"
{
    color3f[] primvars:displayColor = [(1, 0, 0)]
}
```

---

<a id="usda-6"></a>

## 6. Attribute 與資料型別

Attribute 的語法：

```text
<variability> <type> <name> = <value>
```

`variability` 通常省略（預設 `varying`，允許 time-sampled 值），需要明確標示「不隨時間變化」時才會寫 `uniform`：

```usda
double size = 1
float3 xformOp:scale = (0.6, 0.6, 3.0)
uniform token[] xformOpOrder = ["xformOp:scale"]
```

常見型別：

| 類別 | 型別 |
| ---- | ---- |
| 布林／整數 | `bool`、`int`、`uint`、`int64`、`uint64` |
| 浮點 | `half`、`float`、`double` |
| 文字 | `string`、`token`、`asset` |
| 向量 | `float3`、`double3`、`color3f`、`normal3f`、`point3f` |
| 矩陣／四元數 | `matrix4d`、`quatf` |
| 時間碼 | `timecode` |
| 陣列 | 任何型別加 `[]`，例如 `point3f[]`、`int[]` |

> **提示：** `token` 和 `string` 都存文字，但 `token` 會被 interned（同值共享），適合「枚舉值」用途，例如 `uniform token upAxis = "Z"`、`uniform token orientation = "rightHanded"`。任意自由文字（人名、備註）用 `string` 較合適。

---

<a id="usda-7"></a>

## 7. Prim Metadata 與 Attribute Metadata

**Prim metadata** 寫在 `def`／`over` 之後、大括號之前的 `( ... )` 內，描述這個 Prim 本身（而不是它的資料）：

```usda
def Mesh "Wall" (
    kind = "component"
    active = true
)
{
}
```

常見 Prim metadata：`kind`、`active`、`instanceable`、`hidden`、`apiSchemas`、`references`、`payload`、`variantSets`、`variants`、`inherits`、`specializes`。

**Attribute metadata** 寫在屬性宣告後面的 `( ... )` 內，描述這個屬性該怎麼被解讀：

```usda
color3f[] primvars:displayColor = [(0.8, 0.8, 0.8)] (
    interpolation = "constant"
)
```

常見 Attribute metadata：`interpolation`（Primvar 插值方式）、`custom`（是否為非 Schema 定義的自訂屬性）、`hidden`、`comment`。

> **注意：** Prim metadata 描述「這個物件是什麼／有什麼能力」；Attribute metadata 描述「這個數值怎麼被套用」。兩者都寫在括號裡，容易搞混，看括號出現在哪一行就能分辨。

---

<a id="usda-8"></a>

## 8. Transform

USD 的變換是用一串具名的 **xformOp** 屬性，加上一個決定套用順序的 `xformOpOrder`：

```usda
def Xform "Column_01"
{
    double3 xformOp:translate = (23.85, 0, 2.1)
    float xformOp:rotateZ = 0
    uniform token[] xformOpOrder = ["xformOp:translate", "xformOp:rotateZ"]
}
```

常見 xformOp：`xformOp:translate`、`xformOp:rotateX/Y/Z`、`xformOp:rotateXYZ`、`xformOp:scale`、`xformOp:transform`（單一 4×4 矩陣）。`xformOpOrder` 陣列的順序就是實際套用的順序，寫錯順序會得到不同結果（先旋轉再平移，和先平移再旋轉，通常不是同一個位置）。

**Local 與 World：**

```text
World transform = Parent world transform × Local transform
```

- 每個 Prim 上的 `xformOp*` 只描述**相對父節點**的 Local transform。
- 應用程式沿著父子鏈累乘，才得到 **World transform**。
- 移動父 Prim，所有子 Prim 會跟著移動——這是第 5 節 `Xform` 群組節點常被用來代表「安裝位置」的原因。

**`resetXformStack`（簡述）：**

```usda
uniform token[] xformOpOrder = ["!resetXformStack!", "xformOp:translate"]
```

在 `xformOpOrder` 裡加入 `!resetXformStack!`，會讓這個 Prim **忽略父節點累積下來的變換**，改以世界原點為基準重新開始疊加後面的 xformOp。這是進階用法，日常場景中很少需要，先知道它存在即可。

---

<a id="usda-9"></a>

## 9. Cube 與矩形柱（重要，容易算錯）

`UsdGeomCube` 是最容易在「單位換算」上出錯的型別，務必記住三個規則：

1. `UsdGeomCube` **永遠以原點為中心**：`size = 1` 代表這個正方體的每個軸從 `-0.5` 延伸到 `+0.5`。
2. `size` 屬性是**未縮放前的邊長**（三軸相同，正方體）。
3. 加上 `xformOp:scale = (sx, sy, sz)` 後，**最終每一軸的實際尺寸 = `size × 該軸的 scale`**。

也就是說，若固定用 `size = 1`（本專案的慣例），`scale` 三個分量就直接等於「公尺為單位的最終邊長」——**不是**邊長的一半，也不需要再除以 2。

> **警告：** 這是最容易犯錯的地方。想要一根 `0.6 × 0.6 × 3.0` 公尺的柱子，`scale` **必須是** `(0.6, 0.6, 3.0)`；如果誤寫成 `(0.3, 0.3, 1.5)`，實際做出來的是一根 `0.3 × 0.3 × 1.5` 公尺的柱子——只有目標尺寸的一半，不是「半徑」或任何其他合理換算。`size = 1` 的 Cube 沒有「半徑」的概念，`scale` 就是實際邊長本身。

| `size` | `scale` | 實際邊長 | 是否正確（目標 0.6×0.6×3.0） |
| -----: | ------- | -------- | ------------------------------ |
| 1 | `(0.3, 0.3, 1.5)` | 0.3 × 0.3 × 1.5 | ❌ 錯誤，只有目標的一半 |
| 1 | `(0.6, 0.6, 3.0)` | 0.6 × 0.6 × 3.0 | ✅ 正確 |

**高度置放：** 因為 Cube 以自身中心為原點，若柱子底部要落在 `Z = 0`、總高 3 公尺，父 `Xform` 的 `translate.z` 必須是**半高**，也就是 `1.5`（不是 `0` 也不是 `3`）：

```text
translate.z = (bottomZ + topZ) / 2 = (0 + 3) / 2 = 1.5
```

**修正後的完整柱子範例：**

```usda
def Xform "Column_Corrected"
{
    double3 xformOp:translate = (0, 0, 1.5)
    uniform token[] xformOpOrder = ["xformOp:translate"]

    def Cube "Geometry"
    {
        double size = 1
        float3 xformOp:scale = (0.6, 0.6, 3.0)
        uniform token[] xformOpOrder = ["xformOp:scale"]
    }
}
```

驗算：Cube 局部範圍 `[-0.5, 0.5]` 乘上 `scale` 後變成 X、Y 方向 `[-0.3, 0.3]`、Z 方向 `[-1.5, 1.5]`；父節點再平移 `+1.5`，Z 方向最終落在 `[0, 3]`——底部剛好在 `Z = 0`，總高 3 公尺，與目標一致。

這也正是本專案 `convert2usd`（`column_usd/converter.py`）的實際做法：`Cube` 一律 `size = 1`，寬／深／高換算成公尺後直接寫進 `xformOp:scale`，柱子中心高度 `(bottomZ + topZ) / 2` 寫進父 `Xform` 的 `xformOp:translate`。

---

<a id="usda-10"></a>

## 10. Mesh

`Mesh` 用「點 + 面」描述任意多邊形網格。最基本的必要屬性：

```usda
def Mesh "Floor"
{
    point3f[] points = [(-2, -2, 0), (2, -2, 0), (2, 2, 0), (-2, 2, 0)]
    int[] faceVertexCounts = [4]
    int[] faceVertexIndices = [0, 1, 2, 3]
    uniform token orientation = "rightHanded"
    uniform token subdivisionScheme = "none"
    float3[] extent = [(-2, -2, 0), (2, 2, 0)]
}
```

| 屬性 | 說明 |
| ---- | ---- |
| `points` | 所有頂點座標（局部空間） |
| `faceVertexCounts` | 每個面用幾個頂點（例如都是三角形就是全部 `3`） |
| `faceVertexIndices` | 依 `faceVertexCounts` 切段，指向 `points` 的索引 |
| `orientation` | `rightHanded` 或 `leftHanded`，決定法線方向如何從繞序推算 |
| `subdivisionScheme` | 平面／低面數幾何常設 `"none"`（不細分） |
| `extent` | 局部空間的邊界框，`[min, max]` 兩點 |

**拓樸規則（容易出錯的地方）：**

- `sum(faceVertexCounts)` 必須等於 `len(faceVertexIndices)`。
- `faceVertexIndices` 裡的每個數字都必須是合法的 `points` 索引（`0` 到 `len(points) - 1`）。
- 繞序（winding order）配合 `orientation` 決定法線朝向：`rightHanded` 時，逆時針（從法線指向的那一側看）繞序代表法線朝外。
- 三角形化的實心體（例如本專案樓板 Mesh）需要頂面、底面各自的三角形，加上側面的成對三角形把頂面與底面邊緣封起來，才會是封閉體。

> **提示：** 本專案的 `slab_converter.py` 會先把樓板多邊形用 ear-clipping 三角化，再各自產生「頂面」「底面（反向繞序）」「側面」三組三角形，拼出一個封閉的實心 Mesh。閱讀真實輸出時，先看 `points` 數量是否是 2D 邊界點數的兩倍（頂＋底），會比較快抓到結構。

---

<a id="usda-11"></a>

## 11. Primvar 與 displayColor

**Primvar**（primitive variable）是「附掛在幾何上、可依插值規則變化」的資料，最常見的是視覺化用的 `displayColor`：

```usda
def Cube "Geometry"
{
    double size = 1
    color3f[] primvars:displayColor = [(0.6, 0.6, 0.65)] (
        interpolation = "constant"
    )
}
```

`interpolation` 決定陣列裡的值要怎麼對應到幾何：

| 值 | 意義 |
| ---- | ---- |
| `constant` | 整個 Prim 共用同一個值 |
| `uniform` | 每個 face 一個值 |
| `varying` | 每個頂點一個值，線性插值 |
| `vertex` | 每個頂點一個值，依 subdivision 規則插值 |
| `faceVarying` | 每個面的每個角各自一個值 |

> **提示：** 只是想讓整顆柱子／整片樓板顯示成同一種顏色，`constant` + 單一元素陣列（如上例）最簡單也最常見。

---

<a id="usda-12"></a>

## 12. Relationship vs Attribute

| 概念 | 回答的問題 | 語法關鍵字 |
| ---- | ---------- | ---------- |
| Attribute | 這個物件自己的數值是什麼？ | 型別關鍵字（`double`、`string`…） |
| Relationship | 這個物件跟誰有關聯？ | `rel` |

Relationship 語法：

```usda
def Xform "Beam_01"
{
    rel material:binding = </Building/Materials/Concrete>
    rel userProperties:restsOn = </Building/Levels/Level_01/Columns/Column_01>
}
```

一個 Relationship 可以指向一個路徑，也可以指向一組路徑（陣列形式）：

```usda
rel userProperties:supportedBy = [
    </Building/Levels/Level_01/Columns/Column_01>,
    </Building/Levels/Level_01/Columns/Column_02>,
]
```

Relationship 的目標是 **Prim Path**（見下一節），寫在 `<...>` 裡；Attribute 的值則依型別而定，通常不用角括號。

---

<a id="usda-13"></a>

## 13. String／Prim Path／Asset Path 比較

USDA 裡三種常被混淆的「文字類」語法，各自用不同的括號標記：

| 語法 | 範例 | 意義 | 型別 |
| ---- | ---- | ---- | ---- |
| `"..."` | `"Column_01"` | 一般字串常值 | `string` 或 `token` 的值 |
| `<...>` | `</Building/Columns/Column_01>` | **Prim Path** 或 **Property Path** | `SdfPath`（用於 Relationship 目標、`inherits`、`specializes` 等） |
| `@...@` | `@./assets/ahu.usda@` | **Asset Path**，指向另一個檔案 | `asset`（用於 `references`、`payload`、`subLayers`） |

> **注意：** 三者不能互換。把檔案路徑寫成 `"./assets/ahu.usda"`（雙引號）而不是 `@./assets/ahu.usda@`，語法上可能仍會被當成一般字串，而不是被組合系統解讀為「要載入的資產」。

---

<a id="usda-14"></a>

## 14. Sublayer

**Sublayer** 把多個 Layer 疊進同一個 Layer stack，共享同一個命名空間，寫在 Layer metadata 的 `subLayers` 裡：

```usda
#usda 1.0
(
    subLayers = [
        @./architecture.usda@,
        @./structure.usda@,
        @./operations.usda@
    ]
)
```

- 陣列**越前面**的 Layer，意見**越強**（更可能勝出）。
- 越後面的 Layer 意見較弱，只有在沒有更強覆寫時才會顯現。
- 適合「同一場景、不同專業或不同生命週期資料」分層維護（例如建築、結構、機電、營運各自一份檔案）。

---

<a id="usda-15"></a>

## 15. Reference

**Reference** 把外部資產（或另一個 Prim）引入目前的命名空間，寫在 Prim metadata 裡：

```usda
def Xform "AHU_01" (
    prepend references = @./assets/ahu.usda@
)
{
}
```

也可以引用某個檔案裡的特定 Prim，而不是整個 defaultPrim：

```usda
def Xform "AHU_01" (
    prepend references = @./assets/library.usda@</Equipment/AHU_Standard>
)
{
}
```

Reference 通常會**立即合成**，適合「單一真相來源」的可重用資產（設備、家具、標準構件）。

> **注意：** 本專案 `convert2usd` 目前**尚未**產生任何 `references`；柱／梁／樓板皆以獨立幾何直接寫入 USDA。以上為學習 USDA 語法用的示範，不代表目前轉換工具的實際輸出。

---

<a id="usda-16"></a>

## 16. Payload

**Payload** 語法與 Reference 幾乎一樣，差別在關鍵字與**是否延遲載入**：

```usda
def Xform "ProductionLine_A" (
    prepend payload = @./assets/robot_line.usda@
)
{
}
```

- Payload 內容預設**可以不載入**，開啟 Stage 時只看到掛好的 Prim 位置，內部細節要另外 `Load()`。
- 適合大型、非必要立即載入的內容（整條產線、重型資產）。
- 在 Python 中用 `stage.Load(path)` / `stage.Unload(path)` 控制。

> **注意：** 同 Reference，目前 `convert2usd` **沒有**產生任何 `payload`；此處純粹作為 USDA 語法教學。

---

<a id="usda-17"></a>

## 17. Inherit 與 Specialize（進階，概念性介紹）

這兩者都是「共享一份基礎定義，再各自加東西」的組合機制，比 Reference 更偏向「同資料庫內的模板」，屬於進階主題，這裡只建立概念。

**`class` + `inherits`：**

```usda
class "ColumnBase"
{
    custom string userProperties:revitCategory = "StructuralColumn"
    double3 xformOp:translate = (0, 0, 0)
    uniform token[] xformOpOrder = ["xformOp:translate"]
}

def Xform "Column_01" (
    inherits = </ColumnBase>
)
{
}
```

`Column_01` 會繼承 `ColumnBase` 目前和**未來**新增的屬性（`inherits` 是活的連結，改基礎類別會影響所有繼承者）。

**`specializes`：**

```usda
def Xform "Column_01_Special" (
    specializes = </ColumnBase>
)
{
    custom double userProperties:widthCm = 80
}
```

`specializes` 語意上接近「這是基礎類型的一個特化版本」，強度規則與 `inherits` 不同（`specializes` 通常更弱，容易被其他更強的 Composition arc 覆寫）。實務上先記住：`inherits`／`specializes` 都是「共享並隨基礎變動」的機制，跟 Reference「引入一份獨立資產」的語意不同即可，強度細節留給之後深入 Composition 時再學。

---

<a id="usda-18"></a>

## 18. Variant Set

**Variant Set** 儲存一組互斥方案，用 `variantSet` 區塊定義內容，用 `variants` metadata 選擇目前生效的方案：

```usda
def Xform "AHU_01" (
    variants = {
        string capacity = "standard"
    }
    prepend variantSets = "capacity"
)
{
    variantSet "capacity" = {
        "standard" {
            custom double userProperties:airFlow = 8500
        }
        "high" {
            custom double userProperties:airFlow = 12000
        }
    }
}
```

- `prepend variantSets = "capacity"` 宣告這個 Prim 有一個名叫 `capacity` 的 Variant Set。
- `variantSet "capacity" = { "標籤" { ... } ... }` 定義每個選項底下要疊加什麼內容。
- `variants = { string capacity = "standard" }` 是目前選中的方案。

**BIM 情境範例：** 柱子斷面規格選項（例如標準／加強斷面）：

```usda
def Xform "Column_02" (
    variants = {
        string section = "standard"
    }
    prepend variantSets = "section"
)
{
    double3 xformOp:translate = (5, 0, 1.5)
    uniform token[] xformOpOrder = ["xformOp:translate"]

    variantSet "section" = {
        "standard" {
            def Cube "Geometry"
            {
                double size = 1
                float3 xformOp:scale = (0.6, 0.6, 3.0)
                uniform token[] xformOpOrder = ["xformOp:scale"]
            }
        }
        "reinforced" {
            def Cube "Geometry"
            {
                double size = 1
                float3 xformOp:scale = (0.8, 0.8, 3.0)
                uniform token[] xformOpOrder = ["xformOp:scale"]
            }
        }
    }
}
```

> **提示：** Variant Set 一次只能選一個方案，且可以同時替換屬性、幾何、甚至整個子階層——很適合表達「同一個柱位，兩種斷面設計互斥選一」這類 BIM 設計選項。

---

<a id="usda-19"></a>

## 19. Time Samples

Attribute 除了單一預設值，也可以有**隨時間變化**的一系列數值，用 `.timeSamples` 語法：

```usda
def Xform "Sensor_01"
{
    custom double userProperties:temperature.timeSamples = {
        0: 20.5,
        24: 21.0,
        48: 23.5,
    }
}
```

- 左邊的整數是 time code（配合 Layer metadata 的 `timeCodesPerSecond` 換算成秒）。
- 右邊是該時間點的值。
- 沒有精確落在取樣點上的時間，會依插值規則（通常線性）計算。

> **提示：** 這對數位孿生特別實用：同一個 `temperature` 或 `installationStatus` 屬性可以重播歷史狀態，而不必為每個時間點另外建立 Prim。

---

<a id="usda-20"></a>

## 20. List Editing（prepend／append／delete／reorder／explicit）

`references`、`payload`、`variantSets`、`apiSchemas`、`subLayers` 這類「清單型」欄位，在 USD 裡是用 **ListOp（list-editing operation）** 合成的，**不是**單純把值插進這一層的陣列。

```usda
def Xform "Foo" (
    prepend apiSchemas = ["CollectionAPI"]
    prepend references = @./a.usda@
    append references = @./b.usda@
    delete references = @./old.usda@
    reorder references = [@./b.usda@, @./a.usda@]
)
{
}
```

| 操作 | 意義 |
| ---- | ---- |
| `prepend` | 把值加到**合成後清單的最前面**（相對於更弱層的既有值） |
| `append` | 把值加到**合成後清單的最後面** |
| `delete` | 從合成後的清單中移除指定值 |
| `reorder` | 重新排列合成後清單裡既有的項目順序 |
| 直接 `=`（explicit） | **整份取代**，之後不再與更弱層的清單合成 |

> **警告：** `prepend`／`append` 是對「跨所有 Layer 合成後的清單」做加減，不是「把值塞進這個檔案自己的陣列」這麼簡單。同一欄位可以在不同強度的 Layer 分別 `prepend`／`append`／`delete`，最終結果由 Composition 規則決定順序，不能只看單一檔案裡寫的那幾行就以為是最終清單。若某一層用了 explicit `=`，會直接蓋掉所有更弱層對同一欄位的清單編輯操作。

---

<a id="usda-21"></a>

## 21. BIM 自訂 Attribute

OpenUSD 本身不知道什麼是「梁」「柱」「Revit Category」——這些都要靠**自訂 Attribute**（`custom`）表達。常見的教學型命名慣例，會用一個前綴當作命名空間：

```usda
custom string bim:category = "Structural Columns"
custom string bim:family = "Rectangular Concrete Column"
custom string bim:type = "600x600"
custom string bim:level = "1F"
custom string bim:elementId = "12345"
custom string revit:category = "StructuralColumn"
custom int64 revit:elementId = 123456
custom string source:file = "1F_building-columns.json"
custom string source:system = "CadToBuilding"
```

以上 `bim:`／`revit:`／`source:` 只是**示範命名慣例**，適合小型 PoC 與教學筆記。OpenUSD 不會特別檢查或理解這些前綴，也不會自動具備完整 BIM 語意。

### 本專案實際使用的命名空間：`userProperties:`

`convert2usd` 實際輸出使用的是 `userProperties:` 前綴，這是 USD 社群慣用、給「非正式 Schema 自訂屬性」的命名空間。以柱子轉換為例（節錄自 `column_usd/converter.py` 實際寫入的屬性）：

```usda
custom string userProperties:sourceId = "COLUMN-0001"
custom string userProperties:columnMark = "C26"
custom string userProperties:sourceHandle = "544AD"
custom string userProperties:sourceLayer = "COLUMN4"
custom string userProperties:sourceEntityType = "Polyline2d"
custom string userProperties:baseLevel = "1F"
custom string userProperties:topLevel = "2F"
custom string userProperties:revitCategory = "StructuralColumn"
custom string userProperties:comments = "C26(120x100)"
custom string userProperties:sourceUnit = "cm"
custom double userProperties:widthCm = 120
custom double userProperties:depthCm = 100
custom double userProperties:baseOffsetCm = 0
custom double userProperties:topOffsetCm = 0
custom double userProperties:bottomZCm = 30
custom double userProperties:topZCm = 390
custom double userProperties:effectiveHeightCm = 360
custom string userProperties:heightSource = "nextFloor"
custom double userProperties:rotationDegree = 0
```

觀察重點：

- 幾何用的長度（`xformOp:translate`、`xformOp:scale`）一律是**公尺**；而 `*Cm` 結尾的自訂屬性（`widthCm`、`bottomZCm`……）刻意保留**來源的公分數值**，方便回頭核對來源資料，兩者並存不衝突。
- `sourceId`、`sourceHandle`、`sourceLayer` 之類屬性，讓每個 Prim 都能追溯回原始 CAD／Revit 資料，這對除錯與資料稽核很重要。

> **警告：** 自訂 Attribute（`custom`）不等於正式 **Schema**。OpenUSD 核心、通用檢視器（例如泛用的 Hydra viewport）看到 `userProperties:revitCategory = "StructuralColumn"` 時，只會把它當成一個普通的字串屬性——它**不會**自動觸發任何「這是結構柱」的邏輯、碰撞設定或渲染規則。要讓工具真正「理解」BIM 語意，得靠正式的 Typed Schema／API Schema（例如 `UsdPhysics.CollisionAPI`），或是消費端程式自己讀 `userProperties:*` 並據此做事。目前 `convert2usd` 停留在「寫入可稽核的自訂屬性」階段，尚未綁定任何正式 Schema。

---

<a id="usda-22"></a>

## 22. 完整 BIM USDA 範例

下面把前面各節串成一個完整、語法正確的 BIM 場景，包含 `Building`／`Level_01`／柱／梁／材質／變換／Relationship／自訂屬性／`displayColor`。

> **注意：** 材質綁定（`Material`／`rel material:binding`）目前是**教學範例**，用來示範 USDA 語法；本專案 `convert2usd` 目前尚未實際產生材質或 Relationship。實際輸出請以第 21 節列出的柱子片段為準。

```usda
#usda 1.0
(
    defaultPrim = "Building"
    metersPerUnit = 1
    upAxis = "Z"
)

def Xform "Building"
{
    def Scope "Materials"
    {
        def Material "Concrete"
        {
            color3f inputs:diffuseColor = (0.7, 0.7, 0.7)
        }
    }

    def Scope "Levels"
    {
        def Xform "Level_01"
        {
            custom string userProperties:levelName = "1F"

            def Scope "Columns"
            {
                def Xform "Column_01"
                {
                    custom string userProperties:sourceId = "COLUMN-0001"
                    custom string userProperties:revitCategory = "StructuralColumn"
                    custom double userProperties:widthCm = 60
                    custom double userProperties:depthCm = 60
                    custom double userProperties:bottomZCm = 0
                    custom double userProperties:topZCm = 300
                    rel material:binding = </Building/Materials/Concrete>
                    double3 xformOp:translate = (0, 0, 1.5)
                    uniform token[] xformOpOrder = ["xformOp:translate"]

                    def Cube "Geometry"
                    {
                        double size = 1
                        color3f[] primvars:displayColor = [(0.6, 0.6, 0.65)] (
                            interpolation = "constant"
                        )
                        float3 xformOp:scale = (0.6, 0.6, 3.0)
                        uniform token[] xformOpOrder = ["xformOp:scale"]
                    }
                }
            }

            def Scope "Beams"
            {
                def Xform "Beam_01"
                {
                    custom string userProperties:sourceId = "BEAM-0001"
                    custom string userProperties:revitCategory = "StructuralFraming"
                    custom double userProperties:widthCm = 30
                    custom double userProperties:depthCm = 50
                    rel material:binding = </Building/Materials/Concrete>
                    rel userProperties:restsOn = </Building/Levels/Level_01/Columns/Column_01>
                    double3 xformOp:translate = (3, 0, 3.25)
                    float xformOp:rotateZ = 0
                    uniform token[] xformOpOrder = ["xformOp:translate", "xformOp:rotateZ"]

                    def Cube "Geometry"
                    {
                        double size = 1
                        color3f[] primvars:displayColor = [(0.6, 0.6, 0.65)] (
                            interpolation = "constant"
                        )
                        float3 xformOp:scale = (3.0, 0.3, 0.5)
                        uniform token[] xformOpOrder = ["xformOp:scale"]
                    }
                }
            }
        }
    }
}
```

**場景樹：**

```text
/Building
/Building/Materials
/Building/Materials/Concrete
/Building/Levels
/Building/Levels/Level_01
/Building/Levels/Level_01/Columns
/Building/Levels/Level_01/Columns/Column_01
/Building/Levels/Level_01/Columns/Column_01/Geometry
/Building/Levels/Level_01/Beams
/Building/Levels/Level_01/Beams/Beam_01
/Building/Levels/Level_01/Beams/Beam_01/Geometry
```

**逐段說明：**

| 區塊 | 說明 |
| ---- | ---- |
| Layer metadata | `defaultPrim = "Building"`、公尺單位、Z-up |
| `Materials/Concrete` | 一個最簡化的 `Material`，供柱、梁綁定 |
| `Levels/Level_01` | 樓層群組，自訂屬性記錄樓層名稱 |
| `Columns/Column_01` | `Xform` 承載變換與自訂屬性；子 `Cube` 承載幾何（`size=1` + `scale`，見第 9 節） |
| `Column_01` 的 `translate.z = 1.5` | 依第 9 節公式，讓 3 公尺高柱子底部落在 `Z = 0` |
| `Beams/Beam_01` | 同樣 `Xform` + 子 `Cube` 結構；`rotateZ` 預留旋轉需求；`rel userProperties:restsOn` 示範 Relationship 指回柱子 |
| `rel material:binding` | 柱、梁都綁同一個 `Concrete` 材質（Relationship，不是 Attribute） |
| `primvars:displayColor` | 每個 `Cube` 各自宣告顯示色，`constant` 插值 |

---

<a id="usda-23"></a>

## 23. USDA 閱讀順序（建議 12 步）

拿到一份不熟悉的 USDA 檔案時，建議依下列順序讀，而不是從頭逐行硬看：

1. 確認第一行是 `#usda 1.0`。
2. 讀 Layer metadata 括號：`defaultPrim`、`metersPerUnit`、`upAxis`。
3. 檢查是否有 `subLayers`，記下疊層順序（越前面越強）。
4. 找到 `defaultPrim` 指向的根層 Prim，從那裡開始。
5. 看每個 Prim 的宣告關鍵字與型別：`def`／`over`／`class`，`Xform`／`Mesh`／`Cube`…
6. 看 Prim metadata：`kind`、`active`、`references`、`payload`、`variantSets`。
7. 看變換屬性：`xformOp:*` 有哪些，`xformOpOrder` 的實際順序。
8. 看幾何相關屬性：`Cube` 的 `size`／`scale`，或 `Mesh` 的 `points`／`faceVertexCounts`／`faceVertexIndices`。
9. 看 Primvar：`primvars:displayColor` 等視覺化資料及其 `interpolation`。
10. 看自訂屬性：`custom` 開頭、或 `userProperties:*`／專案自訂命名空間。
11. 看 Relationship：`rel` 開頭的欄位，指向哪些路徑。
12. 對每個子 Prim 重複步驟 5–11，直到走完整棵樹。

---

<a id="usda-24"></a>

## 24. 常見錯誤

- 忘記把 `#usda 1.0` 放在檔案最開頭，或前面多了空行／空白。
- `defaultPrim` 指到不存在、或不是根層的 Prim 名稱。
- 只改了 `metersPerUnit`，卻沒有同步換算幾何數值本身（見第 4 節警告）。
- `Cube` 的 `scale` 誤填成目標尺寸的一半（例如把 `0.6` 誤寫成 `0.3`，見第 9 節）。
- 忘記寫 `xformOpOrder`，或裡面的順序和實際要的變換順序不一致。
- `Mesh` 的 `faceVertexCounts` 總和跟 `faceVertexIndices` 長度不一致，或索引超出 `points` 範圍。
- 大括號 `{}`、小括號 `()`、中括號 `[]` 沒有配對，通常會讓整份檔案解析失敗。
- 把 `prepend`／`append` 當成「插入這個檔案自己的陣列」，忽略了它其實是跨 Layer 的 ListOp 合成語意（見第 20 節）。
- `token` 與 `string` 混用不一致：枚舉值（方向、插值方式等）建議一律用 `token`。
- `references`／`payload`／`subLayers` 忘記用 `@...@` 包住檔案路徑，寫成一般 `"..."` 字串。
- Relationship 或 `inherits`／`specializes` 的目標忘記用 `<...>` 包住 Prim Path，或路徑沒有以 `/` 開頭。
- 把自訂屬性當成正式 Schema 用，誤以為隨便寫 `bim:xxx` 或 `revit:xxx`，其他工具就會自動理解其語意（見第 21 節警告）。
- Variant 選擇（`variants = { string setName = "..." }`）裡的字串打錯字，實際上悄悄 fallback 到該 Variant Set 的預設選項，卻沒有任何錯誤訊息。
- Time Samples 的 key 打成字串而不是數字（time code 必須是數值）。

---

<a id="usda-25"></a>

## 25. 驗證方法

寫完或修改 USDA 後，最基本的驗證是用 `pxr` 開啟一次，確認語法正確、Prim 都在：

```python
from pxr import Usd

stage = Usd.Stage.Open("example.usda")
if stage is None:
    raise RuntimeError("Stage failed to open; check syntax errors.")

for prim in stage.Traverse():
    print(prim.GetPath(), prim.GetTypeName())
```

`Usd.Stage.Open()` 回傳 `None`（或丟例外，視版本而定）幾乎都代表語法有誤——最常見就是括號不對稱、`#usda 1.0` 位置錯誤、或引用了不存在的檔案／Prim。

進一步檢查特定屬性是否寫對，可以直接查詢：

```python
prim = stage.GetPrimAtPath("/Building/Levels/Level_01/Columns/Column_01")
if not prim.IsValid():
    raise RuntimeError("Column_01 not found in the composed Stage.")

geometry = stage.GetPrimAtPath(f"{prim.GetPath()}/Geometry")
scale_attr = geometry.GetAttribute("xformOp:scale")
print("scale:", scale_attr.Get())
```

本專案 `convert2usd` 的每個轉換函式（`convert_columns`、`convert_slabs`……）在存檔後都會**重新開啟一次**輸出的 Stage，逐一核對預期的 Prim 與屬性是否存在，核對數量不對就視為轉換失敗——這是同一套「寫完就重新開啟驗證」原則的實際應用，值得在手寫 USDA 時參考。

---

<a id="usda-26"></a>

## 26. 結尾：快速參考

### 語法速查

| 語法 | 用途 |
| ---- | ---- |
| `#usda 1.0` | 檔案格式宣告，必須是第一行 |
| `( ... )` 緊接檔案宣告後 | Layer metadata |
| `def Type "Name" { }` | 定義 Prim |
| `over "Name" { }` | 覆寫既有 Prim |
| `class "Name" { }` | 定義抽象基礎類別 |
| `( ... )` 緊接 `def`／屬性後 | Prim metadata／Attribute metadata |
| `custom <type> <name> = <value>` | 自訂（非 Schema）屬性 |
| `rel <name> = <path>` | Relationship |
| `<name>.timeSamples = { code: value, ... }` | 時序資料 |
| `variantSet "name" = { "label" { ... } }` | 定義 Variant Set 內容 |
| `prepend` / `append` / `delete` / `reorder` | ListOp 清單編輯 |

### 型別速查

| 型別 | 範例 |
| ---- | ---- |
| `bool` / `int` / `double` | `bool active = true` |
| `string` | `string comments = "C26(120x100)"` |
| `token` | `uniform token upAxis = "Z"` |
| `asset` | `asset path = @./a.usda@` |
| `double3` / `float3` | `double3 xformOp:translate = (0, 0, 1.5)` |
| `color3f[]` | `color3f[] primvars:displayColor = [(0.6, 0.6, 0.65)]` |
| `int[]` | `int[] faceVertexCounts = [3, 3, 3]` |

### 符號速查

| 符號 | 用途 |
| ---- | ---- |
| `"..."` | 一般字串常值 |
| `<...>` | Prim Path／Property Path（Relationship、`inherits`、`specializes` 目標） |
| `@...@` | Asset Path（`references`、`payload`、`subLayers`） |
| `( ... )` | Metadata 區塊（Layer／Prim／Attribute 皆可） |
| `{ ... }` | Prim 的屬性與子 Prim 主體 |
| `[ ... ]` | 陣列值或清單 |

### 驗證檢查清單

- [ ] 第一行是 `#usda 1.0`，前面沒有空行。
- [ ] `defaultPrim` 指向真實存在的根層 Prim。
- [ ] 所有大／小／中括號配對正確。
- [ ] `metersPerUnit` 與實際幾何數值的單位一致。
- [ ] `Cube` 的 `scale` 就是最終邊長（`size = 1` 時），不是邊長的一半。
- [ ] 每個有變換的 Prim 都有對應且順序正確的 `xformOpOrder`。
- [ ] `Mesh` 的 `faceVertexCounts`／`faceVertexIndices`／`points` 三者互相對得上。
- [ ] Asset Path 用 `@...@`，Prim Path 用 `<...>`，一般文字用 `"..."`。
- [ ] 用 `Usd.Stage.Open()` 實際開啟一次，`Traverse()` 檢查 Prim 都在。

更完整的 USDA／USDC／USD／USDZ 格式比較與 Omniverse 載入行為，請回到 [02_OpenUSD-Formats-and-Omniverse-Loading.zh_tw.md](./02_OpenUSD-Formats-and-Omniverse-Loading.zh_tw.md) 繼續閱讀。
