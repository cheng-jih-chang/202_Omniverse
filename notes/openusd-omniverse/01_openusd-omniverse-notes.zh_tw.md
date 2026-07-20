# 01_openusd-omniverse-notes

寫給 BIM／建築軟體工程師的 OpenUSD 與 NVIDIA Omniverse 核心概念入門。官方術語保留英文；概念以繁體中文說明。BIM 類比有助理解，但不是一對一等同。

專案根目錄：

```text
202_Omniverse
```

雙語 HTML：[01_openusd-omniverse-notes.html](./01_openusd-omniverse-notes.html) · 英文版：[01_openusd-omniverse-notes.en.md](./01_openusd-omniverse-notes.en.md)

---

## 1. OpenUSD 概觀

### 什麼是 OpenUSD？

**OpenUSD**（Universal Scene Description）是一套由 Pixar 開源、並被產業廣泛採納的**場景描述框架**。它不只定義幾何該如何存檔，更定義場景如何被**組合、覆寫、重用、延遲載入與跨應用互通**。

對習慣 BIM 工作流的工程師來說，更貼切的起點是：把 OpenUSD 想成「可程式化、可分層、可重用的專案世界描述」，而不是另一個匯出匯入的模型容器。你關心的不只是網格長什麼樣子，還包括誰可以覆寫什麼、哪個專業負責哪一層，以及營運狀態如何疊在設計資料之上。

若只把 OpenUSD 想成「另一種 `.fbx`／`.obj`」，會低估它的核心價值。OpenUSD 比較像：

- 場景的**組合引擎**（composition）
- 大型場景的**分層協作**系統
- 資產重用與變體管理機制
- 模擬、數位孿生與跨軟體交換的共同語意層

### 為什麼不只是檔案格式？

單一 3D 檔案通常回答：「這個模型長什麼樣子？」
OpenUSD 還回答：

- 多個專業（建築、結構、機電、營運）如何**疊加意見**？
- 同一設備如何在不同專案中**重用**？
- 大型工廠如何只載入目前需要的區域？
- 設計方案、LOD、材質選項如何在同一資產內切換？
- 幾何、材質、物理、感測關係如何在同一 Stage 中共存？

換句話說，檔案格式關心「如何序列化一坨資料」；OpenUSD 更關心「多份意見如何組成一個一致世界」。這也是它能支撐影視鏡頭組裝、工廠數位孿生與跨軟體協作的原因：場景不是一次性烘焙成品，而是可持續編輯、覆寫與重組成的活結構。

### Omniverse 如何使用 OpenUSD？

**NVIDIA Omniverse** 以 OpenUSD 作為核心場景語意與協作基礎。應用、Extension、模擬器與連線工具可以讀寫同一套 USD 資料，在 Kit 環境中組成可即時預覽、協作與模擬的世界。對 BIM 與數位孿生而言，這意味著：Revit／IFC／工廠模型可進入同一 Stage，再疊加營運、感測與物理層。

實務上可把 Omniverse 理解成「圍繞 OpenUSD Stage 運轉的工具生態」。不同角色不必共用同一個專屬軟體檔案格式，也能在共同語意上協作：建築師關心空間與外觀，機電工程師關心設備與系統，模擬工程師關心碰撞與剛體，營運人員關心即時狀態。這些意見可以落在不同 Layer，再被組合成同一個可觀察的世界。

### 對 BIM、工廠、機器人、模擬與數位孿生的價值

| 領域 | OpenUSD 帶來的價值 |
| ---- | ------------------ |
| BIM | 分專業 Layer、設備重用、參數化屬性、座標與單位統一 |
| 工廠 | 大型場景分層、Payload 延遲載入、重複設備 Instancing |
| 機器人 | 設備資產 Reference、路徑與關係、物理碰撞 |
| 模擬 | Collision／Rigid Body、材質與重力語意 |
| 數位孿生 | 營運屬性、感測關係、即時狀態覆寫與跨系統互通 |

這些領域表面不同，底層需求卻高度重疊：都需要可信的空間結構、可查詢的工程屬性、可擴充的關聯，以及多人多工具同時貢獻資料的能力。OpenUSD 提供的不是單一產業專用格式，而是可被建築、製造、機器人與模擬共同理解的場景語意。對正在從 Revit 走向數位孿生的團隊，這表示你不必先放棄 BIM 知識，而是要把「專案、連結、族、參數、選項」重新映射到 Stage、Layer、Prim、Attribute、Variant 等概念上。

### 組合後的 Stage 與「單一匯入模型」的差異

匯入一個完整模型，通常得到一份靜態、難以分層協作的場景。
**組合後的 Stage** 則是由 Root Layer、Sublayer、Reference、Payload、Variant、Session-layer override 等機制即時合成的結果。應用程式「看見」的是合成世界，而不是單一檔案的原始文字。

這差異會直接影響工作方式。若你只會「匯出一整包再匯入」，每次變更都像重做一次交付包；若改以 Stage 組合思維，建築更新可只替換 architecture 層，設備庫更新可只替換 Reference 來源，營運狀態可持續寫入 operations 層。數位孿生要能長期活著，靠的就是這種可局部更新的組合能力，而不是反覆覆蓋巨型單體檔。

### 心智模型（務必記住）

```text
Stage = 組合完成的世界
Layer = 儲存場景意見的資料層
Prim = 場景樹中的物件
Property = Prim 擁有的資料
Attribute = 有型別的數值
Relationship = Prim 與其他物件的連結
```

> **重點：** Stage 是「結果」；Layer 是「意見來源」；Prim／Property 是「世界裡有什麼」。學會這三層，後續 Composition 才會有感覺。

---

## 2. 場景結構

### Stage

**Stage** 是應用程式所見的**組合完成場景**。它可能由下列來源組裝：

- Root Layer
- Sublayers
- References
- Payloads
- Variants
- Session-layer overrides

**BIM 類比：** 想像一個主 Revit Project，連結了建築、結構、機電模型，再加上本地覆寫與設計選項。你在畫面中看到的是「合成後的專案世界」，而不是單一 `.rvt` 檔的原始內容。OpenUSD 的 Stage 扮演類似角色，但組合規則更明確、可程式化、可跨應用共用。

學習時請刻意分開兩件事：檔案裡「寫了什麼意見」，以及 Stage「最後組成什麼結果」。初學者常把兩者混為一談，之後面對 Reference、Payload、Variant 時就容易卡住。看見畫面中的工廠，先問：這個結果來自哪些 Layer？哪些是引用進來的資產？哪些是本機覆寫？

### Prim

**Prim**（primitive）是場景樹中的節點／物件。每個 Prim 有路徑（path），形成父子層級與命名空間（namespace）。

常見類型概念：

| 類型 | 說明 | 例子 |
| ---- | ---- | ---- |
| Typed Prim | 具有明確類型（Schema） | Mesh、Xform、Camera |
| Grouping Prim | 主要用於組織層級 | `/Factory/Building` |
| Geometry Prim | 承載幾何 | Mesh、Cube、Sphere |

範例階層：

```text
/Factory
/Factory/Building
/Factory/Building/Floor_01
/Factory/Building/Floor_01/AHU_01
```

**BIM 類比：** Prim 路徑像專案瀏覽器中的層級；`AHU_01` 像某個 Family Instance，其父節點則像樓層或系統群組。

良好的命名空間習慣會大幅降低後期協作成本。建議以穩定、可預期的階層組織工廠、建築、樓層、系統與設備，避免把所有物件平鋪在根節點。路徑不只是顯示名稱，更是 Relationship 目標、查詢條件與自動化腳本的定位依據。

### Property

**Property** 是 Prim 上「資料」的總稱，包含兩大類：

1. **Attribute**：有型別的數值
2. **Relationship**：指向其他路徑的連結

初學時可用一句話區分：Attribute 描述「這個物件自身的狀態」，Relationship 描述「這個物件與誰有關」。BIM 裡的參數多半對應前者；系統服務、材料指定、感測對象多半對應後者。兩者都屬於 Property，但回答的問題完全不同。

### Attribute

**Attribute** 儲存具型別的值，可有：

- Default values（預設值）
- Time-sampled values（時間取樣值，用於動畫／時序狀態）

常見型別包括：`string`、`bool`、`float`、vector、matrix、以及陣列。

BIM 導向範例：

```text
equipmentId
manufacturer
airFlow
temperature
installationStatus
```

> **重點：** 把 BIM 參數優先想成 typed Attribute，而不是任意註解文字。型別清楚，查詢、驗證與模擬才穩定。

時間取樣（time sample）對數位孿生特別有用：同一個 `temperature` 或 `installationStatus` 可以隨時間變化，用來重播歷史狀態或驅動動畫式檢視。即便你暫時只用預設值，也建議先把屬性型別設計正確，之後再擴充時序資料會比較順。

### Relationship

**Relationship** 指向其他 Prim 或 Property 的路徑，表達「關聯」而非「數值」。

範例：

```text
AHU serves Zone_A
Mesh uses Steel material
Sensor monitors Pump_01
Robot belongs to ProductionLine_A
```

在數位孿生裡，Relationship 常常比單一數值更關鍵：設備服務哪些區域、感測器監看哪台泵、機器人屬於哪條產線，這些都決定儀表板與自動化邏輯如何串起來。數值告訴你「多少」，關係告訴你「連到誰」。

| Concept      | Main question                          |
| ------------ | -------------------------------------- |
| Attribute    | What value does this object have?      |
| Relationship | Which other object is it connected to? |

---

## 3. 場景組合（Composition）

Composition 是 OpenUSD 的核心能力：多份資料對同一場景提出「意見」（opinion），再依規則合成最終結果。

### Layer

**Layer** 是儲存與編輯單位，常對應 `.usd`／`.usda`／`.usdc` 檔。多個 Layer 可對**同一個 Prim** 提供意見。

範例：

```text
architecture.usdc
structure.usdc
mep.usdc
operations.usda
simulation.usda
```

**BIM 類比：** 各專業模型與營運／模擬資料層，分別維護、再合成檢視。

請注意：Layer 不是「另一個平行宇宙的完整複製」，而是可針對相同路徑提出意見的資料容器。建築層可定義牆與樓板；營運層可在同一設備路徑上覆寫狀態；模擬層可再補上碰撞。最終 Stage 看到的是合成結果，這讓協作可以按職責切檔，而不必每人各持一份互不相容的整模。

### Sublayer

**Sublayer** 把多個 Layer 組成 Layer stack，通常共享同一命名空間，像透明疊圖或各專業模型疊在同一座標系統上。

初學者可先記住：

- **較強意見**較可能勝出（例如較靠近根、較後加入的覆寫層，實際強度規則之後再深入）
- **較弱意見**在沒有更強覆寫時才會顯現

不必一次背完整 strength 順序；先建立「多層疊加、可覆寫」的直覺即可。

對 BIM 團隊而言，Sublayer 很適合表達「同一座工廠、不同專業與不同生命週期資料」。建築量體、結構構件、機電系統可以分開維護；營運與模擬再以較強或較後的意見覆寫顯示狀態、碰撞開關或材質預覽，而不必複製整份幾何。

### Reference

**Reference** 把外部資產或 Prim **引入另一個命名空間**。適合可重用組件：

- AHU equipment
- Robots
- Forklifts
- Furniture
- 可重用 BIM 元件

**BIM 類比：** 接近「載入可重用 Family／連結元件到專案中的某個位置」，但路徑與組合語意由 USD 明確管理。

Reference 的價值在於「單一真相來源」。AHU、機器人、堆高機若各自維護一份權威資產，多個樓層與多個專案就能引用同一來源；上游修正幾何或預設屬性後，引用端在重新組合時即可受益。這與到處複製貼上靜態模型有本質差異。

### Payload

**Payload** 類似 Reference，但支援**延遲載入／卸載**。適合大型工廠：只載入目前檢視的產線，其餘保持未載入以節省記憶體與開啟時間。

可以把 Payload 想成「預先掛好位置與關係，但內容先不展開」的重型連結。開啟工廠總圖時，你仍看得到產線節點存在於階層中，真正需要檢視或模擬時才載入內部機器人、輸送帶與細節幾何。這對筆電預覽、雲端串流與多人協作都很重要，因為不是每位使用者都需要同時載入整座工廠的最高細節。

### 比較表

| Mechanism | Main use                                 | Namespace behavior                      | Load behavior                 |
| --------- | ---------------------------------------- | --------------------------------------- | ----------------------------- |
| Sublayer  | Layering discipline or override data     | Usually shared                          | Loaded with Layer stack       |
| Reference | Reusing an external asset                | Can be introduced under a new Prim path | Normally composed immediately |
| Payload   | Loading heavy external content on demand | Similar to Reference                    | Can be loaded or unloaded     |

> **重點：** Sublayer 偏「同世界疊層」；Reference／Payload 偏「把外部資產掛進場景樹」。Payload 額外提供載入開關。

---

## 4. Variant Set

**Variant Set** 儲存**互斥替代方案**。一次只能選一個 Variant，用來表達：

- AHU capacity（風量／機型）
- Façade design（立面方案）
- Level of detail（LOD）
- Material option（材質選項）
- Robot configuration（手臂／夾具配置）

一個 Variant 可替換：

- Attributes
- Geometry
- Materials
- References
- Child Prim hierarchies

**與 Revit 的比較：** Variant Set 類似 Design Options 或可配置 Family 的「方案切換」，但機制不同：它是 USD Composition 的一部分，可在資產層級定義並於 Stage 中選擇，且能同時影響屬性、幾何、引用與子階層。請把兩者當成**概念類比**，不要假設行為完全相同。

實務建議是：把「互斥、且會改變多個面向」的選擇做成 Variant Set；把「可並存的附加能力」留給 API Schema 或額外 Layer。例如機型 A／B 互斥，適合 Variant；「是否啟用碰撞」則更像可套用的能力或覆寫，不一定要用 Variant。

---

## 5. Schema 與 Metadata

### Schema

**Schema** 是正式的資料契約，定義 Prim「是什麼」或「具備哪些能力」。

| 概念 | 說明 |
| ---- | ---- |
| Typed Schema | Prim 的類型（is-a） |
| API Schema | 額外能力（has-a） |

```text
Typed Schema = what the Prim is
API Schema = which additional capabilities the Prim has
```

常見例子：

```text
UsdGeomMesh
UsdGeomXform
UsdShadeMaterial
UsdLuxLight
UsdPhysicsRigidBodyAPI
UsdPhysicsCollisionAPI
```

例如：一個 Mesh Prim「是」`UsdGeomMesh`，同時可「具有」`UsdPhysicsCollisionAPI`。

### Custom metadata 與 custom attributes

| 項目 | 角色 |
| ---- | ---- |
| Metadata | 關於資料的資料（註解、文件、組合提示等） |
| Attribute | Prim 上具型別的場景資料 |
| `userProperties:` custom attributes | 慣用的自訂屬性命名空間 |

BIM 數值如 Element ID、系統名稱、風量、製造商、安裝狀態，一般**更適合**以 typed custom attributes 表達，而不是任意 metadata。metadata 適合文件化與工具提示；可查詢、可模擬的工程參數應優先成為 Attribute。

> **重點：** 「能不能當參數用、能不能被模擬讀取」——多數情況選 Attribute。

當你從 Revit 參數遷移到 OpenUSD 時，先列出哪些值需要被查詢、篩選、儀表板顯示或模擬讀取，再決定 Attribute 名稱與型別。註解式 metadata 適合放文件說明、來源系統、匯出時間等輔助資訊，不適合承擔核心工程語意。

---

## 6. 座標轉換與空間慣例

### Xform 階層

場景中的位置由階層變換累積：

```text
World transform
=
Parent world transform
× Local transform
```

相關概念：

- Local transform：相對於父節點
- Parent transform／World transform：合成後結果
- Translation、Rotation、Scale、Orientation
- Transformation matrix：把上述變換寫成矩陣形式

因此，移動設備的父 Prim，其子 Mesh 會一起移動——這與 Revit 中移動巢狀族或群組的直覺相近。

在工廠場景中，常見做法是：設備本體用 Xform Prim 代表「安裝位置與姿態」，幾何、碰撞與感測器作為子節點。如此一來，搬遷機台只需改父節點變換，不必逐一搬動每個 Mesh。共享座標與樓層標高的對應，也應落在清楚的階層與單位約定上。

### Transformation matrix（入門）

**4×4 變換矩陣**用一個矩陣同時表達平移、旋轉與縮放（在齊次座標下）。初學時不必死背每個元素，只要理解：它把「本地座標中的點」映射到「父空間／世界空間」。應用中通常透過 Xform 運算元或 API 設定，而不是手算矩陣。

若你來自 Revit，可先把矩陣想成「把元件從族內部座標放到專案座標」的完整描述。實際操作時優先使用清楚的平移、旋轉、縮放介面；只有在除錯奇怪歪斜、鏡射或軸轉換問題時，才需要回頭檢查矩陣內容。

### 單位轉換

```text
metersPerUnit = 1.0
```

表示 Stage 的一個單位等於一公尺。

| Unit       | metersPerUnit |
| ---------- | ------------: |
| metre      |           1.0 |
| centimetre |          0.01 |
| millimetre |         0.001 |

> **重點：** 只改 `metersPerUnit` **不會**自動修正已經寫錯比例的座標。必須同時確認幾何數值本身是否已換算。

從 Revit 或其他 BIM 工具匯出時，請建立固定檢查清單：來源單位是什麼、目標 Stage 單位是什麼、數值是否已換算、朝上軸是否一致、原點與共享座標如何對齊。這四件事任一出錯，後續物理模擬與量測都會失真。

換算範例：

```text
12500 mm → 12.5 m
4500 mm → 4.5 m
```

### Y-up 與 Z-up

**Up axis** 定義「哪一軸朝上」。

- BIM 常用 **Z-up**（樓層高度沿 Z）
- 部分 DCC／圖形系統常用 **Y-up**

轉換時不能只改標籤，還需考慮：軸向、座標系左右手系、旋轉、法線、攝影機、重力與物理。錯軸會讓樓板「站起來」、重力方向錯誤、碰撞異常。

若你的資產流水線同時包含 BIM 與 DCC 內容，建議在進 Stage 前統一到同一 up axis，並把轉換記錄在資產規範中。臨時在檢視器裡「看起來差不多」並不代表物理與法線已經正確。

---

## 7. Instancing

### Instance

多個 Prim **Instance** 可共享同一份組合後的資產資料，適合大量重複物件：

- Lights、Chairs、Bolts、Sprinklers、Repeated machines

主要限制：Instance 內部子資料通常**不能**各自獨立覆寫；若需要個別差異，往往要打破 Instancing 或改用其他策略（例如不同 Prototype、Point Instancer 屬性、或非 instance 的獨立 Prim）。

選擇策略時可問：這個重複物件是否幾乎完全相同？若是燈具、噴頭、螺栓，Point Instancer 或 Instance 很合適；若每台設備都有獨特銘牌、維護紀錄或配線關係，可能需要獨立 Prim，再共享幾何 Reference。效能與個別可編輯性之間要有取捨。

### Prototype

**Prototype** 是相符 Instances 所共享的組合表示。USD 可在內部產生 Prototype，使用者不一定要手動把它放成一般場景物件。

對初學者，不必急著在場景樹裡「找到」Prototype 並手動編輯它。更重要的是理解：多個 Instance 看起來像很多份，背後卻共享同一份組合結果；這正是記憶體與效能節省的來源。當你需要改所有椅子的坐墊材質時，應改共享來源或 Prototype 相關資料，而不是逐一改每一個 Instance 內部。

### Point Instancer

用於極大量重複族群，以陣列描述實例：

- Prototype list
- `protoIndices`
- `positions`
- `orientations`
- `scales`
- IDs

典型例子：數千盞天花燈或噴頭。

| Feature              | Instance                              | Point Instancer                    |
| -------------------- | ------------------------------------- | ---------------------------------- |
| Representation       | Individual instance Prim              | Array-based instance data          |
| Best for             | Equipment, furniture, repeated assets | Very large repeated populations    |
| Individual selection | Easier                                | Usually index or ID based          |
| Performance          | Efficient                             | Extremely efficient at large scale |

---

## 8. 材質與物理

### Material

- `UsdShadeMaterial` 定義材質
- Shader networks 描述著色邏輯
- Material binding 透過 **Relationship** 綁到幾何
- 常見參數：顏色、roughness、metallic、opacity、貼圖、normal map

例如：鋼構 Mesh 綁定 Steel material。

材質在 OpenUSD 中通常不是「塗在物件上的顏色字串」而已，而是可重用的著色網路資產。多個 Mesh 可透過 Relationship 綁定同一材料，便於全場統一更新鋼鐵外觀、粗糙度或貼圖。對 BIM 使用者來說，這接近材料類型被多個元素共用，但表達方式更接近圖形管線與資產庫思維。

### Collision

- **Visual mesh**：給人看
- **Collision geometry**：給物理引擎用（常更簡化）
- 形狀：Box、Sphere、Convex hull、Mesh collider
- 靜態碰撞物件：樓板、牆、固定機台底座
- 簡化 collider 通常對模擬效能較有利

BIM 幾何往往過細，不適合直接當碰撞體。實務上常見做法是：保留高細節視覺 Mesh，另建盒子或凸包作為 collider。這樣堆高機繞行、料箱掉落或機器人工作空間檢查才跑得動，也不容易被欄杆細部、螺栓頭之類的小幾何拖垮效能。

### Rigid Body

剛體相關概念：

- Mass、Gravity、Velocity
- Collision response、Forces
- Static floor 對比 dynamic forklift／box

Omniverse 可透過 **PhysX** 解讀 USD 物理資料，驅動剛體與碰撞模擬。細節依版本與 Extension 而定，學習時以「USD 描述意圖、引擎執行模擬」來理解即可。

對數位孿生來說，物理層不必一開始就完美。可先讓視覺模型正確，再逐步為關鍵物件加上簡化 collider 與剛體屬性：例如先模擬堆高機與料箱，而不是一次為整座工廠所有細部建模碰撞。由簡入繁，較容易驗證。

---

## 9. USD 檔案格式

### USDA

- 人類可讀文字
- 適合學習、除錯、原始碼控管與審查
- 不適合承載極重幾何

初學 OpenUSD 時，USDA 幾乎是最好的老師：你可以直接打開檔案，看到 Prim 路徑、Attribute、Reference 與 Variant 如何被寫下來。等概念穩定後，再把重幾何轉成 USDC，通常會比較不容易迷失。

### USDC

- 二進位 Crate 格式
- 高效隨機存取
- 適合大型幾何與正式資產
- 不可直接當文字閱讀

### USD

- 通用副檔名
- 內部可能是文字或二進位表示

### USDZ

- 包裝 USD 與相關資產的套件
- 常見於交付與 AR
- 是**包裝格式**，不是全新場景模型

也就是說，USDZ 不會發明另一套 Stage／Prim 規則；它主要解決「把場景與依賴資源捆成可分發單元」的問題。內部場景語意仍然是 OpenUSD。

| 格式 | Readability | Performance | Typical use | Git diff suitability | Packaging capability |
| ---- | ----------- | ----------- | ----------- | -------------------- | -------------------- |
| USDA | 高 | 中／低（大檔） | 學習、審查、協作文字 | 佳 | 否（純場景描述） |
| USDC | 低 | 高 | 正式幾何與資產 | 差 | 否 |
| USD  | 視內容而定 | 視內容而定 | 通用交換 | 視內容而定 | 否 |
| USDZ | 低（套件） | 視內容而定 | 交付／AR | 差 | 是 |

學習與審查建議優先使用 USDA；正式幾何資產與大型正式場景多用 USDC；需要打包貼圖與相關資源對外交付時再考慮 USDZ。許多團隊會同時保留「可讀的結構層」與「二進位的重幾何層」，依工作階段選擇合適格式，而不是強迫所有內容都用同一種表示。

---

## 10. 以 Python 操作 OpenUSD

以下為初學者友善的 `pxr` 範例，場景為簡化智慧工廠。本機未必已安裝 OpenUSD Python 套件，**無需實際執行**；請把程式當成學習地圖閱讀。

```python
from pxr import Gf, Sdf, Usd, UsdGeom, UsdPhysics, UsdShade

# 01_openusd-omniverse-notes
stage = Usd.Stage.CreateNew("smart_factory_demo.usda")
UsdGeom.SetStageMetersPerUnit(stage, 1.0)  # 1 unit = 1 metre
UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)

# 01_openusd-omniverse-notes
factory = UsdGeom.Xform.Define(stage, "/Factory")
floor = UsdGeom.Xform.Define(stage, "/Factory/Floor_01")
ahu = UsdGeom.Xform.Define(stage, "/Factory/Floor_01/AHU_01")

# 01_openusd-omniverse-notes
UsdGeom.XformCommonAPI(ahu).SetTranslate(Gf.Vec3d(12.5, 4.5, 0.0))

# 01_openusd-omniverse-notes
prim = ahu.GetPrim()
prim.CreateAttribute("userProperties:equipmentId", Sdf.ValueTypeNames.String).Set("AHU-F1-01")
prim.CreateAttribute("userProperties:manufacturer", Sdf.ValueTypeNames.String).Set("AcmeHVAC")
prim.CreateAttribute("userProperties:airFlow", Sdf.ValueTypeNames.Float).Set(8500.0)
prim.CreateAttribute("userProperties:installationStatus", Sdf.ValueTypeNames.String).Set("installed")

# 01_openusd-omniverse-notes
zone = UsdGeom.Xform.Define(stage, "/Factory/Zones/Zone_A")
serves = prim.CreateRelationship("userProperties:serves")
serves.SetTargets([zone.GetPath()])

# 01_openusd-omniverse-notes
vsets = prim.GetVariantSets()
vset = vsets.AddVariantSet("capacity")
vset.AddVariant("standard")
vset.AddVariant("high")
vset.SetVariantSelection("standard")
with vset.GetVariantEditContext():
    prim.CreateAttribute("userProperties:airFlow", Sdf.ValueTypeNames.Float).Set(8500.0)

# 01_openusd-omniverse-notes
asset_prim = UsdGeom.Xform.Define(stage, "/Factory/Floor_01/AHU_Ref")
asset_prim.GetPrim().GetReferences().AddReference("./assets/ahu.usdc")

# 01_openusd-omniverse-notes
line = UsdGeom.Xform.Define(stage, "/Factory/ProductionLine_A")
line.GetPrim().GetPayloads().AddPayload("./assets/robot.usdc")

# 01_openusd-omniverse-notes
chair = UsdGeom.Xform.Define(stage, "/Factory/Assets/ChairProto")
chair.GetPrim().SetInstanceable(True)

# 01_openusd-omniverse-notes
floor_mesh = UsdGeom.Cube.Define(stage, "/Factory/Floor_01/Slab")
UsdPhysics.CollisionAPI.Apply(floor_mesh.GetPrim())

forklift = UsdGeom.Xform.Define(stage, "/Factory/Floor_01/Forklift_01")
UsdPhysics.CollisionAPI.Apply(forklift.GetPrim())
UsdPhysics.RigidBodyAPI.Apply(forklift.GetPrim())

# 01_openusd-omniverse-notes
stage.GetRootLayer().Save()

# 01_openusd-omniverse-notes
opened = Usd.Stage.Open("smart_factory_demo.usda")
for p in opened.Traverse():
    print(p.GetPath())
```

> **重點：** 先會「建 Stage → 建 Prim → 寫 Attribute／Relationship → 加 Composition → 存檔 → 遍歷」，再慢慢深入 Edit Target 與 strength。

讀完範例後，建議自己改寫三個小變化：把 AHU 的風量改成時間取樣、把第二台設備改成 Reference 同一資產、以及把一座產線改成 Payload。這三個練習幾乎涵蓋日常數位孿生組裝最常用的動作，也最容易暴露單位、路徑與載入時機的問題。完成後再回頭對照本篇詞彙表，會更容易記住專有名詞。

---

## 11. 智慧工廠數位孿生案例

本節把前述概念串成一個連貫案例。

### 目錄結構

```text
Factory/
├─ factory.usda
├─ layers/
│  ├─ architecture.usdc
│  ├─ structure.usdc
│  ├─ mep.usdc
│  ├─ operations.usda
│  └─ physics.usda
└─ assets/
   ├─ ahu.usdc
   ├─ robot.usdc
   ├─ forklift.usdc
   └─ ceiling_light.usdc
```

### 概念如何落地

| 概念 | 在本案例中的用法 |
| ---- | ---------------- |
| Stage | `factory.usda` 組合後的完整工廠世界 |
| Sublayer | architecture／structure／mep／operations／physics 分層協作 |
| Reference | AHU、forklift 等可重用資產掛入樓層路徑 |
| Payload | 重型產線或 robot 資產按需載入 |
| Variant Set | 設備風量／LOD／材質方案切換 |
| Point Instancer | 數千盞天花燈的陣列實例 |
| Attribute | BIM 與營運屬性（ID、風量、狀態） |
| Relationship | 服務區域、材質綁定、感測對象 |
| Collision／Rigid Body | 樓板靜態碰撞；堆高機／料箱可模擬 |
| 單位與軸向 | 自 BIM（常為 mm、Z-up）轉換到 Stage（m、Z-up） |

**建議工作流（概念）：**

1. 建築／結構／機電各產一份 Layer，以 Sublayer 疊進 `factory.usda`。
2. 設備以 Reference 引入 `assets/`，重複燈具用 Point Instancer。
3. 營運狀態寫入 `operations.usda`（較強覆寫層也可放這裡）。
4. 物理意圖放在 `physics.usda`，由 Omniverse／PhysX 解讀。
5. 大型產線用 Payload，檢視時再載入。

這個案例刻意把「設計資料」與「營運／模擬資料」分開。設計 Layer 變動較慢、需審核；營運 Layer 可能頻繁更新感測值與狀態。分開後，較容易設定權限、回放與自動化寫入，也比較符合數位孿生長期維護的需求。

若來源是 Revit，轉換時應同步處理：單位（常見毫米到公尺）、Z-up 維持或必要軸轉換、樓層與設備階層映射、參數到 Attribute、系統關聯到 Relationship，以及大型連結模型是否改以 Payload 承載。完成後在 Stage 中驗證量測長度、重力方向與設備服務關係是否合理。

---

## 12. OpenUSD 與 BIM 對照表

| BIM or Revit concept               | OpenUSD concept                           |
| ---------------------------------- | ----------------------------------------- |
| Project with linked models         | Stage composed from Layers and References |
| Revit element                      | Prim                                      |
| Parameter                          | Attribute                                 |
| Element association                | Relationship                              |
| Linked model or reusable asset     | Reference                                 |
| Optional heavy linked content      | Payload                                   |
| Design Option or configurable type | Variant Set                               |
| Nested family hierarchy            | Prim and Xform hierarchy                  |
| Repeated Family Instance           | Instance and Prototype                    |
| Very large repeated populations    | Point Instancer                           |
| Shared coordinates and units       | Stage axis, units, and transforms         |
| Material assignment                | UsdShade Material binding                 |

> **警告：** 上表是**概念類比**，不是精確一對一等價。Revit 的參數綁定、工作集、連結行為與 USD Composition／Schema 規則並不相同。學習時用類比加速入門，實作時以 OpenUSD 規範為準。

另一個常見誤解是：以為學會匯出 USD 就等於掌握 OpenUSD。匯出只是起點；真正發揮價值的是之後如何分層、引用、變體、延遲載入、補上屬性與物理語意，並在 Omniverse 中持續更新。把 OpenUSD 當框架來用，而不是當最終檔案格式來存，學習曲線會陡峭得多，但長期收益也更大。

---

## 13. 總複習

### 1. 精簡詞彙表

| 術語 | 一句話 |
| ---- | ------ |
| Stage | 組合完成、應用所見的世界 |
| Layer | 儲存意見的資料層 |
| Prim | 場景樹節點 |
| Attribute | 有型別的數值屬性 |
| Relationship | 指向其他路徑的關聯 |
| Sublayer | 同命名空間的疊層組合 |
| Reference | 引入外部資產到新路徑 |
| Payload | 可延遲載入的類 Reference |
| Variant Set | 互斥替代方案集合 |
| Schema | 資料契約（Typed／API） |
| Instance／Prototype | 共享組合資料的實例機制 |
| Point Instancer | 超大量重複的陣列實例 |
| metersPerUnit／Up Axis | 單位與朝上軸約定 |

### 2. 十題複習問題

1. 為什麼說 OpenUSD 不只是檔案格式？
2. Stage 與單一匯入模型有何不同？
3. Attribute 與 Relationship 各回答什麼問題？
4. Sublayer、Reference、Payload 的主要差異？
5. Variant Set 能替換哪些內容？與 Design Options 有何異同？
6. Typed Schema 與 API Schema 的 is-a／has-a 差異？
7. 為何只改 `metersPerUnit` 不夠？
8. Y-up／Z-up 轉換還要考慮哪些事項？
9. Instance 與 Point Instancer 各適合什麼情境？
10. USDA／USDC／USDZ 分別適合何時使用？

### 3. 五項實作練習

1. 用手繪或文字列出一個小型工廠的 Prim 路徑樹（至少三層）。
2. 規劃五個 Layer 檔名，並說明各自負責的意見。
3. 為 AHU 設計三個 Attribute 與一個 Relationship。
4. 描述何時用 Reference、何時改用 Payload。
5. 把 `12500 mm、4500 mm` 換成公尺，並指定 Stage 為 Z-up。

### 4. 接下來學什麼

建議下一階段主題：

- USD composition strength
- Edit targets
- Session Layers
- Prim specs versus composed Prim
- Model hierarchy and `kind`
- Asset resolution
- Omniverse Kit
- Omniverse Extensions
- USD Physics and PhysX
- Revit-to-USD data mapping
- Real-time digital-twin updates

學完本篇後，你應能用自己的話解釋：為什麼 OpenUSD 適合做大型協作場景，而不是只適合存模型；也能畫出一座工廠的 Layer／Reference／Payload 分工草圖。下一步不必急著一次學完所有 Composition 細節，可先在 Omniverse 中打開一個小 Stage，實際切換 Variant、載入 Payload、檢查單位與碰撞，把抽象名詞變成可操作的工作記憶。若能再親手寫一小段 Python 建立 Stage 並遍歷 Prim，基礎就會更加紮實可靠。

---

*本筆記著重基礎觀念與 BIM 導向理解，作為進入 Omniverse 實作與進階 Composition 的踏板。*
