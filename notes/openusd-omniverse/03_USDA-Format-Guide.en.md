# 03_USDA-Format-Guide

This note is a **USDA** (USD ASCII, OpenUSD's plain-text format) syntax reference. It focuses on "how to write and read USDA," with heavy cross-referencing against the actual column, beam, and slab USDA produced by this project's `convert2usd`. For the full history of OpenUSD and a comparison of USDA/USDC/USD/USDZ formats, see the companion note; this one does not repeat that material.

Project root:

```text
202_Omniverse
```

**Bilingual HTML:** [03_USDA-Format-Guide.html](./03_USDA-Format-Guide.html) ·
**Traditional Chinese:** [03_USDA-Format-Guide.zh_tw.md](./03_USDA-Format-Guide.zh_tw.md) ·
Formats/loading: [02_OpenUSD-Formats-and-Omniverse-Loading.en.md](./02_OpenUSD-Formats-and-Omniverse-Loading.en.md) ·
Related: [01_openusd-omniverse-notes.en.md](./01_openusd-omniverse-notes.en.md)

---

## Table of Contents

1. [What USDA Is](#usda-1)
2. [Overall USDA Structure](#usda-2)
3. [File Format Declaration `#usda 1.0`](#usda-3)
4. [Layer Metadata](#usda-4)
5. [Basic Prim Syntax](#usda-5)
6. [Attributes and Data Types](#usda-6)
7. [Prim Metadata vs. Attribute Metadata](#usda-7)
8. [Transforms](#usda-8)
9. [Cube and Rectangular Columns](#usda-9)
10. [Mesh](#usda-10)
11. [Primvars and displayColor](#usda-11)
12. [Relationship vs. Attribute](#usda-12)
13. [String / Prim Path / Asset Path Compared](#usda-13)
14. [Sublayer](#usda-14)
15. [Reference](#usda-15)
16. [Payload](#usda-16)
17. [Inherit and Specialize](#usda-17)
18. [Variant Set](#usda-18)
19. [Time Samples](#usda-19)
20. [List Editing](#usda-20)
21. [Custom BIM Attributes](#usda-21)
22. [Complete BIM USDA Example](#usda-22)
23. [Suggested USDA Reading Order](#usda-23)
24. [Common Mistakes](#usda-24)
25. [Validation Methods](#usda-25)
26. [Closing: Quick Reference](#usda-26)

---

<a id="usda-1"></a>

## 1. What USDA Is

**USDA** (USD ASCII) is OpenUSD's **plain-text scene description format**. It shares **exactly the same scene model** as the binary **USDC** (Crate) format: the same rules for Stage, Layer, Prim, Property, and Composition. The only difference is "how the data is stored as bytes" — USDA is stored as human-readable text, USDC as compact binary.

> **Tip:** Think of USDA/USDC as two "save formats" for the same data, not two different scene systems. When opened with `Usd.Stage.Open()`, an application sees identical Prim/Attribute behavior either way.

Because it's a text file, USDA is especially good for:

- Learning and debugging (readable directly in any text editor)
- Version control (clean Git diffs)
- Hand-writing or programmatically generating small scenes (e.g. this project's `convert2usd` output)

For a full comparison of USDA/USDC/USD/USDZ, format-selection advice, and historical background, see [02_OpenUSD-Formats-and-Omniverse-Loading.en.md](./02_OpenUSD-Formats-and-Omniverse-Loading.en.md); everything below focuses purely on syntax.

---

<a id="usda-2"></a>

## 2. Overall USDA Structure

A USDA file is roughly organized into three sections, top to bottom:

```text
#usda 1.0            <- File format declaration (must be the first line)
( ... )               <- Layer metadata (optional, right after the declaration)
def Type "Name" { }  <- One or more root-level Prims, which may nest child Prims
```

Minimal working example:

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

Corresponding scene tree:

```text
/World
/World/Ball
```

`World` is an **Xform** (a group node that can carry a transform), and `Ball` is its child, of type **Sphere**. Paths always start from the root `/` and use `/` to separate parent/child levels — this is the same Prim namespace concept introduced in the previous note. From here on, every example is shown as a "USDA source + scene tree" pair.

---

<a id="usda-3"></a>

## 3. File Format Declaration `#usda 1.0`

```usda
#usda 1.0
```

Rules:

- Must be the **first line** of the file, with no blank line or whitespace before it.
- `1.0` is the current USDA cookie/version number; in practice it's almost always written as `1.0`.
- Without this line, the parser can't recognize the file as USDA, and `Usd.Stage.Open()` will simply fail.

> **Note:** This line is often mistaken for "just a comment" and manually deleted or moved. It is actually a magic cookie used for format identification — both its position and spelling matter.

---

<a id="usda-4"></a>

## 4. Layer Metadata

Right after the file declaration, a pair of parentheses `( ... )` can attach metadata to this **Layer**. Common fields:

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

| Field | Description |
| ---- | ---- |
| `defaultPrim` | The root-level Prim name treated as "default" when this Stage is used as a Reference/Payload target |
| `metersPerUnit` | How many meters one Stage unit equals |
| `upAxis` | The up axis, `"Y"` or `"Z"` |
| `startTimeCode` / `endTimeCode` | Time range for animation/time-sampled data |
| `timeCodesPerSecond` | How many time codes per second (similar to FPS) |
| `subLayers` | List of other Layers stacked in, using the Asset Path syntax `@...@` |

### A Note on BIM Units

> **Warning:** `metersPerUnit` is only a **declaration** telling consumers "1 unit equals this many meters." It does **not** retroactively convert coordinates and dimensions already written into the file. Unit conversion always works the other way: "the author converts the numbers first, then declares the matching `metersPerUnit`." The two must be consistent.

Take this project's `convert2usd` as an example:

- The JSON input unit is always **cm** (`SUPPORTED_INPUT_UNIT = "cm"`).
- The conversion code uses the constant `CM_TO_M = 0.01` to convert every geometric value (coordinates, width, depth, height) to **meters** before writing it into USDA.
- It then declares `metersPerUnit = 1`, because the values being written are already in meters.

```usda
(
    defaultPrim = "Building"
    metersPerUnit = 1
    upAxis = "Z"
)
```

In other words, `metersPerUnit = 1` is correct here *because* the code has **already** divided cm values by 100 to get meters. If only this field were changed without converting the geometry values, a column would end up 1/100th or 100 times its intended size.

---

<a id="usda-5"></a>

## 5. Basic Prim Syntax

A Prim declaration has the shape:

```text
def <Type> "<Name>" ( <optional metadata> )
{
    <properties and child Prims>
}
```

Three declaration keywords:

| Keyword | Meaning |
| ------ | ---- |
| `def` | Defines a concrete Prim and contributes an "opinion" (affects whether it exists) |
| `over` | **Overrides** properties on an existing Prim, without independently making it exist |
| `class` | Defines an abstract **Prim class**, used only via `inherits`; not shown as a normal scene object by default |

Common types:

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

| Type | Purpose |
| ---- | ---- |
| `Xform` | A group node carrying a transform, which may contain child Prims |
| `Scope` | A pure namespace grouping — no transform, no geometry |
| `Mesh` | Polygonal mesh geometry |
| `Cube` | Cube geometry defined by an edge length, `size` |
| `Sphere` / `Cylinder` / `Cone` | Basic geometry primitives |
| `Material` | Material definition (see sections 12 and 22) |

`over` example (e.g. overriding color in a stronger Layer without redefining geometry):

```usda
over "Column_01"
{
    color3f[] primvars:displayColor = [(1, 0, 0)]
}
```

---

<a id="usda-6"></a>

## 6. Attributes and Data Types

Attribute syntax:

```text
<variability> <type> <name> = <value>
```

`variability` is usually omitted (defaults to `varying`, allowing time-sampled values); write `uniform` only when explicitly marking "does not vary over time":

```usda
double size = 1
float3 xformOp:scale = (0.6, 0.6, 3.0)
uniform token[] xformOpOrder = ["xformOp:scale"]
```

Common types:

| Category | Types |
| ---- | ---- |
| Boolean / Integer | `bool`, `int`, `uint`, `int64`, `uint64` |
| Float | `half`, `float`, `double` |
| Text | `string`, `token`, `asset` |
| Vector | `float3`, `double3`, `color3f`, `normal3f`, `point3f` |
| Matrix / Quaternion | `matrix4d`, `quatf` |
| Time code | `timecode` |
| Array | Any type suffixed with `[]`, e.g. `point3f[]`, `int[]` |

> **Tip:** Both `token` and `string` store text, but `token` values are interned (shared for identical values), making them well suited for "enum-like" values — e.g. `uniform token upAxis = "Z"`, `uniform token orientation = "rightHanded"`. Free-form text (names, remarks) is better suited to `string`.

---

<a id="usda-7"></a>

## 7. Prim Metadata vs. Attribute Metadata

**Prim metadata** is written inside `( ... )` after `def`/`over` and before the opening brace, describing the Prim itself (not its data):

```usda
def Mesh "Wall" (
    kind = "component"
    active = true
)
{
}
```

Common Prim metadata: `kind`, `active`, `instanceable`, `hidden`, `apiSchemas`, `references`, `payload`, `variantSets`, `variants`, `inherits`, `specializes`.

**Attribute metadata** is written inside `( ... )` right after a property declaration, describing how that property's value should be interpreted:

```usda
color3f[] primvars:displayColor = [(0.8, 0.8, 0.8)] (
    interpolation = "constant"
)
```

Common Attribute metadata: `interpolation` (how a Primvar is interpolated), `custom` (whether it's a non-Schema custom attribute), `hidden`, `comment`.

> **Note:** Prim metadata describes "what this object is / what it can do"; Attribute metadata describes "how this value is applied." Both live inside parentheses, which makes them easy to confuse — check which line the parentheses follow to tell them apart.

---

<a id="usda-8"></a>

## 8. Transforms

USD transforms are expressed as a series of named **xformOp** properties, plus an `xformOpOrder` that determines the order they're applied in:

```usda
def Xform "Column_01"
{
    double3 xformOp:translate = (23.85, 0, 2.1)
    float xformOp:rotateZ = 0
    uniform token[] xformOpOrder = ["xformOp:translate", "xformOp:rotateZ"]
}
```

Common xformOps: `xformOp:translate`, `xformOp:rotateX/Y/Z`, `xformOp:rotateXYZ`, `xformOp:scale`, `xformOp:transform` (a single 4x4 matrix). The order of the `xformOpOrder` array is the actual application order — getting the order wrong produces a different result (rotate-then-translate is generally not the same position as translate-then-rotate).

**Local vs. World:**

```text
World transform = Parent world transform x Local transform
```

- The `xformOp*` properties on each Prim only describe the Local transform **relative to its parent**.
- The consuming application multiplies these along the parent-child chain to arrive at the **World transform**.
- Moving a parent Prim moves every child Prim with it — this is why the `Xform` group node from section 5 is often used to represent an "installation position."

**`resetXformStack` (brief overview):**

```usda
uniform token[] xformOpOrder = ["!resetXformStack!", "xformOp:translate"]
```

Adding `!resetXformStack!` into `xformOpOrder` makes this Prim **ignore the accumulated parent transform** and start re-applying the following xformOps from the world origin instead. This is an advanced feature rarely needed in everyday scenes — just know it exists for now.

---

<a id="usda-9"></a>

## 9. Cube and Rectangular Columns (Important — Easy to Get Wrong)

`UsdGeomCube` is the type most prone to unit-conversion mistakes. Keep these three rules in mind:

1. `UsdGeomCube` is **always centered at the origin**: `size = 1` means each axis of the cube extends from `-0.5` to `+0.5`.
2. `size` is the **edge length before scaling** (identical on all three axes — a true cube).
3. After applying `xformOp:scale = (sx, sy, sz)`, the **final size along each axis equals `size × that axis's scale`**.

In other words, if you keep `size = 1` fixed (this project's convention), the three `scale` components directly equal "the final edge length in meters" — **not** half the edge length, and there's no need to divide by 2.

> **Warning:** This is the single easiest mistake to make. To get a column that is `0.6 × 0.6 × 3.0` meters, `scale` **must be** `(0.6, 0.6, 3.0)`. Writing `(0.3, 0.3, 1.5)` by mistake produces a column that is `0.3 × 0.3 × 1.5` meters — exactly half the intended size, not a "radius" or any other reasonable conversion. A `size = 1` Cube has no notion of "radius" — `scale` is the actual edge length itself.

| `size` | `scale` | Actual edge length | Correct? (target 0.6x0.6x3.0) |
| -----: | ------- | -------- | ------------------------------ |
| 1 | `(0.3, 0.3, 1.5)` | 0.3 x 0.3 x 1.5 | ❌ Wrong — only half the target |
| 1 | `(0.6, 0.6, 3.0)` | 0.6 x 0.6 x 3.0 | ✅ Correct |

**Height placement:** Because a Cube is centered on its own origin, if the column's bottom should sit at `Z = 0` with a total height of 3 meters, the parent `Xform`'s `translate.z` must be the **half-height**, i.e. `1.5` (not `0`, not `3`):

```text
translate.z = (bottomZ + topZ) / 2 = (0 + 3) / 2 = 1.5
```

**Corrected, complete column example:**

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

Check the math: the Cube's local extent `[-0.5, 0.5]` scaled becomes `[-0.3, 0.3]` on X and Y, and `[-1.5, 1.5]` on Z; the parent then translates by `+1.5`, so the final Z range is `[0, 3]` — the bottom lands exactly at `Z = 0` with a total height of 3 meters, matching the target.

This is exactly what this project's `convert2usd` (`column_usd/converter.py`) actually does: `Cube` always uses `size = 1`; width/depth/height are converted to meters and written directly into `xformOp:scale`; and the column's center height, `(bottomZ + topZ) / 2`, is written into the parent `Xform`'s `xformOp:translate`.

---

<a id="usda-10"></a>

## 10. Mesh

`Mesh` describes an arbitrary polygonal mesh using "points + faces." The minimum required properties:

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

| Property | Description |
| ---- | ---- |
| `points` | All vertex coordinates (local space) |
| `faceVertexCounts` | How many vertices each face uses (e.g. all `3` for triangles) |
| `faceVertexIndices` | Segmented per `faceVertexCounts`, indexing into `points` |
| `orientation` | `rightHanded` or `leftHanded`, determining how normals are derived from winding |
| `subdivisionScheme` | Flat/low-poly geometry is usually `"none"` (no subdivision) |
| `extent` | The local-space bounding box, given as `[min, max]` points |

**Topology rules (easy to get wrong):**

- `sum(faceVertexCounts)` must equal `len(faceVertexIndices)`.
- Every number in `faceVertexIndices` must be a valid index into `points` (`0` to `len(points) - 1`).
- Winding order, combined with `orientation`, determines normal direction: under `rightHanded`, counter-clockwise winding (viewed from the side the normal points toward) means the normal faces outward.
- A triangulated solid (e.g. this project's slab Mesh) needs triangles for the top face, the bottom face, and paired side triangles closing the gap between top and bottom edges, in order to form a closed solid.

> **Tip:** This project's `slab_converter.py` first triangulates the slab polygon with ear-clipping, then generates a "top face," "bottom face" (reversed winding), and "side faces" as three separate triangle groups, stitching them into a closed solid Mesh. When reading real output, first check whether the number of `points` is double the number of 2D boundary points (top + bottom) — that's usually the fastest way to grasp the structure.

---

<a id="usda-11"></a>

## 11. Primvars and displayColor

A **Primvar** (primitive variable) is data attached to geometry that can vary according to an interpolation rule. The most common one is `displayColor`, used for visualization:

```usda
def Cube "Geometry"
{
    double size = 1
    color3f[] primvars:displayColor = [(0.6, 0.6, 0.65)] (
        interpolation = "constant"
    )
}
```

`interpolation` determines how the values in the array map onto the geometry:

| Value | Meaning |
| ---- | ---- |
| `constant` | The whole Prim shares one value |
| `uniform` | One value per face |
| `varying` | One value per vertex, linearly interpolated |
| `vertex` | One value per vertex, interpolated per the subdivision rule |
| `faceVarying` | One value per corner of each face |

> **Tip:** If you just want an entire column or slab to display as a single color, `constant` plus a single-element array (as above) is the simplest and most common choice.

---

<a id="usda-12"></a>

## 12. Relationship vs. Attribute

| Concept | Answers the question | Syntax keyword |
| ---- | ---------- | ---------- |
| Attribute | What value does this object hold? | A type keyword (`double`, `string`, ...) |
| Relationship | What is this object connected to? | `rel` |

Relationship syntax:

```usda
def Xform "Beam_01"
{
    rel material:binding = </Building/Materials/Concrete>
    rel userProperties:restsOn = </Building/Levels/Level_01/Columns/Column_01>
}
```

A Relationship can target a single path, or a set of paths (array form):

```usda
rel userProperties:supportedBy = [
    </Building/Levels/Level_01/Columns/Column_01>,
    </Building/Levels/Level_01/Columns/Column_02>,
]
```

A Relationship's target is a **Prim Path** (see the next section), written inside `<...>`; an Attribute's value depends on its type and typically doesn't use angle brackets.

---

<a id="usda-13"></a>

## 13. String / Prim Path / Asset Path Compared

USDA has three text-like syntaxes that are often confused, each marked with different brackets:

| Syntax | Example | Meaning | Type |
| ---- | ---- | ---- | ---- |
| `"..."` | `"Column_01"` | An ordinary string literal | Value of a `string` or `token` |
| `<...>` | `</Building/Columns/Column_01>` | A **Prim Path** or **Property Path** | `SdfPath` (used for Relationship targets, `inherits`, `specializes`, etc.) |
| `@...@` | `@./assets/ahu.usda@` | An **Asset Path**, pointing to another file | `asset` (used for `references`, `payload`, `subLayers`) |

> **Note:** These three are not interchangeable. Writing a file path as `"./assets/ahu.usda"` (double quotes) instead of `@./assets/ahu.usda@` may still parse as an ordinary string, rather than being interpreted by the composition system as "an asset to load."

---

<a id="usda-14"></a>

## 14. Sublayer

A **Sublayer** stacks multiple Layers into the same Layer stack, sharing a single namespace, declared inside Layer metadata's `subLayers`:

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

- Layers **earlier** in the array carry **stronger** opinions (more likely to win).
- Layers later in the array are weaker, and only show through when there's no stronger override.
- Well suited to maintaining "one scene, layered by discipline or lifecycle" (e.g. separate files for architecture, structure, MEP, and operations).

---

<a id="usda-15"></a>

## 15. Reference

A **Reference** brings an external asset (or another Prim) into the current namespace, declared in Prim metadata:

```usda
def Xform "AHU_01" (
    prepend references = @./assets/ahu.usda@
)
{
}
```

It can also reference a specific Prim within a file, rather than the whole `defaultPrim`:

```usda
def Xform "AHU_01" (
    prepend references = @./assets/library.usda@</Equipment/AHU_Standard>
)
{
}
```

References are typically composed **immediately**, making them well suited to "single source of truth" reusable assets (equipment, furniture, standard components).

> **Note:** This project's `convert2usd` does **not** currently produce any `references`; columns, beams, and slabs are all written as independent geometry directly in USDA. The example above is purely for learning USDA syntax and does not reflect the conversion tool's actual output today.

---

<a id="usda-16"></a>

## 16. Payload

**Payload** syntax is nearly identical to Reference; the difference lies in the keyword and **whether loading is deferred**:

```usda
def Xform "ProductionLine_A" (
    prepend payload = @./assets/robot_line.usda@
)
{
}
```

- Payload content is, by default, **allowed to stay unloaded** — opening the Stage only shows where the Prim is mounted, and its internal details must be `Load()`ed separately.
- Well suited to large, not-immediately-necessary content (an entire production line, a heavy asset).
- Controlled in Python via `stage.Load(path)` / `stage.Unload(path)`.

> **Note:** Just like Reference, `convert2usd` currently produces **no** `payload` at all; this section is purely USDA syntax instruction.

---

<a id="usda-17"></a>

## 17. Inherit and Specialize (Advanced, Conceptual Overview)

Both of these are mechanisms for "sharing a base definition, then each adding on top of it," leaning more toward "templates within the same database" than Reference. This is an advanced topic — the goal here is just to build the concept.

**`class` + `inherits`:**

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

`Column_01` inherits both the current and **future** properties of `ColumnBase` (`inherits` is a live link — changing the base class affects every inheritor).

**`specializes`:**

```usda
def Xform "Column_01_Special" (
    specializes = </ColumnBase>
)
{
    custom double userProperties:widthCm = 80
}
```

`specializes` semantically means "this is a specialized version of the base type," and its strength rules differ from `inherits` (`specializes` is generally weaker, more easily overridden by other, stronger Composition arcs). For now, it's enough to remember that both `inherits` and `specializes` are "shared, and follow changes to the base" mechanisms, distinct from Reference's semantics of "pulling in an independent asset." The strength details can wait until Composition is studied in depth.

---

<a id="usda-18"></a>

## 18. Variant Set

A **Variant Set** stores a set of mutually exclusive options: a `variantSet` block defines the content, and `variants` metadata selects which one is currently active:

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

- `prepend variantSets = "capacity"` declares that this Prim has a Variant Set named `capacity`.
- `variantSet "capacity" = { "label" { ... } ... }` defines what gets layered in for each option.
- `variants = { string capacity = "standard" }` is the currently selected option.

**A BIM scenario:** column cross-section options (e.g. standard vs. reinforced):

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

> **Tip:** A Variant Set can only select one option at a time, and can swap out properties, geometry, or even an entire subtree simultaneously — well suited to expressing "the same column position, two mutually exclusive cross-section designs" in BIM.

---

<a id="usda-19"></a>

## 19. Time Samples

Besides a single default value, an Attribute can also carry a **time-varying** series of values, using `.timeSamples` syntax:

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

- The integer on the left is a time code (converted to seconds using Layer metadata's `timeCodesPerSecond`).
- The value on the right is the value at that time.
- Times that don't land exactly on a sample point are computed according to an interpolation rule (usually linear).

> **Tip:** This is particularly useful for digital twins: the same `temperature` or `installationStatus` property can replay historical state without creating a separate Prim for every point in time.

---

<a id="usda-20"></a>

## 20. List Editing (prepend / append / delete / reorder / explicit)

"List-type" fields such as `references`, `payload`, `variantSets`, `apiSchemas`, and `subLayers` are composed in USD using a **ListOp (list-editing operation)** — they are **not** simply inserted into this Layer's own array.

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

| Operation | Meaning |
| ---- | ---- |
| `prepend` | Add the value to the **front of the composed list** (relative to existing values from weaker layers) |
| `append` | Add the value to the **end of the composed list** |
| `delete` | Remove the given value from the composed list |
| `reorder` | Rearrange the order of items already present in the composed list |
| Plain `=` (explicit) | **Fully replace** the list; no longer composed with weaker layers' lists |

> **Warning:** `prepend`/`append` operate on "the list composed across all Layers," not "an insertion into this file's own array" — a much simpler idea. The same field can be `prepend`ed/`append`ed/`delete`d independently across Layers of different strength, and the final result is determined by Composition rules — you cannot assume the lines written in a single file are the final list. If any Layer uses explicit `=`, it directly overrides all weaker layers' list-editing operations on that same field.

---

<a id="usda-21"></a>

## 21. Custom BIM Attributes

OpenUSD itself has no built-in notion of "beam," "column," or "Revit Category" — these all have to be expressed through **custom attributes** (`custom`). A common teaching convention uses a prefix as a namespace:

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

The `bim:`/`revit:`/`source:` prefixes above are purely **illustrative naming conventions**, suited to small PoCs and teaching notes. OpenUSD doesn't specifically check or understand these prefixes, and they don't automatically carry full BIM semantics.

### The Namespace This Project Actually Uses: `userProperties:`

`convert2usd`'s real output uses the `userProperties:` prefix, a namespace conventionally used by the USD community for "informal, non-Schema custom attributes." Taking column conversion as an example (excerpted from the attributes actually written by `column_usd/converter.py`):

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

Points worth noting:

- Geometry-related lengths (`xformOp:translate`, `xformOp:scale`) are always in **meters**; whereas custom attributes ending in `*Cm` (`widthCm`, `bottomZCm`, ...) deliberately preserve the **original centimeter values from the source data**, so they can be cross-checked against the source. The two coexist without conflict.
- Attributes like `sourceId`, `sourceHandle`, and `sourceLayer` let every Prim be traced back to the original CAD/Revit data, which matters a lot for debugging and data auditing.

> **Warning:** A custom attribute (`custom`) is not the same as a formal **Schema**. When OpenUSD's core, or a generic viewer (e.g. a generic Hydra viewport), sees `userProperties:revitCategory = "StructuralColumn"`, it treats it as nothing more than an ordinary string attribute — it does **not** automatically trigger any "this is a structural column" logic, collision setup, or rendering rule. Getting a tool to actually "understand" BIM semantics requires a formal Typed Schema/API Schema (e.g. `UsdPhysics.CollisionAPI`), or a consuming program that reads `userProperties:*` itself and acts on it. Today, `convert2usd` remains at the "writing auditable custom attributes" stage and is not yet bound to any formal Schema.

---

<a id="usda-22"></a>

## 22. Complete BIM USDA Example

Below, the previous sections are strung together into one complete, syntactically valid BIM scene, including `Building`/`Level_01`/columns/beams/materials/transforms/Relationships/custom attributes/`displayColor`.

> **Note:** Material binding (`Material`/`rel material:binding`) here is a **teaching example** used to demonstrate USDA syntax; this project's `convert2usd` does not currently produce any materials or Relationships. For the actual output, refer to the column fragment listed in section 21.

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

**Scene tree:**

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

**Section-by-section notes:**

| Block | Description |
| ---- | ---- |
| Layer metadata | `defaultPrim = "Building"`, meter units, Z-up |
| `Materials/Concrete` | A minimal `Material`, bound by columns and beams |
| `Levels/Level_01` | A level group; a custom attribute records the level name |
| `Columns/Column_01` | `Xform` carries the transform and custom attributes; the child `Cube` carries geometry (`size=1` + `scale`, see section 9) |
| `Column_01`'s `translate.z = 1.5` | Per the section 9 formula, puts the bottom of a 3-meter column at `Z = 0` |
| `Beams/Beam_01` | Same `Xform` + child `Cube` structure; `rotateZ` reserved for rotation needs; `rel userProperties:restsOn` demonstrates a Relationship pointing back to the column |
| `rel material:binding` | Both the column and beam bind the same `Concrete` material (a Relationship, not an Attribute) |
| `primvars:displayColor` | Each `Cube` declares its own display color, with `constant` interpolation |

---

<a id="usda-23"></a>

## 23. Suggested USDA Reading Order (12 Steps)

When handed an unfamiliar USDA file, it helps to read it in the following order rather than line-by-line from the top:

1. Confirm the first line is `#usda 1.0`.
2. Read the Layer metadata parentheses: `defaultPrim`, `metersPerUnit`, `upAxis`.
3. Check for `subLayers`, and note the stacking order (earlier = stronger).
4. Find the root-level Prim that `defaultPrim` points to, and start there.
5. Look at each Prim's declaration keyword and type: `def`/`over`/`class`, `Xform`/`Mesh`/`Cube`, etc.
6. Look at Prim metadata: `kind`, `active`, `references`, `payload`, `variantSets`.
7. Look at transform properties: which `xformOp:*` exist, and the actual order in `xformOpOrder`.
8. Look at geometry-related properties: `Cube`'s `size`/`scale`, or `Mesh`'s `points`/`faceVertexCounts`/`faceVertexIndices`.
9. Look at Primvars: `primvars:displayColor` and similar visualization data, plus its `interpolation`.
10. Look at custom attributes: anything starting with `custom`, or under `userProperties:`/a project-specific namespace.
11. Look at Relationships: fields starting with `rel`, and what paths they point to.
12. Repeat steps 5-11 for each child Prim, until the whole tree has been walked.

---

<a id="usda-24"></a>

## 24. Common Mistakes

- Forgetting to put `#usda 1.0` at the very start of the file, or leaving a blank line/whitespace before it.
- `defaultPrim` pointing to a Prim name that doesn't exist, or isn't at the root level.
- Changing only `metersPerUnit` without converting the geometry values themselves to match (see the warning in section 4).
- Writing a `Cube`'s `scale` as half the target size by mistake (e.g. `0.6` mistakenly written as `0.3`, see section 9).
- Forgetting `xformOpOrder`, or having its order not match the actually intended transform order.
- `Mesh`'s `faceVertexCounts` sum not matching the length of `faceVertexIndices`, or indices out of range for `points`.
- Unbalanced `{}`, `()`, or `[]` brackets, which usually breaks parsing for the entire file.
- Treating `prepend`/`append` as "inserting into this file's own array," ignoring that they're actually cross-Layer ListOp composition semantics (see section 20).
- Mixing `token` and `string` inconsistently: enum-like values (directions, interpolation modes, etc.) should consistently use `token`.
- Forgetting to wrap file paths in `@...@` for `references`/`payload`/`subLayers`, writing them as plain `"..."` strings instead.
- Forgetting to wrap Relationship or `inherits`/`specializes` targets in `<...>`, or having the path not start with `/`.
- Treating custom attributes as formal Schemas — assuming that writing arbitrary `bim:xxx` or `revit:xxx` fields will make other tools automatically understand their semantics (see the warning in section 21).
- A typo in the Variant selection (`variants = { string setName = "..." }`) silently falls back to that Variant Set's default option, with no error message at all.
- Time Samples keys written as strings instead of numbers (time codes must be numeric).

---

<a id="usda-25"></a>

## 25. Validation Methods

After writing or editing USDA, the most basic validation is to open it once with `pxr`, confirming the syntax is correct and every Prim is present:

```python
from pxr import Usd

stage = Usd.Stage.Open("example.usda")
if stage is None:
    raise RuntimeError("Stage failed to open; check syntax errors.")

for prim in stage.Traverse():
    print(prim.GetPath(), prim.GetTypeName())
```

`Usd.Stage.Open()` returning `None` (or raising an exception, depending on version) almost always means a syntax error — most commonly mismatched brackets, a misplaced `#usda 1.0`, or a reference to a file/Prim that doesn't exist.

To dig further into whether a specific property was written correctly, query it directly:

```python
prim = stage.GetPrimAtPath("/Building/Levels/Level_01/Columns/Column_01")
if not prim.IsValid():
    raise RuntimeError("Column_01 not found in the composed Stage.")

geometry = stage.GetPrimAtPath(f"{prim.GetPath()}/Geometry")
scale_attr = geometry.GetAttribute("xformOp:scale")
print("scale:", scale_attr.Get())
```

Every conversion function in this project's `convert2usd` (`convert_columns`, `convert_slabs`, ...) **reopens** the saved output Stage right after writing it, checking one by one that the expected Prims and properties exist — a mismatch in count is treated as a conversion failure. This is the same "write it, then reopen and verify" principle applied in practice, and it's worth following when hand-writing USDA too.

---

<a id="usda-26"></a>

## 26. Closing: Quick Reference

### Syntax Cheat Sheet

| Syntax | Purpose |
| ---- | ---- |
| `#usda 1.0` | File format declaration; must be the first line |
| `( ... )` right after the file declaration | Layer metadata |
| `def Type "Name" { }` | Define a Prim |
| `over "Name" { }` | Override an existing Prim |
| `class "Name" { }` | Define an abstract base class |
| `( ... )` right after `def`/a property | Prim metadata / Attribute metadata |
| `custom <type> <name> = <value>` | Custom (non-Schema) property |
| `rel <name> = <path>` | Relationship |
| `<name>.timeSamples = { code: value, ... }` | Time-sampled data |
| `variantSet "name" = { "label" { ... } }` | Define Variant Set content |
| `prepend` / `append` / `delete` / `reorder` | ListOp list editing |

### Type Cheat Sheet

| Type | Example |
| ---- | ---- |
| `bool` / `int` / `double` | `bool active = true` |
| `string` | `string comments = "C26(120x100)"` |
| `token` | `uniform token upAxis = "Z"` |
| `asset` | `asset path = @./a.usda@` |
| `double3` / `float3` | `double3 xformOp:translate = (0, 0, 1.5)` |
| `color3f[]` | `color3f[] primvars:displayColor = [(0.6, 0.6, 0.65)]` |
| `int[]` | `int[] faceVertexCounts = [3, 3, 3]` |

### Symbol Cheat Sheet

| Symbol | Purpose |
| ---- | ---- |
| `"..."` | Ordinary string literal |
| `<...>` | Prim Path / Property Path (targets for Relationships, `inherits`, `specializes`) |
| `@...@` | Asset Path (`references`, `payload`, `subLayers`) |
| `( ... )` | Metadata block (Layer, Prim, or Attribute) |
| `{ ... }` | A Prim's properties and child-Prim body |
| `[ ... ]` | Array values or lists |

### Validation Checklist

- [ ] The first line is `#usda 1.0`, with no blank line before it.
- [ ] `defaultPrim` points to a root-level Prim that actually exists.
- [ ] All `{}`, `()`, `[]` brackets are correctly paired.
- [ ] `metersPerUnit` is consistent with the units of the actual geometry values.
- [ ] A `Cube`'s `scale` is the final edge length (when `size = 1`), not half the edge length.
- [ ] Every transformed Prim has a matching, correctly ordered `xformOpOrder`.
- [ ] A `Mesh`'s `faceVertexCounts`/`faceVertexIndices`/`points` are mutually consistent.
- [ ] Asset Paths use `@...@`, Prim Paths use `<...>`, and plain text uses `"..."`.
- [ ] The file has actually been opened with `Usd.Stage.Open()`, and `Traverse()` confirms every Prim is present.

For the full USDA/USDC/USD/USDZ format comparison and Omniverse loading behavior, return to [02_OpenUSD-Formats-and-Omniverse-Loading.en.md](./02_OpenUSD-Formats-and-Omniverse-Loading.en.md) (Traditional Chinese: [02_OpenUSD-Formats-and-Omniverse-Loading.zh_tw.md](./02_OpenUSD-Formats-and-Omniverse-Loading.zh_tw.md)).
