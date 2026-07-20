# BIM JSON to OpenUSD

This package converts CadToBuilding structural JSON into standalone
OpenUSD USDA stages:

- **Phase 2**: columns, with absolute floor elevations from `樓層線.xlsx`
- **Phase 3**: beams, with endpoint plan geometry and next-floor top alignment
- **Phase 4**: slabs, as closed `UsdGeomMesh` solids with ear-clipping triangulation
- **Phase 5**: walls, with endpoint centreline geometry and floor-line height resolution
- **Phase 6**: wall top cutting against overlapping beam / slab footprints (segmented walls)

## Scope

Supported now:

- Column `schemaVersion: 1.0`
- Beam `schemaVersion: 1.1`
- Slab `schemaVersion: 1.0`
- Wall `schemaVersion: 1.0`
- input unit `cm`
- `Column`, `Beam`, `Slab`, and `Wall` elements
- rectangular columns / beams / walls as `UsdGeomCube`
- polygonal slabs as closed `UsdGeomMesh`
- wall segments cut down to overlapping beam / slab bottoms
- Z-up, metre-based USD coordinates
- absolute elevations from `樓層線.xlsx`

Not yet supported: slab openings, materials, references, payloads, variants,
instancing, physics, Omniverse extension UI, or merging all members into one
Stage.

Phase 5 writes uncut basic walls to `1F_building-walls.usda`.
Phase 6 writes cut/segmented walls to `1F_building-walls-cut.usda` and does
**not** replace the Phase 5 file.

## Python environment

From:

```powershell
cd C:\Users\sunny\Project\202_Omniverse\convert2usd
```

Create a virtual environment:

```powershell
py -3.12 -m venv .venv
```

Install the package:

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e .
```

## Run tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Convert the 1F column JSON (Phase 2)

```powershell
New-Item -ItemType Directory -Force .\output | Out-Null

.\.venv\Scripts\python.exe -m column_usd.cli `
  --input .\input\1F_building-columns.json `
  --floor-lines .\input\樓層線.xlsx `
  --output .\output\1F_building-columns.usda `
  --overwrite
```

`--default-height-cm` is deprecated and ignored.

## Convert the 1F beam JSON (Phase 3)

```powershell
.\.venv\Scripts\python.exe -m column_usd.beam_cli `
  --input .\input\1F_building-beams.json `
  --floor-lines .\input\樓層線.xlsx `
  --output .\output\1F_building-beams.usda `
  --overwrite
```

Console script: `bim-beams-to-usd`.

## Convert the 1F slab JSON (Phase 4)

```powershell
.\.venv\Scripts\python.exe -m column_usd.slab_cli `
  --input .\input\1F_building-slabs.json `
  --floor-lines .\input\樓層線.xlsx `
  --output .\output\1F_building-slabs.usda `
  --overwrite
```

Console script: `bim-slabs-to-usd`.

## Convert the 1F wall JSON (Phase 5)

```powershell
.\.venv\Scripts\python.exe -m column_usd.wall_cli `
  --input .\input\1F_building-walls.json `
  --floor-lines .\input\樓層線.xlsx `
  --output .\output\1F_building-walls.usda `
  --overwrite
```

Console script: `bim-walls-to-usd`.

## Convert cut 1F walls (Phase 6)

```powershell
.\.venv\Scripts\python.exe -m column_usd.wall_cut_cli `
  --walls .\input\1F_building-walls.json `
  --beams .\input\1F_building-beams.json `
  --slabs .\input\1F_building-slabs.json `
  --floor-lines .\input\樓層線.xlsx `
  --output .\output\1F_building-walls-cut.usda `
  --overwrite
```

Console script: `bim-cut-walls-to-usd`.

The uncut Phase 5 file `output\1F_building-walls.usda` is kept unchanged.

## Convert a full 1F building batch (Phase 7)

Phase 7 runs columns, beams, slabs, and cut walls in one validated batch,
then publishes a **main Stage** that composes the four component USDA files
via relative **Sublayers**. The main Stage does not duplicate geometry; it
is the recommended entry point for Omniverse.

```powershell
.\.venv\Scripts\python.exe -m column_usd.batch_cli `
  --input-dir .\input `
  --floor-lines .\input\樓層線.xlsx `
  --floor 1F `
  --output-dir .\output `
  --overwrite
```

Console script: `bim-building-to-usd`.

`--floor-lines` must be specified explicitly. Input JSON filenames are
derived from `--floor`:

```text
1F_building-columns.json
1F_building-beams.json
1F_building-slabs.json
1F_building-walls.json
```

Published outputs:

```text
output\1F_building-columns.usda
output\1F_building-beams.usda
output\1F_building-slabs.usda
output\1F_building-walls-cut.usda
output\1F_building.usda
```

### Sublayer main Stage

The main file `output\1F_building.usda` references the four component files
with **relative** sublayer paths in this fixed order:

1. `1F_building-columns.usda`
2. `1F_building-beams.usda`
3. `1F_building-slabs.usda`
4. `1F_building-walls-cut.usda`

Root metadata:

```text
defaultPrim = Building
metersPerUnit = 1
upAxis = Z
```

Each component USDA still defines `/Building`, `/Building/Levels`, and
`/Building/Levels/Level_1F`. USD composition merges them into one composed
Stage when you open the main file.

### Staging, validation, publish, and rollback

Batch conversion writes to a unique staging directory beside the output
folder, for example:

```text
output\.batch-1F-<uuid>\
```

All four component conversions, wall cutting, main-Stage composition, and
validation run in staging first. Only after every check passes are the five
formal files published with `os.replace`, in this order:

1. columns
2. beams
3. slabs
4. walls-cut
5. main Stage last

If `--overwrite` is set and a formal file already exists, a temporary backup
is created before each replace. A publish failure rolls replaced files back to
their previous versions so the output directory is not left half-updated.

Without `--overwrite`, the batch fails before conversion if any of the five
formal targets already exist.

Individual converter CLIs remain available for debugging or updating one
member family at a time.

Open the composed building in My USD Composer:

```text
C:\Users\sunny\Project\202_Omniverse\convert2usd\output\1F_building.usda
```

```text
baseLevel = revit.baseLevel, or root.floor.name when blank
bottomZCm = elevation(baseLevel) + revit.baseOffset
```

Top elevation priority: `topLevel` → `geometry.height > 0` → next floor.

## Beam plan geometry rule (Phase 3)

```text
length = hypot(end - start)
center = midpoint(start, end)
derivedRotationDegree = atan2(dy, dx)
```

`geometry.rotationDegree` is metadata only and is never applied to the Xform.

## Wall plan geometry rule (Phase 5)

Walls use the same endpoint centreline rule as beams:

```text
dx = endX - startX
dy = endY - startY

length = hypot(dx, dy)
centerX = (startX + endX) / 2
centerY = (startY + endY) / 2
derivedRotationDegree = atan2(dy, dx)
```

Local axes of the unit `UsdGeomCube`:

- local X = wall length
- local Y = wall thickness
- local Z = wall height

```text
scale = (lengthM, thicknessM, heightM)
translate = (centerXM, centerYM, centerZM)
rotateZ = derivedRotationDegree
```

Rules:

- XY values are already relative to the grid origin; do **not** subtract
  `coordinateReference.originX/Y` again
- `geometry.rotationDegree` is stored as metadata only (no double rotation)
- coincident start/end or `thickness <= 0` fails closed

## Beam / slab vertical rule

Beams and slabs both align their **top** to the next floor line:

```text
baseFloor = revit.baseLevel, or root.floor.name when blank
nextFloor = next floor after baseFloor in 樓層線.xlsx
offsetCm  = revit.baseOffset   # defaults to 0 if omitted

topZCm    = elevation(nextFloor) + offsetCm
bottomZCm = topZCm - memberDepthOrThicknessCm
centerZCm = (topZCm + bottomZCm) / 2
```

Offset direction:

- positive `baseOffset` raises the top above the next floor line
- negative `baseOffset` lowers the top below the next floor line

Example with `2F = 390 cm`, slab `thickness = 20 cm`, `offset = 0`:

```text
top = 390 cm
bottom = 370 cm
center = 380 cm = 3.8 m
```

## Wall vertical rule (Phase 5)

Walls follow the column-style bottom/top resolution:

```text
baseLevel = revit.baseLevel, or root.floor.name when blank
bottomZCm = elevation(baseLevel) + baseOffset
```

Top elevation priority:

1. `topLevel` present → `topZCm = elevation(topLevel) + topOffset`
2. else `geometry.height > 0` → `topZCm = bottomZCm + geometry.height`
   (do **not** apply `topOffset` again)
3. else → `topZCm = elevation(nextFloor(baseLevel)) + topOffset`

Then:

```text
heightCm = topZCm - bottomZCm
centerZCm = (bottomZCm + topZCm) / 2
```

Example with `1F = 30 cm`, `2F = 390 cm`, offsets `0`, `height = 0`:

```text
bottom = 30 cm
top = 390 cm
height = 360 cm
center Z = 210 cm = 2.1 m
```

## Wall cutting rule (Phase 6)

Uncut wall top remains:

```text
base wall top = nextFloor elevation + topOffset
```

Each wall segment top is:

```text
min(
  base wall top,
  bottoms of slabs whose footprints overlap that segment,
  bottoms of beams whose footprints overlap that segment
)
```

Where:

```text
slab bottom = nextFloor + slab.baseOffset - slab.thickness
beam bottom = nextFloor + beam.baseOffset - beam.depth
```

### Why walls are segmented

A beam that covers only part of a wall must not lower the whole wall.

Example:

```text
wall length 0–500
beam cover  200–300
slab bottom 370
beam bottom 320
```

Resulting segments:

```text
0–200   top 370
200–300 top 320
300–500 top 370
```

If a slab covers the entire wall footprint, the whole wall may lower uniformly
to the slab bottom.

### XY overlap

Overlap uses real footprints in wall-local coordinates — not AABB-only cuts:

1. Wall local X = length, local Y = thickness
2. Wall footprint = `X∈[0,L]`, `Y∈[-t/2,+t/2]`
3. Beam footprint = rotated rectangle from `start/end/width`
4. Slab footprint = real boundary polygon (triangulated; concave OK)
5. Clip obstacle ∩ wall footprint, then take local-X coverage intervals
6. Ignore point contact / zero-length intervals

### Segment authorship

```text
/Building/Levels/Level_1F/Walls/WALL_0001/Segments/Segment_0001/Geometry
```

Adjacent segments with the same top Z, cap type, and cap source ID set are
merged. Failed conversions leave no partial USDA.

## Slab mesh rule (Phase 4)

Slabs use `geometry.boundary` points `{x, y}` already relative to the grid
origin. Do not subtract `coordinateReference.originX/Y` again.

Boundary normalisation:

1. Require finite coordinates
2. Drop consecutive duplicate vertices
3. Drop a repeated closing vertex
4. Require at least 3 distinct vertices
5. Reject zero-area polygons
6. Reject self-intersecting polygons
7. Accept CW or CCW input; unify to CCW internally

Concave polygons are triangulated with ear clipping (not a triangle fan).

Each slab is a closed solid mesh:

- top face
- bottom face
- side faces around the boundary

Hierarchy:

```text
/Building/Levels/Level_1F/Slabs/SLAB_0001
└─ Geometry   # UsdGeomMesh
```

Xform XY uses the average of boundary vertices. Local mesh Z is centred:

```text
Xform Z = centerZ
Mesh top local Z = +thickness / 2
Mesh bottom local Z = -thickness / 2
```

Mesh authorship:

```text
metersPerUnit = 1.0
upAxis = Z
subdivisionScheme = none
orientation = rightHanded
```

### Openings limitation

The current `1F_building-slabs.json` has empty `geometry.openings` for every
slab, so conversion succeeds.

Phase 4 does **not** cut openings. Any non-empty `openings` array fails with:

```text
Slab openings are not supported in Phase 4.
```

## Stage hierarchy

```text
/Building/Levels/Level_1F/Columns/...
/Building/Levels/Level_1F/Beams/...
/Building/Levels/Level_1F/Slabs/...
/Building/Levels/Level_1F/Walls/...
```

Each family is written to its own USDA file in this phase.

## Expected results

### Columns

```text
Columns: 25
COLUMN_0001 translation = (23.85, 0.0, 2.1) m
COLUMN_0001/Geometry scale = (1.2, 1.0, 3.6)
```

### Beams

```text
Beams: 83
```

### Slabs

```text
Slabs: 42
Skipped non-slab elements: 0
```

### Walls

```text
Walls: 136
Skipped non-wall elements: 0
Height sources: nextFloor=136
```

### Cut walls (Phase 6)

```text
Walls: 136
Wall segments: 256
Walls cut by slabs: 63
Walls cut by beams: 101
Uncut walls: 12
```

Generated files:

```text
output\1F_building-columns.usda
output\1F_building-beams.usda
output\1F_building-slabs.usda
output\1F_building-walls.usda
output\1F_building-walls-cut.usda
output\1F_building.usda
```

## Open the generated USDA in My USD Composer

Recommended entry point (Phase 7 composed building):

```text
C:\Users\sunny\Project\202_Omniverse\convert2usd\output\1F_building.usda
```

Cut-wall component only (Phase 6):

```text
C:\Users\sunny\Project\202_Omniverse\convert2usd\output\1F_building-walls-cut.usda
```

### 日常啟動

```text
C:\Users\sunny\Project\202_Omniverse\Open-My-USD-Composer.bat
```

Then `File → Open` and select the USDA.

### PowerShell 直接啟動

```powershell
Set-Location "C:\Users\sunny\Project\202_Omniverse\kit-app-template"

$env:PM_PACKAGES_ROOT = "$env:LOCALAPPDATA\NVIDIA\packman-repo"

.\_build\windows-x86_64\release\kit\kit.exe `
  .\_build\windows-x86_64\release\apps\my_company.my_usd_composer.kit
```

### 開發工具互動式啟動

```powershell
Set-Location "C:\Users\sunny\Project\202_Omniverse\kit-app-template"
.\repo.bat launch
```

選 `my_company.my_usd_composer`。

### 啟動注意事項

* `kit.exe` 只是 Kit 核心，不是完整的 USD Composer。
* `.kit` 是 App Configuration；必須與 `kit.exe` 一起傳入。
* 裸啟動 `kit.exe`（沒有 `.kit`）通常會看到 `kit Usage` 畫面。
* 修改 `.kit` 或 Extension 後，先執行 `.\repo.bat build`。

## Validation checklist

### Columns (Phase 2)

* 25 column Xform Prims
* zero-height columns use `heightSource = nextFloor`
* `COLUMN_0001` at `(23.85, 0.0, 2.1)` with scale `(1.2, 1.0, 3.6)`

### Beams (Phase 3)

* ~83 beams; endpoint length and next-floor top alignment
* rotateZ from `atan2` only

### Slabs (Phase 4)

* ~42 slab Mesh prims under `/Building/Levels/Level_1F/Slabs`
* each mesh has top, bottom, and side faces
* thickness / top / bottom match floor lines + `revit.baseOffset`
* face indices are valid; no zero-area triangles
* non-empty openings fail closed
* failed conversions leave no partial USDA

### Walls (Phase 5)

* ~136 wall Cube prims under `/Building/Levels/Level_1F/Walls`
* length equals endpoint distance; thickness and height > 0
* zero-height walls use `heightSource = nextFloor` (bottom 30 / top 390 / center 2.1 m)
* rotateZ from `atan2` only; JSON rotation is metadata
* failed conversions leave no partial USDA

### Cut walls (Phase 6)

* wall parent count remains ~136; segment count ≥ wall count
* segments cover each wall local-X range without gaps/overlaps
* non-beam regions under slabs typically top out at slab bottom 370 cm
* beam-covered regions top out at the corresponding beam bottom
* no segment above the uncut next-floor wall top
* Phase 6 does **not** merge columns / beams / slabs / walls into one Stage

### Full building batch (Phase 7)

* one command publishes four component USDA files plus `1F_building.usda`
* main Stage uses relative sublayer paths only
* composed Stage exposes Columns, Beams, Slabs, and Walls together
* failed batches do not publish incomplete formal outputs

## Current limitations

Still out of scope:

* slab opening boolean cuts
* materials
* references / payloads / variants / instancing
* physics
* Omniverse Kit UI
* materials, openings, multi-floor packaging, Nucleus upload
* the Phase 5 uncut wall file is still separate from the batch main Stage
