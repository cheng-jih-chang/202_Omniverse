# 02_OpenUSD-Formats-and-Omniverse-Loading

This document explains the common **OpenUSD** (Universal Scene Description) file extensions, how they compare with other 3D/BIM-related formats, and what conceptually happens when **NVIDIA Omniverse** actually "opens a file." It deliberately does not teach USDA syntax details (how to write Prim/Attribute/Reference) — that syntax guide is in note three. This note focuses on "how to choose a format" and "how to understand the file-loading flow."

Project root:

```text
202_Omniverse
```

**Bilingual HTML:** [02_OpenUSD-Formats-and-Omniverse-Loading.html](./02_OpenUSD-Formats-and-Omniverse-Loading.html) · **Traditional Chinese:** [02_OpenUSD-Formats-and-Omniverse-Loading.zh_tw.md](./02_OpenUSD-Formats-and-Omniverse-Loading.zh_tw.md)

USDA syntax guide (English): [03_USDA-Format-Guide.en.md](./03_USDA-Format-Guide.en.md) · (Traditional Chinese): [03_USDA-Format-Guide.zh_tw.md](./03_USDA-Format-Guide.zh_tw.md)

Related: [01_openusd-omniverse-notes.en.md](./01_openusd-omniverse-notes.en.md) and [00_Omniverse-Startup-and-Architecture.en.md](./00_Omniverse-Startup-and-Architecture.en.md)

---

## Table of Contents

1. [What OpenUSD Is](#1-what-is-openusd)
2. [A Stage Is Not a Single File](#2-stage-is-not-a-single-file)
3. [The Relationship Between OpenUSD and Omniverse](#3-openusd-and-omniverse-relationship)
4. [USD-Related Extension Comparison](#4-usd-extension-comparison)
5. [Comparison with Other Related Formats](#5-comparison-with-other-formats)
6. [How Omniverse Loads a File](#6-how-omniverse-loads-a-file)
7. [Differences When Opening Different Formats](#7-differences-opening-different-formats)
8. [Asset Resolver and Relative Paths](#8-asset-resolver-and-relative-paths)
9. [Sublayer, Reference, and Payload Loading Differences](#9-sublayer-reference-payload-differences)
10. [Loading a Payload](#10-loading-a-payload)
11. [Stage, Layer, and File Saving](#11-stage-layer-and-file-saving)
12. [This Project's Recommended File Workflow](#12-project-file-workflow)
13. [Common Loading Issues](#13-common-loading-issues)
14. [Summary and Further Reading](#14-summary-and-further-reading)

---

## 1. What Is OpenUSD

**OpenUSD** (Open Universal Scene Description, often abbreviated USD) is a scene description framework originally open-sourced by Pixar and now developed by the Alliance for OpenUSD (AOUSD). The first concept you must establish:

> **Tip:** OpenUSD is **not just a file format**. It is a system for "how multiple pieces of data compose into one world," and the file format is only one layer of it.

### Why It Is Not "Just Another .fbx"

A single model file usually only answers "what does this thing look like." OpenUSD additionally provides:

- **Scenegraph**: describes the entire world as a hierarchy of nodes.
- **Composition**: multiple files can stack and override opinions about the same object, ultimately combining into one result.
- **Lazy loading**: large scenes can load only the parts currently needed.
- **Cross-application interoperability**: the same Stage can be opened, edited, and simulated by multiple tools at once.

Taken together, these capabilities are OpenUSD's real core value; the file formats (`.usda`/`.usdc`/`.usd`/`.usdz`) are merely the means of **serializing that data to disk**.

### Core Vocabulary at a Glance

The following terms were already covered in full in note one; this section only lists the definitions for quick reference:

| Term | One-line explanation |
| ---- | ---------------------- |
| Scenegraph | The tree-shaped node structure of a scene; OpenUSD's data skeleton |
| Stage | The **fully composed** scene that the application sees |
| Prim | A node/object in the scene tree (primitive) |
| Property | The general term for data on a Prim, covering Attributes and Relationships |
| Attribute | A typed value (such as a coordinate, color, or airflow rate) |
| Relationship | A link pointing to other paths (e.g., "which pump does this sensor monitor") |
| Layer | The unit of storage and editing, typically corresponding to one `.usd`/`.usda`/`.usdc` file |
| Layer Stack | Multiple Layers stacked in strong-to-weak order |
| Composition | The overall mechanism by which multiple opinions combine into the final Stage |

### A Simple Example of Building a Scene Tree

OpenUSD's Scenegraph can organize an architectural scene by discipline. Conceptual illustration:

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

The hierarchy that this project's `202_Omniverse\convert2usd` actually produces today is closer to "floor → component type":

```text
/Building
/Building/Levels/Level_1F
/Building/Levels/Level_1F/Columns/Column_C01
/Building/Levels/Level_1F/Columns/Column_C01/Geometry
/Building/Levels/Level_1F/Slabs/Slab_S01
```

In other words: `Building → Levels → Level_XX → Columns / Beams / Slabs → individual component → Geometry`. Both organizations are valid: the first leans toward discipline-based zoning, the second toward floor-based delivery. You don't need to understand USDA's literal syntax first — being able to read what this tree describes already means you've grasped the spirit of OpenUSD's Scenegraph. For the full syntax, see [03_USDA-Format-Guide.en.md](./03_USDA-Format-Guide.en.md).

---

## 2. Stage Is Not a Single File

The most common beginner mistake is to think of "opening a Stage" as "opening a file." In reality:

> **Note:** A Stage is a **composed result**, not the raw content of one single file on disk. What you see in the Viewport may only appear after several Layers have been stacked together.

### Sources That Make Up a Stage

Conceptually, a Stage may be composed from all of the following sources at once:

- **Root Layer**: the primary file specified when opening the Stage; the starting point of the entire Layer Stack.
- **Sublayers**: other Layers declared inside the Root Layer to be stacked into the same namespace.
- **References**: external assets or Prims brought in from elsewhere.
- **Payloads**: heavyweight external assets that can be lazily loaded.
- **Session Layer**: a temporary Layer that exists only for **the current application run**, usually placed at the top (strongest) of the Layer Stack. It carries "temporary overrides for this session" — such as selection state, temporary hiding, or temporary color changes — and by default is not written back to the Root Layer on disk.

### Composition Diagram

Conceptually, think of the Root Layer as the entry point, with other opinion sources hung off it:

```text
Root Layer
├── Sublayer: Architecture
├── Sublayer: Materials
├── Reference: Structural model
└── Payload: Large equipment model
        ↓
    Composed Stage
```

```mermaid
flowchart TD
    SESSION[Session Layer<br/>Temporary overrides, not saved to disk] --> STAGE[Composed Stage<br/>The final world the app sees]
    ROOT[Root Layer<br/>e.g. 1F_building-columns.usda] --> STAGE
    SUB1[Sublayer: structure.usdc] --> STAGE
    SUB2[Sublayer: operations.usda] --> STAGE
    REF[Reference: external asset] --> STAGE
    PAYLOAD[Payload: heavy asset, loadable/unloadable] --> STAGE
```

Plain-text fallback diagram:

```text
Session Layer (temporary override, strongest, not saved)
        │
        ▼
Composed Stage ◄── Root Layer (main file specified at open time)
        ▲          ├── Sublayer A
        │          └── Sublayer B
        ├── Reference (external asset, introduces new paths)
        └── Payload (heavy asset, can be Loaded/Unloaded)
```

> **Key:** Remember this sentence — "A Layer is a source of opinions; a Stage is the composed result." The Root Layer is one entry point into the Stage, not proof that all content lives in a single file. When the picture doesn't match your expectations, the first question to ask is always: "Which Layers were stacked to produce this result?" — not "What is written in this file?"

---

## 3. The Relationship Between OpenUSD and Omniverse

This is the single most important — and most easily confused — point in this note:

> **Warning:** **OpenUSD ≠ Omniverse**. OpenUSD is an open scene description specification/library that any tool can implement; Omniverse is NVIDIA's **product and platform** built on top of OpenUSD. They are different levels of abstraction and cannot be used interchangeably.

### How Their Roles Differ

| Item | OpenUSD | Omniverse |
| ---- | ------- | --------- |
| Nature | Open scene description specification/library (the `pxr` family of APIs) | NVIDIA's platform and application ecosystem (Kit, App, Connector) |
| License and governance | Open standard led by the Alliance for OpenUSD (AOUSD) | NVIDIA's commercial products and toolchain |
| Vendor lock-in | None; supported by Autodesk, Apple, Adobe, and others | Tied to NVIDIA's Kit framework and related tools |
| What you get | Core capabilities: Stage, Layer, Composition, Schema | The above capabilities **plus** application-layer features such as rendering, simulation, and collaboration |

### What Omniverse Adds on Top of OpenUSD

OpenUSD alone only gives you the rules for "how data composes"; Omniverse additionally provides the **runtime environment and tooling**:

- **RTX rendering**: a real-time ray-traced Viewport that visualizes Stage content.
- **Physics simulation**: interprets USD physics-related Schemas (Collision, Rigid Body, etc.) via PhysX.
- **Kit framework**: an Extension-based application development platform; `my_company.my_usd_composer` is built on it.
- **Multi-user collaboration**: multiple users/tools contributing opinions to the same Stage at once (Live Session and related mechanisms).
- **Digital twin applications**: extends OpenUSD's composition capabilities to real-time operational data, sensor streams, and similar scenarios.

### This Project's File Flow

```mermaid
flowchart LR
    JSON[BIM JSON<br/>202_Omniverse\JSON] --> CONVERT[convert2usd<br/>202_Omniverse\convert2usd]
    CONVERT --> USDA[USDA output<br/>202_Omniverse\convert2usd\output]
    USDA --> COMPOSER[my_company.my_usd_composer<br/>Kit App]
    COMPOSER --> VIEW[Viewport inspection/verification]
```

Plain-text version:

```text
BIM JSON (202_Omniverse\JSON, units in cm)
        │
        ▼
convert2usd (202_Omniverse\convert2usd, Python conversion tool)
        │  Columns/Beams/Slabs → Z-up, meters, userProperties:* attributes
        ▼
USDA output (202_Omniverse\convert2usd\output\*.usda)
        │
        ▼
my_company.my_usd_composer (Kit App, File → Open to open the USDA)
```

`convert2usd` is a **Python project independent of Omniverse**; it only depends on OpenUSD's `pxr` library to write out USDA, and it does not need the Omniverse Kit runtime. My USD Composer is the Omniverse-side component responsible for "opening the file, rendering, viewing." This is a concrete example of how the division of labor between OpenUSD and Omniverse actually looks.

---

## 4. USD-Related Extension Comparison

The four extensions `.usd`, `.usda`, `.usdc`, and `.usdz` are frequently used interchangeably, but their meanings differ.

> **Tip:** Before picking an extension, ask yourself: "Do I need human-readable, extremely fast read/write, or packaged delivery?" Those three goals map to USDA, USDC, and USDZ respectively. `.usd` is a deliberately ambiguous generic extension.

| Extension | Internal representation | Human-readable | Read/write performance | Directly editable and savable | Typical use | Notes |
| --------- | ------------------------ | --------------- | ------------------------ | -------------------------------- | ------------ | ----- |
| `.usda` | ASCII plain text (USD Text Format) | High | Medium/low (slower for large geometry) | Yes, a text editor is enough | Learning, debugging, version control, manual review after programmatic generation | Good for Git diff/code review |
| `.usdc` | Crate binary format (USD Crate) | No, binary | High, supports efficient random access | Must be saved back via the USD API; cannot be edited with a text editor | Production-scale geometry, production assets | Files are usually smaller and open faster |
| `.usd` | **Not fixed**: may be text, may be binary Crate | Depends on actual content | Depends on actual content | Depends on actual content | Generic exchange extension | Applications determine the actual format by **inspecting file content**, not by the extension itself |
| `.usdz` | Uncompressed ZIP package containing one or more Layers and dependent resources (textures, etc.) | No, it is a packaging format | Depends on content | Generally considered **not easily editable in place** once packaged; most tools unpack first | Delivery, sharing, AR viewing | It is a **packaging format**, not a new set of scene-modeling rules; the internal semantics are still OpenUSD |

### Clarifying Common Misconceptions

- `.usd` does not mean "always text" or "always binary" — it is a deliberately flexible generic extension, and the actual format is determined by the file's content (magic header) and the registered File Format Plugin.
- `.usdz` does not invent a new set of Stage/Prim/Composition rules; it simply packages existing USD data and its dependent resources into a single distributable file.
- USDC is not automatically "better" than USDA; USDA has advantages in collaboration, review, and teaching that USDC cannot offer — the two are complementary, not a replacement for one another.

---

## 5. Comparison with Other Formats

OpenUSD is often compared with OBJ, FBX, glTF, GLB, and IFC. Here the differences are listed neutrally — **no single format can fully replace the others**, since they were originally designed for different purposes.

| Format | Primary design purpose | Scenegraph/hierarchy | Materials | Animation/skeleton | Composition (layered composition) | BIM/construction semantics |
| ------ | ----------------------- | ---------------------- | --------- | -------------------- | ------------------------------------- | ----------------------------- |
| OBJ | Lowest common denominator for geometry exchange | Almost none, just a geometry list | Requires a companion `.mtl`, simple functionality | Not supported | Not supported | Not supported |
| FBX | Asset exchange between DCC/game pipelines | Yes, supports node hierarchy | Supported, with fairly complete material info | Supported, including skeletal animation | Not supported (primarily a single file) | Not supported |
| glTF | Efficient, real-time rendering/web-transmission scene exchange | Yes, JSON-described node hierarchy | Supports PBR materials | Supports animation and skinning | Not supported | Not supported |
| GLB | **Single binary package** version of glTF | Same as glTF | Same as glTF | Same as glTF | Not supported | Not supported |
| IFC | Neutral data exchange for the openBIM building/construction domain | Yes, includes architectural-domain hierarchy | Limited | Essentially not supported | Not supported (traditionally single-model exchange) | **Strong** — natively has semantics for walls, doors, materials, property sets, classifications, etc. |
| OpenUSD | Layered collaboration, composition, and cross-application interoperability for large scenes | Yes, and composable across files | Supported (`UsdShadeMaterial`) | Supported (time-sampled Attributes) | **Strong**, this is a core capability | **Not native**, requires custom Schemas/Attributes to add it |

### One Point Especially Important for This Project

> **Note:** OpenUSD has **no native** complete IFC/Revit BIM semantics (e.g., standardized property sets, classification systems, construction-domain relationships). This project currently uses the custom attribute namespace `userProperties:*` to carry information from BIM JSON (`sourceId`, `columnMark`, `baseLevel`, `revitCategory`, etc.) onto OpenUSD Attributes. This is a **project-specific mapping**, not an official OpenUSD standard BIM Schema.

Consequently, the "BIM JSON → convert2usd → USDA" pipeline is essentially **re-expressing** IFC/Revit-style construction data as OpenUSD Prims/Attributes, rather than having OpenUSD automatically understand IFC semantics.

---

## 6. How Omniverse Loads a File

This section breaks "opening a USD file" into conceptual steps. The following flow is a **simplified conceptual model** meant to build intuition — it is not a line-by-line description of Omniverse's/OpenUSD's internal implementation.

> **Tip:** As you read this section, imagine you're tracing everything that happens between `File → Open` and the moment the model appears on screen.

### The 14-Step Conceptual Flow

1. The user runs `File → Open` in My USD Composer, or the application specifies a file to open at launch.
2. The USD-related Extension inside the Kit App (`omni.usd`) calls `Usd.Stage.Open()`, handing the file path to OpenUSD.
3. OpenUSD first determines **which Root Layer** this is — the starting point of this composition.
4. The **Asset Resolver** steps in and resolves the path the user gave (which may be relative, use `@...@` syntax, or use search paths) into an actual readable location.
5. Based on the extension and file content, the appropriate **File Format Plugin** is chosen (the USDA text parser, the USDC Crate reader, or the USDZ ZIP unpacker).
6. The raw content of the Root Layer is read in, parsing out which PrimSpecs this Layer declares (not yet composed — just "what this file itself wrote").
7. The list of **Sublayers** declared in the Root Layer is scanned (if any exist).
8. For each Sublayer path, the location is again resolved via the Asset Resolver, its content is read recursively, and it is added to the Layer Stack one by one.
9. The **strong-to-weak order of the Layer Stack** is arranged according to the rules (conceptually: opinions that are earlier/stronger win in the later composition stage).
10. Each layer's PrimSpecs are scanned to build a preliminary **Composition structure** — at this point References/Payloads are still just a "pending list of references"; their content has not yet been expanded.
11. For each **Reference**, the target asset path is resolved via the Asset Resolver, its content is read in, and it is attached under the specified Prim path (which may recursively trigger that asset's own Sublayers/References).
12. For each **Payload**, the current Load Rules are checked first: only Payloads that need to be loaded actually have their content read; the rest only get an "unloaded" placeholder node.
13. All of the above opinions are composed according to the composition rules into the final result, determining which Attribute values and which sub-hierarchies each Prim ultimately shows — this is the **Composed Stage** the user finally sees.
14. Hydra (the render delegation layer) reads the geometry, material, and lighting data from the Composed Stage and hands it to a renderer such as RTX to draw the picture; afterward, any interaction (switching a Variant, loading a Payload, editing an Attribute) triggers a partial recomposition rather than a full re-read of the file.

### Flowchart

```mermaid
flowchart TD
    A[User: File - Open] --> B[Usd.Stage.Open]
    B --> C[Determine Root Layer]
    C --> D[Asset Resolver resolves path]
    D --> E[Select File Format Plugin]
    E --> F[Read Root Layer PrimSpecs]
    F --> G[Scan Sublayers list]
    G --> H[Recursively read each Sublayer]
    H --> I[Arrange Layer Stack strong/weak order]
    I --> J[Build preliminary Composition structure]
    J --> K[Expand References]
    K --> L[Check Payload load rules]
    L --> M[Compose the Composed Stage]
    M --> N[Hydra render delegation]
    N --> O[RTX Viewport displays image]
```

Plain-text fallback diagram:

```text
User opens main.usda
        ↓
Resolve file and asset paths
        ↓
Open Root Layer
        ↓
Read Sublayer/Reference/Payload
        ↓
Compose Layer Stack and Prim opinions
        ↓
Build Composed Stage
        ↓
Stage Tree displays Prims
        ↓
Viewport/Physics/Extensions consume Stage data
```

A more detailed pipeline:

```text
File → Open
  │
  ▼
Usd.Stage.Open()
  │
  ▼
Determine Root Layer ──► Asset Resolver resolves path ──► Select File Format Plugin
  │
  ▼
Read Root Layer PrimSpecs
  │
  ▼
Scan Sublayers ──► Recursively read each Sublayer ──► Arrange Layer Stack strong/weak order
  │
  ▼
Build Composition structure
  ├── Expand References (read in external assets)
  └── Check Payload load rules (Loaded / Unloaded)
  │
  ▼
Compose the Composed Stage
  │
  ▼
Hydra render delegation → RTX Viewport displays image
```

> **Key:** "Loading a file" is not a single one-shot action — it is a whole pipeline of "resolve path → pick format → read Layer → stack Sublayers → expand References → check Payloads → compose → render." If any step along the way goes wrong (path, format, units, load rules), the result may "look wrong with no clear error message."

---

## 7. Differences When Opening Different Formats

Although it's always "opening a file," what actually happens differs noticeably by format.

| Format | Main behavior when opened | Impact on the user |
| ------ | --------------------------- | --------------------- |
| USDA | Parses text syntax line by line, builds PrimSpecs | Open time grows roughly linearly with file size; can be debugged directly against a text editor |
| USDC | Reads via memory-mapped access in Crate format, supports random access | Large geometry generally opens faster and uses less memory, but cannot be inspected with a text tool at all |
| `.usd` (internal format unspecified) | The application first detects the actual content, then dispatches to the matching File Format Plugin | Users cannot judge performance/readability from the extension alone — they must know the actual internal format |
| USDZ | First unpacked as a ZIP container to extract the internal Root Layer and dependent resources, then goes through the normal USD open flow | Opening incurs an extra unpacking cost; generally treated as a delivery format, not a repeatedly-editable working file |
| Non-USD formats (OBJ/FBX/glTF/IFC, etc.) | **Not** natively read by OpenUSD as a Layer; must first be converted or imported into USD data via a matching Importer/Converter Extension | This is "importing," not "opening" — only the converted data enters the Stage; the original file's layering/composition semantics are not preserved |

> **Note:** For non-USD formats, "opening" is really "import first, then generate corresponding USD Prims," which is fundamentally different from directly opening `.usda`/`.usdc`/`.usd`/`.usdz`, which natively goes through the composition pipeline. This project's `convert2usd` plays exactly this "convert first, then hand off to Omniverse to open" role — except it performs the conversion outside Omniverse, as a standalone Python process.

---

## 8. Asset Resolver and Relative Paths

The **Asset Resolver** is the mechanism OpenUSD uses to turn "a path string" into "an actual readable location." It is especially important when Reference, Payload, or Sublayer declarations use relative paths.

### The `@...@` Syntax

In USDA, asset paths are conventionally written between `@` symbols. Relative paths are usually relative to **the Layer that owns that asset path** — do not treat it as an ordinary string:

```usda
def Xform "Building" (
    prepend references = @./models/building.usdc@</Building>
)
{
}
```

This means: compose the `/Building` Prim from `./models/building.usdc` into the current `Building` Prim. See [03_USDA-Format-Guide.en.md](./03_USDA-Format-Guide.en.md) for the complete syntax.

The important point is that this relative path is **not relative to the user's current working directory**; rather:

> **Tip:** By default, a relative path is relative to **the location of the Layer file that references it**, not the Root Layer of the currently opened Stage, and not the directory the program is running from.

### Why This Is Easy to Get Wrong

If you move a USDA file from `202_Omniverse\convert2usd\output\` to another folder, but it internally references `./assets/ahu.usdc` using a relative path, the Asset Resolver will recompute the relative path based on **the file's new location** — if the `assets` folder did not move along with it, the reference will fail to resolve.

Common resolution outcomes:

| Situation | Resolver behavior |
| --------- | -------------------- |
| Relative path, target file exists at the expected location | Resolves and reads normally |
| Relative path, target file does not exist | The Reference/Payload/Sublayer fails to resolve, usually producing a warning in Composition or the Console |
| Absolute path | Used directly, unaffected by file moves, but loses portability |
| Search path (depends on environment configuration) | Looked up according to the application's or resolver's configured search order; behavior varies with configuration |

> **Note:** This project's current USDA output is mostly single-file (columns/beams/slabs are each output separately, with no cross-file References yet), but as soon as asset files start being split apart, folder structure and relative-path strategy must be planned carefully — otherwise moving the project can easily break every reference.

---

## 9. Sublayer, Reference, and Payload Loading Differences

These three are often discussed together because they are all mechanisms for "bringing other data into the current Stage," but their loading behavior differs. See note three for full syntax examples; here we only compare the concepts and loading timing.

| Mechanism | Primary use | Namespace behavior | Loading timing | Can be lazily loaded |
| --------- | ------------- | --------------------- | ----------------- | ----------------------- |
| Sublayer | Stacking discipline-specific/override data within the same namespace | Usually shares the same path space | Loaded together with the Layer Stack, as soon as the Root Layer is opened | No, it's part of basic composition |
| Reference | Bringing an external asset/Prim in under a new path | Can be brought in under a new Prim path | Generally expanded and read during the composition stage | No (no built-in load/unload toggle) |
| Payload | Attaching a "heavyweight" external asset into the scene tree | Similar to Reference | Determined by Load Rules; only a placeholder node is created when unloaded | **Yes**, this is its biggest difference from Reference |

### A Simple Mental Model for the Three

```text
Sublayer  = Multiple layered opinions about the same world (like stacking transparent overlays)
Reference = "Hanging" an external asset into a new spot in the scene tree (like inserting a linked component)
Payload   = Much like Reference, but with an added switch: "attach the slot now, load the content later"
```

> **Key:** To decide which one to use, ask: "Is this a layered opinion about the same world?" Yes → Sublayer. "Is this an external asset meant to be reused?" Yes, and it's not large → Reference. "Is this very heavy, and I don't want to load it all upfront?" Yes → Payload.

---

## 10. Loading a Payload

The core reason Payload exists is **lazy loading**, so it has a state concept that Reference does not:

- **Loaded**: the content the Payload points to has been read and composed into the Stage; the Viewport can show the actual geometry.
- **Unloaded**: the scene tree still contains this Prim's location and basic information, but the internal detail content has not yet been read, and it generally does not appear in the rendered image.

### Why This Matters for Large Scenes

Imagine a factory with dozens of production lines, each a heavyweight asset attached via a Payload:

- All Loaded: open time and memory usage grow significantly with scene size.
- Only Loading the few lines currently being viewed/simulated: opening is fast, memory usage is low, and the remaining lines still "know where they are" in the scene tree, ready to load when needed.

> **Tip:** Think of an Unloaded Payload as "the map shows this building's outline and location, but the interior fit-out details haven't been brought in yet." Only when you actually need to look inside is the content "brought in" (loaded).

### Operating at a Conceptual Level

At the `pxr` API level, loading and unloading roughly correspond to load-related methods on `Usd.Stage` and Load Rules settings (e.g., specifying which paths to load, loading everything, or keeping everything unloaded). The specific method names and parameters are syntax details; if you need to operate this directly, it's best to read the official `pxr` API documentation alongside the examples in note three. This note only establishes the concept that "Loaded/Unloaded are two distinct states."

---

## 11. Stage, Layer, and File Saving

"Saving" is a bit more complex in OpenUSD than in a typical application, because a single Stage may involve multiple Layers behind the scenes.

### Edit Target

When you make a modification on the Composed Stage (e.g., change an Attribute's value), that modification must actually be written into **some specific Layer** — the setting that determines "which Layer the current edit gets written to" is the **Edit Target**.

> **Note:** If the Edit Target is not set to the Layer you think it is, your edit might get written into the Session Layer (which is not saved to disk), or into some Sublayer you didn't intend to modify, instead of the Root Layer you expected.

### The Difference Between Save Stage and Save Layer

| Action | Behavior |
| ------ | -------- |
| Save Layer (save a single Layer) | Writes only the changes in that specific Layer back to its own corresponding file |
| Save Stage (save the whole Stage) | Conceptually walks through every Layer in the current Layer Stack that has a corresponding file path and unsaved changes, saving each one in turn |

The shared precondition for both: **only Layers that already have an actual file path can be saved.**

### Anonymous Layers

- The Session Layer is, by default, a kind of anonymous Layer: it exists in memory and has **no corresponding path on disk**.
- An anonymous Layer cannot be "Saved" — because Save requires a target file path. To preserve the content of an anonymous Layer, you generally need to "Export" it into a named file, or merge/flatten its content into another Layer that has a path.

> **Key:** If your changes seem to have "disappeared," check two things first: one, whether the Edit Target points to the Session Layer or another anonymous Layer; two, whether you actually performed a save action, or were only looking at a temporary result on the in-memory Composed Stage.

---

## 12. This Project's Recommended File Workflow

Combining the previous sections, here is this project's currently practical and recommended file workflow:

```mermaid
flowchart LR
    A[BIM JSON<br/>202_Omniverse\JSON] --> B[Validate schemaVersion / unit]
    B --> C[convert2usd conversion<br/>202_Omniverse\convert2usd]
    C --> D[USDA output<br/>202_Omniverse\convert2usd\output]
    D --> E[Inspect directly with pxr<br/>or open with My USD Composer]
    E --> F[Viewport review and verification]
```

Plain-text version:

```text
BIM JSON (202_Omniverse\JSON)
        │  Units in cm, schemaVersion must match
        ▼
Validate input (built into the converter: schemaVersion, unit, required fields)
        │
        ▼
convert2usd conversion (202_Omniverse\convert2usd)
        │  Columns/Beams/Slabs → Z-up, meters, userProperties:* attributes
        ▼
USDA output (202_Omniverse\convert2usd\output\*.usda)
        │
        ├── Open directly with pxr (Python), Traverse to inspect
        │
        └── Open and view with My USD Composer (File → Open)
```

### The Role of Each Format in This Workflow

- **USDA**: currently `convert2usd`'s only output format, and the stage best suited for learning, debugging, version control, and manual inspection.
- **USDC**: once geometry counts or attribute counts grow substantially and files become large and slow to open, converting production assets to USDC could be considered; this is a **possible future optimization direction** that the converter has not yet implemented.
- **USDZ**: if models eventually need to be delivered to parties who can't conveniently install the full Omniverse/USD toolset (e.g., mobile AR viewing), USDZ is a suitable packaging target; the project has no such delivery requirement today.

> **Warning:** Don't make up concrete performance multipliers for any format just because they "sound faster" (e.g., "USDC is 10x faster than USDA"). Actual performance differences depend on scene scale, geometry complexity, hardware, and I/O environment. This note deliberately uses only relative wording like "generally faster/uses less memory" to avoid giving unmeasured, potentially misleading numbers.

### The Converter's Currently Known Limitations

When writing about the workflow, always keep in mind the actual capability boundary of `202_Omniverse\convert2usd` today:

- Only handles three component types: **Column, Beam, and Slab**.
- Input units are fixed at **centimeters (cm)**; output is always converted to **meters, Z-up**.
- BIM attributes are always written into Attributes under the custom `userProperties:*` namespace.
- Currently **does not** generate Materials, References, Payloads, or Variants — components are independent of one another, with no cross-file references.

Before loading or debugging, confirm whether the USDA you're looking at is in fact within the capability range described above — this avoids chasing a feature "the converter simply hasn't built yet."

---

## 13. Common Loading Issues

Below are the loading issues most commonly encountered in practice, and the ones most likely to eat up debugging time.

### 1. Extension Doesn't Match Actual Content

Renaming a file to `.usda` when its content is actually binary Crate (or vice versa) — some tools may still detect the format from content and open it correctly, but the safer practice is to keep the extension consistent with the actual format, rather than relying on "guessing" behavior.

### 2. References/Payloads/Sublayers Break After Moving the Project

As described in section 8, relative paths are relative to **the location of the Layer file that references them**. Moving the main file without moving the referenced asset folder will cause resolution to fail.

### 3. Asset Resolver Search Paths Not Configured Correctly

If a project switches to using search paths instead of plain relative paths, and the search path configuration isn't adjusted when moving to a different machine or environment, resolution will also fail.

### 4. Inconsistent Up Axis (Y-up/Z-up Mixed Up)

If source data is Y-up but the target Stage is set to Z-up (or vice versa) without the corresponding axis conversion, the model will appear "fallen over" or "lying flat." This project's converter always outputs Z-up; connecting other Y-up source assets requires extra axis-conversion handling.

### 5. Inconsistent Units (cm/mm/m Mixed Up)

Changing only the `metersPerUnit` metadata does not automatically rescale coordinate values already written to disk; if the source is centimeters but the conversion factor was forgotten, the model ends up "gigantic" or "tiny."

### 6. Forgetting `defaultPrim`

When a Stage lacks a correct `defaultPrim`, some scenarios that bring this Stage in via Reference/Payload may fail to find the expected root node, causing the reference to attach in an unexpected place.

### 7. Payload Not Loaded, Scene Looks "Empty"

As described in section 10, an Unloaded Payload shows no content, even though its Prim location still exists. This is easily mistaken for "the file is broken" or "the conversion missed a component," when it's actually just not loaded yet.

### 8. Cross-Platform Case-Sensitivity and Path-Separator Issues

Windows is case-insensitive for paths, but some cross-platform workflows/version-control systems may be case-sensitive; inconsistent folder/file name casing can cause resolution failures in a different environment.

### 9. Treating USDZ as a Directly Editable Working File

USDZ is a packaging format; the normal workflow is "unpack to edit, then repackage after editing" — it is not recommended as the daily, continuously edited primary file.

### 10. Seeing Garbled Text When Opening USDC in a Text Editor

USDC is a binary format — this is expected behavior, not file corruption. You need a USD-related tool (such as `usdcat`, the `pxr` API, or an inspection tool inside Omniverse) to examine the content in a readable way.

### 11. Circular References (A References B, B References A)

This should be avoided in principle; if it happens, the composition stage may end up unresolvable or exhibit undefined behavior. When designing asset structure, keep reference direction one-way and avoid circular dependencies.

### 12. Warnings Caused by Custom Attribute Namespaces

A custom namespace attribute like this project's `userProperties:*`, if the tool in use has no matching Schema/UI support, may simply show up as an "unknown Custom Attribute" when opened, or produce a note in the Console — this is normally expected; the tool just has no special presentation for that namespace, and the data itself remains fully intact in the Layer.

### 13. Layer Muted or Sublayer Order Changing the Override Result

If a Sublayer is Muted, its opinions temporarily stop participating in Composition; the order of Sublayers in the list also changes which opinions are stronger, causing the same Prim Path to show a different final result.

### 14. Reference Pointing to a Nonexistent Prim/Invalid Prim Path

A mistyped reference path, a deleted target Prim, or a Prim name with illegal characters/a name collision after sanitization can all cause Reference expansion to fail or content to go missing.

### 15. Missing Plugin/Importer, Missing Textures, Insufficient Permissions

Opening a non-USD source without a matching Importer/Connector means the conversion simply doesn't happen; invalid texture asset paths, insufficient file permissions, or unavailable network assets can also result in "the Stage opens but the Viewport doesn't show the expected image."

### 16. Edits Written to the Wrong Edit Target

Changes are visible on screen but disappear after saving — a common cause is the Edit Target pointing to the Session Layer or another unintended Layer. Also see: the Stage opens successfully with no visible geometry, or the Stage Tree is populated but the Viewport is blank — usually you need to go back and check units, axis orientation, Payload state, Mute state, and material/display settings.

> **Tip:** When you hit "the picture is wrong but there's no clear error message," check in this order: path resolution → format detection → units/axis → Payload load state → Edit Target/save state. These five cover nearly all of the issues listed in this section.

---

## 14. Summary and Further Reading

### Key Takeaways

- **OpenUSD ≠ Omniverse**: OpenUSD is an open scene description specification/library; Omniverse is NVIDIA's platform and application ecosystem built on top of it (RTX, physics simulation, Kit, collaboration, digital twins).
- OpenUSD is a **composition system**, not just a model file format; a Stage is the composed result, and a Layer is a source of opinions.
- OpenUSD has **no native** complete IFC/Revit BIM semantics; this project moves BIM data through the custom `userProperties:*` attribute namespace, which is a project-specific mapping, not an official standard.
- `.usda`/`.usdc`/`.usd`/`.usdz` each have a clear role: text-readable, binary-efficient, generic-and-unspecified, and packaged-for-delivery.
- OBJ, FBX, glTF, GLB, IFC, and OpenUSD were each designed for a different original purpose — **no single format can fully replace the others**.
- Loading a file in Omniverse is a pipeline: resolve path → detect format → read Layer → stack Sublayers → expand References → check Payload load rules → compose → render.
- Sublayer leans toward "layered opinions of the same world," Reference leans toward "attaching an external asset," and Payload is "a Reference that can be lazily loaded."
- The Edit Target determines which Layer your edits actually get written into; anonymous Layers (such as the Session Layer) cannot be saved directly.
- This project's file workflow: BIM JSON → validation → `convert2usd` → USDA → inspect with `pxr` or open with `my_company.my_usd_composer`.

### Quick Format-Selection Table

| Your current goal | Recommended format |
| -------------------- | --------------------- |
| Learning OpenUSD, reading along with the syntax | USDA |
| Need Git code review/diff | USDA |
| Large geometry volumes, formal production use | USDC (this project has not implemented this output yet) |
| Delivering to mobile/AR viewing or external sharing | USDZ (this project has no such need yet) |
| Unsure, just generic exchange | `.usd` (but be clear about the actual internal format) |

### Loading Checklist

When a USD file doesn't open as expected, check in this order:

- [ ] Whether the path resolved correctly (relative to which Layer?)
- [ ] Whether the extension matches the actual internal format
- [ ] Whether units (`metersPerUnit`) and coordinate values have been converted consistently
- [ ] Whether the Up Axis (Y-up/Z-up) matches the source data
- [ ] Whether the needed Payload is already Loaded
- [ ] Whether the Edit Target points to the Layer you expect
- [ ] Whether a Save was actually performed (rather than just being visible on the in-memory Composed Stage)
- [ ] Whether a custom Attribute (such as `userProperties:*`) is simply missing tool-side display support, rather than the data being lost

### Further Reading

For the complete USDA syntax guide (how to write Prim, Attribute, Reference, Payload, and Variant), see: [03_USDA-Format-Guide.en.md](./03_USDA-Format-Guide.en.md).

---

*This note focuses on format comparison and conceptual understanding of the loading flow, serving as a bridge between USDA syntax details (note three) and the Omniverse startup architecture (note zero).*
