# 01_openusd-omniverse-notes

An OpenUSD and NVIDIA Omniverse core-concepts primer for BIM / building-software engineers. Official terms stay in English; concepts are explained for engineers coming from BIM. BIM analogies help understanding but are not one-to-one equivalents.

Project root:

```text
202_Omniverse
```

**Bilingual HTML:** [01_openusd-omniverse-notes.html](./01_openusd-omniverse-notes.html) · **Traditional Chinese:** [01_openusd-omniverse-notes.zh_tw.md](./01_openusd-omniverse-notes.zh_tw.md)

---

## 1. OpenUSD overview

### What is OpenUSD?

**OpenUSD** (Universal Scene Description) is an open-source **scene description framework** created by Pixar and widely adopted across industry. It does more than define how geometry is stored on disk: it defines how scenes are **composed, overridden, reused, lazily loaded, and exchanged across applications**.

For engineers used to BIM workflows, a better starting point is to think of OpenUSD as a “programmable, layered, reusable description of a project world,” not just another import/export model container. You care not only about what meshes look like, but also about who can override what, which discipline owns which layer, and how operational state is stacked on design data.

If you treat OpenUSD as “just another `.fbx` / `.obj`,” you underestimate its core value. OpenUSD is closer to:

- A scene **composition engine**
- A **layered collaboration** system for large scenes
- An asset reuse and variant management mechanism
- A shared semantic layer for simulation, digital twins, and cross-tool exchange

### Why is it more than a file format?

A typical 3D file mainly answers: “What does this model look like?”
OpenUSD also answers:

- How do multiple disciplines (architecture, structure, MEP, operations) **stack opinions**?
- How can the same equipment asset be **reused** across projects?
- How can a large factory load only the regions needed right now?
- How can design options, LOD, and material choices switch inside one asset?
- How can geometry, materials, physics, and sensor relationships coexist in one Stage?

In other words, a file format cares about “how to serialize a blob of data”; OpenUSD cares more about “how multiple opinions compose into one coherent world.” That is why it can support film shot assembly, factory digital twins, and cross-software collaboration: the scene is not a one-shot baked deliverable, but a living structure that can keep being edited, overridden, and recomposed.

### How does Omniverse use OpenUSD?

**NVIDIA Omniverse** uses OpenUSD as its core scene semantics and collaboration foundation. Apps, Extensions, simulators, and connectors can read and write the same USD data, composing worlds that support real-time preview, collaboration, and simulation in the Kit environment. For BIM and digital twins, that means Revit / IFC / factory models can enter the same Stage, then receive operations, sensing, and physics layers on top.

In practice, think of Omniverse as a “tool ecosystem that runs around an OpenUSD Stage.” Different roles do not need to share one proprietary file format to collaborate on shared semantics: architects care about space and appearance, MEP engineers about equipment and systems, simulation engineers about collision and rigid bodies, and operators about live state. Those opinions can live on different Layers and still compose into one observable world.

### Value for BIM, factories, robotics, simulation, and digital twins

| Domain | Value OpenUSD brings |
| ------ | -------------------- |
| BIM | Per-discipline Layers, equipment reuse, parametric attributes, unified coordinates and units |
| Factories | Layered large scenes, Payload lazy loading, Instancing for repeated equipment |
| Robotics | Equipment asset References, paths and relationships, physics collision |
| Simulation | Collision / Rigid Body, material and gravity semantics |
| Digital twins | Operations attributes, sensor relationships, live-state overrides, cross-system interchange |

These domains look different on the surface, but their underlying needs overlap heavily: trustworthy spatial structure, queryable engineering attributes, extensible associations, and the ability for many people and tools to contribute data at once. OpenUSD is not a single-industry format; it is scene semantics that architecture, manufacturing, robotics, and simulation can share. For teams moving from Revit toward digital twins, that means you do not have to abandon BIM knowledge—you remap “project, link, family, parameter, option” onto Stage, Layer, Prim, Attribute, Variant, and related concepts.

### Composed Stage vs a single imported model

Importing one complete model usually yields a static scene that is hard to collaborate on in layers.
A **composed Stage** is the result of Root Layer, Sublayer, Reference, Payload, Variant, Session-layer override, and related mechanisms synthesizing in real time. What an application “sees” is the composed world, not the raw text of a single file.

That difference changes how you work. If you only “export one package and re-import,” every change feels like rebuilding a delivery package. With Stage composition thinking, an architecture update can replace only the architecture layer, an equipment-library update can replace only the Reference source, and operations state can keep writing into an operations layer. A digital twin that stays alive over time depends on this ability to update locally—not on repeatedly overwriting one giant monolithic file.

### Mental model (remember this)

```text
Stage = the fully composed world
Layer = a data layer that stores scene opinions
Prim = an object in the scene tree
Property = data owned by a Prim
Attribute = a typed value
Relationship = a link from a Prim to other objects
```

> **Key point:** Stage is the “result”; Layer is the “source of opinions”; Prim / Property is “what exists in the world.” Learn these three layers first, and Composition will start to make sense.

---

## 2. Scene structure

### Stage

A **Stage** is the **fully composed scene** an application sees. It may be assembled from:

- Root Layer
- Sublayers
- References
- Payloads
- Variants
- Session-layer overrides

**BIM analogy:** Imagine a main Revit Project that links architecture, structure, and MEP models, plus local overrides and design options. What you see on screen is the “composed project world,” not the raw contents of a single `.rvt` file. An OpenUSD Stage plays a similar role, but with clearer, programmable composition rules that can be shared across applications.

While learning, deliberately separate two ideas: what opinions are “written in files,” and what result the Stage “finally composes.” Beginners often mix these up, then get stuck on Reference, Payload, and Variant. When you see a factory on screen, ask first: which Layers produced this result? Which assets were referenced in? Which overrides are local?

### Prim

A **Prim** (primitive) is a node / object in the scene tree. Each Prim has a path, forming parent–child hierarchy and namespace.

Common type concepts:

| Type | Description | Examples |
| ---- | ----------- | -------- |
| Typed Prim | Has an explicit type (Schema) | Mesh, Xform, Camera |
| Grouping Prim | Mainly for organizing hierarchy | `/Factory/Building` |
| Geometry Prim | Carries geometry | Mesh, Cube, Sphere |

Example hierarchy:

```text
/Factory
/Factory/Building
/Factory/Building/Floor_01
/Factory/Building/Floor_01/AHU_01
```

**BIM analogy:** Prim paths are like levels in the Project Browser; `AHU_01` is like a Family Instance, and its parents are like a floor or system group.

Good namespace habits greatly reduce later collaboration cost. Organize factories, buildings, floors, systems, and equipment with stable, predictable hierarchy; avoid flattening everything under the root. Paths are not just display names—they are Relationship targets, query keys, and anchors for automation scripts.

### Property

**Property** is the umbrella term for “data” on a Prim. There are two main kinds:

1. **Attribute**: a typed value
2. **Relationship**: a link that points to other paths

As a beginner rule of thumb: Attribute describes “this object’s own state”; Relationship describes “who this object relates to.” Most BIM parameters map to the former; system services, material assignments, and monitored sensors usually map to the latter. Both are Properties, but they answer completely different questions.

### Attribute

An **Attribute** stores a typed value and may have:

- Default values
- Time-sampled values (for animation / timed state)

Common types include `string`, `bool`, `float`, vector, matrix, and arrays.

BIM-oriented examples:

```text
equipmentId
manufacturer
airFlow
temperature
installationStatus
```

> **Key point:** Prefer thinking of BIM parameters as typed Attributes, not arbitrary annotation text. Clear types make query, validation, and simulation more stable.

Time samples are especially useful for digital twins: the same `temperature` or `installationStatus` can change over time for history replay or animated review. Even if you only use defaults for now, design attribute types correctly first so timed data is easier to add later.

### Relationship

A **Relationship** points to paths of other Prims or Properties. It expresses association, not a numeric value.

Examples:

```text
AHU serves Zone_A
Mesh uses Steel material
Sensor monitors Pump_01
Robot belongs to ProductionLine_A
```

In digital twins, Relationships are often more critical than a single value: which zones equipment serves, which pump a sensor monitors, which line a robot belongs to—these decide how dashboards and automation wire together. Values tell you “how much”; relationships tell you “connected to whom.”

| Concept      | Main question                          |
| ------------ | -------------------------------------- |
| Attribute    | What value does this object have?      |
| Relationship | Which other object is it connected to? |

---

## 3. Composition

Composition is OpenUSD’s core capability: multiple data sources contribute “opinions” about the same scene, then rules synthesize the final result.

### Layer

A **Layer** is a storage and editing unit, often corresponding to a `.usd` / `.usda` / `.usdc` file. Multiple Layers can contribute opinions about the **same Prim**.

Examples:

```text
architecture.usdc
structure.usdc
mep.usdc
operations.usda
simulation.usda
```

**BIM analogy:** Per-discipline models plus operations / simulation data layers—maintained separately, then composed for viewing.

Note: a Layer is not “a full parallel-universe copy of the whole scene.” It is a data container that can author opinions on the same paths. An architecture layer can define walls and slabs; an operations layer can override status on the same equipment path; a simulation layer can add collision. The final Stage sees the composed result, so collaboration can split files by responsibility instead of each person holding an incompatible full model.

### Sublayer

A **Sublayer** composes multiple Layers into a Layer stack, usually sharing the same namespace—like transparent overlays or discipline models stacked in one coordinate system.

Beginners can start with:

- **Stronger opinions** are more likely to win (for example closer to the root, or later override layers—exact strength rules can come later)
- **Weaker opinions** appear only when no stronger override exists

You do not need to memorize the full strength order at once; first build the intuition of “multi-layer stacking with overrides.”

For BIM teams, Sublayers fit “one factory, different disciplines and lifecycle data.” Architecture massing, structural members, and MEP systems can be maintained separately; operations and simulation can then override display state, collision toggles, or material previews with stronger or later opinions—without duplicating all geometry.

### Reference

A **Reference** brings an external asset or Prim **into another namespace**. It fits reusable components:

- AHU equipment
- Robots
- Forklifts
- Furniture
- Reusable BIM components

**BIM analogy:** Close to “load a reusable Family / linked component into a location in the project,” but paths and composition semantics are explicitly managed by USD.

The value of Reference is a single source of truth. If AHUs, robots, and forklifts each have one authoritative asset, many floors and projects can reference that source; when the upstream corrects geometry or default attributes, referencing sites benefit on recompose. That is fundamentally different from copy-pasting static models everywhere.

### Payload

A **Payload** is like a Reference, but supports **lazy load / unload**. It fits large factories: load only the production line you are viewing now; leave the rest unloaded to save memory and open time.

Think of Payload as a heavy link that “pre-hangs position and relationships, but does not expand content yet.” When you open a factory overview, line nodes still appear in the hierarchy; you load internal robots, conveyors, and detail geometry only when you need to inspect or simulate. That matters for laptop preview, cloud streaming, and multi-user collaboration—because not every user needs the factory’s highest detail at once.

### Comparison table

| Mechanism | Main use                                 | Namespace behavior                      | Load behavior                 |
| --------- | ---------------------------------------- | --------------------------------------- | ----------------------------- |
| Sublayer  | Layering discipline or override data     | Usually shared                          | Loaded with Layer stack       |
| Reference | Reusing an external asset                | Can be introduced under a new Prim path | Normally composed immediately |
| Payload   | Loading heavy external content on demand | Similar to Reference                    | Can be loaded or unloaded     |

> **Key point:** Sublayer leans toward “stacking layers in the same world”; Reference / Payload lean toward “hanging an external asset into the scene tree.” Payload additionally provides a load switch.

---

## 4. Variant Set

A **Variant Set** stores **mutually exclusive alternatives**. Only one Variant can be selected at a time, used for:

- AHU capacity (airflow / model)
- Façade design
- Level of detail (LOD)
- Material option
- Robot configuration (arm / gripper setup)

One Variant can replace:

- Attributes
- Geometry
- Materials
- References
- Child Prim hierarchies

**Compared with Revit:** A Variant Set is similar in spirit to Design Options or configurable Family “option switching,” but the mechanism differs: it is part of USD Composition, can be defined at asset level and selected on the Stage, and can affect attributes, geometry, references, and child hierarchy at once. Treat this as a **conceptual analogy**—do not assume identical behavior.

Practical advice: put choices that are “mutually exclusive and change multiple facets” into a Variant Set; leave “coexisting add-on capabilities” to API Schema or extra Layers. For example, model A / B exclusivity fits a Variant; “whether collision is enabled” is more like an applyable capability or override, and may not need a Variant.

---

## 5. Schema & Metadata

### Schema

A **Schema** is a formal data contract defining what a Prim “is” or which capabilities it “has.”

| Concept | Description |
| ------- | ----------- |
| Typed Schema | The Prim’s type (is-a) |
| API Schema | Additional capability (has-a) |

```text
Typed Schema = what the Prim is
API Schema = which additional capabilities the Prim has
```

Common examples:

```text
UsdGeomMesh
UsdGeomXform
UsdShadeMaterial
UsdLuxLight
UsdPhysicsRigidBodyAPI
UsdPhysicsCollisionAPI
```

For example: a Mesh Prim “is” a `UsdGeomMesh`, and can also “have” `UsdPhysicsCollisionAPI`.

### Custom metadata and custom attributes

| Item | Role |
| ---- | ---- |
| Metadata | Data about data (comments, documentation, composition hints, and so on) |
| Attribute | Typed scene data on a Prim |
| `userProperties:` custom attributes | Conventional namespace for custom attributes |

BIM values such as Element ID, system name, airflow, manufacturer, and installation status are generally **better** expressed as typed custom attributes than as arbitrary metadata. Metadata fits documentation and tool hints; queryable, simulatable engineering parameters should preferentially become Attributes.

> **Key point:** Ask “can this be used as a parameter, and can simulation read it?”—in most cases choose Attribute.

When migrating Revit parameters to OpenUSD, first list which values need query, filtering, dashboard display, or simulation reads, then decide Attribute names and types. Annotation-style metadata fits documentation, source system, export time, and similar helpers—not core engineering semantics.

---

## 6. Transforms & spatial conventions

### Xform hierarchy

Position in the scene accumulates through hierarchical transforms:

```text
World transform
=
Parent world transform
× Local transform
```

Related concepts:

- Local transform: relative to the parent
- Parent transform / World transform: composed results
- Translation, Rotation, Scale, Orientation
- Transformation matrix: expressing those transforms in matrix form

So moving an equipment parent Prim moves its child Meshes with it—close to the intuition of moving nested families or groups in Revit.

In factory scenes, a common pattern is: the equipment body is an Xform Prim representing “install position and pose,” with geometry, collision, and sensors as children. Relocating a machine then means changing the parent transform only, not moving every Mesh one by one. Shared coordinates and floor elevation mapping should also land on clear hierarchy and unit conventions.

### Transformation matrix (intro)

A **4×4 transformation matrix** expresses translation, rotation, and scale together (in homogeneous coordinates). Beginners do not need to memorize every element—just understand that it maps “a point in local space” into “parent / world space.” Apps usually set this through Xform ops or APIs, not by hand-computing matrices.

If you come from Revit, first think of the matrix as a full description of “placing a component from family-local coordinates into project coordinates.” In practice, prefer clear translate / rotate / scale UI; only inspect matrix contents when debugging odd skew, mirroring, or axis-conversion issues.

### Unit conversion

```text
metersPerUnit = 1.0
```

means one Stage unit equals one metre.

| Unit       | metersPerUnit |
| ---------- | ------------: |
| metre      |           1.0 |
| centimetre |          0.01 |
| millimetre |         0.001 |

> **Key point:** Changing only `metersPerUnit` does **not** automatically fix coordinates that were authored at the wrong scale. You must also confirm the geometric values themselves were converted.

When exporting from Revit or other BIM tools, keep a fixed checklist: what is the source unit, what is the target Stage unit, were numeric values converted, is the up axis consistent, and how do origin and shared coordinates align. Any one of these wrong will distort later physics and measurement.

Conversion examples:

```text
12500 mm → 12.5 m
4500 mm → 4.5 m
```

### Y-up and Z-up

**Up axis** defines which axis points up.

- BIM commonly uses **Z-up** (floor height along Z)
- Some DCC / graphics systems commonly use **Y-up**

When converting, you cannot only change a label; also consider axes, left-/right-handed coordinates, rotation, normals, cameras, gravity, and physics. A wrong axis makes floors “stand up,” gravity point the wrong way, and collisions behave oddly.

If your asset pipeline mixes BIM and DCC content, unify to one up axis before entering the Stage, and record the conversion in asset conventions. “Looking roughly right” in a viewer temporarily does not mean physics and normals are already correct.

---

## 7. Instancing

### Instance

Multiple Prim **Instances** can share one composed asset representation—good for large numbers of repeated objects:

- Lights, Chairs, Bolts, Sprinklers, Repeated machines

Main limitation: data inside an Instance usually **cannot** be overridden independently per instance. If you need per-instance differences, you often break Instancing or use another strategy (different Prototypes, Point Instancer attributes, or non-instance independent Prims).

When choosing a strategy, ask: is this repeated object almost identical? For lights, sprinklers, and bolts, Point Instancer or Instance fits well; if every machine has a unique nameplate, maintenance record, or wiring relationship, you may need independent Prims that still share geometry via Reference. Trade off performance against per-item editability.

### Prototype

A **Prototype** is the shared composed representation that matching Instances share. USD may generate Prototypes internally; users do not always place them as ordinary scene objects by hand.

As a beginner, do not rush to “find” a Prototype in the scene tree and edit it manually. More important is understanding: many Instances look like many copies, but share one composed result behind the scenes—that is where memory and performance savings come from. When you need to change the seat material on all chairs, change the shared source or Prototype-related data, not every Instance interior one by one.

### Point Instancer

Used for extremely large repeated populations, describing instances with arrays:

- Prototype list
- `protoIndices`
- `positions`
- `orientations`
- `scales`
- IDs

Typical examples: thousands of ceiling lights or sprinklers.

| Feature              | Instance                              | Point Instancer                    |
| -------------------- | ------------------------------------- | ---------------------------------- |
| Representation       | Individual instance Prim              | Array-based instance data          |
| Best for             | Equipment, furniture, repeated assets | Very large repeated populations    |
| Individual selection | Easier                                | Usually index or ID based          |
| Performance          | Efficient                             | Extremely efficient at large scale |

---

## 8. Materials & physics

### Material

- `UsdShadeMaterial` defines a material
- Shader networks describe shading logic
- Material binding attaches to geometry via a **Relationship**
- Common parameters: color, roughness, metallic, opacity, textures, normal map

Example: a steel Mesh binds a Steel material.

In OpenUSD, a material is usually more than “a color string painted on an object”—it is a reusable shading-network asset. Many Meshes can bind the same material via Relationship, making factory-wide steel look, roughness, or texture updates easy. For BIM users, this is close to a material type shared by many elements, but expressed more like a graphics pipeline and asset-library mindset.

### Collision

- **Visual mesh**: for people to see
- **Collision geometry**: for the physics engine (often simplified)
- Shapes: Box, Sphere, Convex hull, Mesh collider
- Static collision objects: floors, walls, fixed machine bases
- Simplified colliders are usually better for simulation performance

BIM geometry is often too detailed to use directly as colliders. Common practice: keep high-detail visual Meshes, and build boxes or convex hulls as colliders. Then forklift routing, tote drops, or robot workspace checks can run without being crushed by railing details, bolt heads, and similar small geometry.

### Rigid Body

Rigid-body related concepts:

- Mass, Gravity, Velocity
- Collision response, Forces
- Static floor versus dynamic forklift / box

Omniverse can interpret USD physics data through **PhysX** to drive rigid-body and collision simulation. Details depend on version and Extensions; while learning, think “USD describes intent; the engine runs the simulation.”

For digital twins, the physics layer does not need to be perfect on day one. Get the visual model right first, then gradually add simplified colliders and rigid-body properties to key objects—for example simulate forklifts and totes first, not every factory detail’s collision at once. Simple to complex is easier to validate.

---

## 9. USD file formats

### USDA

- Human-readable text
- Good for learning, debugging, source control, and review
- Not suitable for carrying extremely heavy geometry

When first learning OpenUSD, USDA is almost the best teacher: you can open the file and see how Prim paths, Attributes, References, and Variants are written. After concepts stabilize, move heavy geometry to USDC and you are less likely to get lost.

### USDC

- Binary Crate format
- Efficient random access
- Suitable for large geometry and production assets
- Not directly readable as text

### USD

- Generic extension
- Internally may be text or binary representation

### USDZ

- A package of USD plus related assets
- Common for delivery and AR
- A **packaging format**, not a new scene model

In other words, USDZ does not invent another Stage / Prim rule set; it mainly solves “bundle a scene and its dependent resources into a distributable unit.” Internal scene semantics remain OpenUSD.

| Format | Readability | Performance | Typical use | Git diff suitability | Packaging capability |
| ------ | ----------- | ----------- | ----------- | -------------------- | -------------------- |
| USDA | High | Medium / low (large files) | Learning, review, collaborative text | Good | No (scene description only) |
| USDC | Low | High | Production geometry and assets | Poor | No |
| USD | Depends on content | Depends on content | General interchange | Depends on content | No |
| USDZ | Low (package) | Depends on content | Delivery / AR | Poor | Yes |

Prefer USDA for learning and review; use USDC more for production geometry and large formal scenes; consider USDZ when you need to package textures and related resources for external delivery. Many teams keep both “readable structure layers” and “binary heavy-geometry layers,” choosing format by work stage instead of forcing one representation for everything.

---

## 10. Python with OpenUSD

The following beginner-friendly `pxr` examples use a simplified smart-factory scene. OpenUSD Python may not be installed locally—**you do not need to run this**. Read the code as a learning map.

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

> **Key point:** First master “create Stage → create Prim → write Attribute / Relationship → add Composition → save → traverse,” then gradually go deeper into Edit Target and strength.

After reading the sample, try three small variations yourself: turn AHU airflow into time samples, make a second piece of equipment Reference the same asset, and turn one production line into a Payload. Those three exercises cover the most common digital-twin assembly moves and most easily expose unit, path, and load-timing issues. Then revisit this note’s glossary—the terminology sticks better.

---

## 11. Smart factory digital twin case

This section wires the earlier concepts into one coherent case.

### Directory structure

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

### How concepts land in practice

| Concept | Use in this case |
| ------- | ---------------- |
| Stage | The full factory world composed from `factory.usda` |
| Sublayer | architecture / structure / mep / operations / physics layered collaboration |
| Reference | Reusable assets such as AHU and forklift hung under floor paths |
| Payload | Heavy production lines or robot assets loaded on demand |
| Variant Set | Equipment airflow / LOD / material option switching |
| Point Instancer | Array instances for thousands of ceiling lights |
| Attribute | BIM and operations attributes (ID, airflow, status) |
| Relationship | Served zones, material binding, monitored targets |
| Collision / Rigid Body | Static floor collision; simulatable forklift / totes |
| Units and axes | Convert from BIM (often mm, Z-up) to Stage (m, Z-up) |

**Suggested workflow (conceptual):**

1. Architecture / structure / MEP each produce a Layer, stacked into `factory.usda` via Sublayer.
2. Bring equipment in from `assets/` with Reference; use Point Instancer for repeated lights.
3. Write operations state into `operations.usda` (stronger override layers can live here too).
4. Put physics intent in `physics.usda`, interpreted by Omniverse / PhysX.
5. Use Payload for large production lines; load when viewing.

This case intentionally separates “design data” from “operations / simulation data.” Design Layers change more slowly and need review; operations Layers may frequently update sensor values and status. Separation makes permissions, replay, and automated writes easier—and better matches long-term digital-twin maintenance.

If the source is Revit, conversion should handle in parallel: units (often millimetres to metres), keep Z-up or apply needed axis conversion, map floor and equipment hierarchy, parameters to Attributes, system associations to Relationships, and whether large linked models should become Payloads. Then verify on the Stage that measured lengths, gravity direction, and equipment service relationships look reasonable.

---

## 12. OpenUSD vs BIM table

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

> **Warning:** The table above is a **conceptual analogy**, not a precise one-to-one equivalence. Revit’s parameter binding, worksets, and link behavior are not the same as USD Composition / Schema rules. Use analogies to speed onboarding; follow OpenUSD specifications in implementation.

Another common misconception: assuming that learning to export USD equals mastering OpenUSD. Export is only the starting point; the real value is how you then layer, reference, variant, lazy-load, add attributes and physics semantics, and keep updating in Omniverse. Treat OpenUSD as a framework, not merely a final file format to dump into—the learning curve is steeper, but long-term payoff is larger.

---

## 13. Review

### 1. Compact glossary

| Term | One-line definition |
| ---- | ------------------- |
| Stage | The fully composed world the application sees |
| Layer | A data layer that stores opinions |
| Prim | A node in the scene tree |
| Attribute | A typed value property |
| Relationship | An association pointing to other paths |
| Sublayer | Stacked composition in a shared namespace |
| Reference | Bring an external asset under a new path |
| Payload | A Reference-like mechanism that can lazy-load |
| Variant Set | A set of mutually exclusive alternatives |
| Schema | A data contract (Typed / API) |
| Instance / Prototype | Instancing that shares composed data |
| Point Instancer | Array-based instances for huge repeated sets |
| metersPerUnit / Up Axis | Unit and up-axis conventions |

### 2. Ten review questions

1. Why is OpenUSD more than a file format?
2. How does a Stage differ from a single imported model?
3. What questions do Attribute and Relationship each answer?
4. What are the main differences among Sublayer, Reference, and Payload?
5. What can a Variant Set replace? How is it similar to or different from Design Options?
6. What is the is-a / has-a difference between Typed Schema and API Schema?
7. Why is changing only `metersPerUnit` not enough?
8. What else must you consider when converting Y-up / Z-up?
9. When does Instance fit, and when does Point Instancer fit?
10. When should you use USDA / USDC / USDZ respectively?

### 3. Five hands-on exercises

1. Hand-draw or list a small factory Prim path tree (at least three levels).
2. Plan five Layer filenames and explain which opinions each owns.
3. Design three Attributes and one Relationship for an AHU.
4. Describe when to use Reference versus when to switch to Payload.
5. Convert `12500 mm` and `4500 mm` to metres, and set the Stage to Z-up.

### 4. What to learn next

Suggested next topics:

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

After this note, you should be able to explain in your own words why OpenUSD fits large collaborative scenes—not only model storage—and sketch a factory’s Layer / Reference / Payload division of labor. Next, do not rush to learn every Composition detail at once: open a small Stage in Omniverse, switch Variants, load Payloads, check units and collision, and turn abstract terms into working memory. If you can also write a short Python script that creates a Stage and traverses Prims, the foundation becomes much more solid.

---

*This note focuses on foundational ideas and BIM-oriented understanding, as a stepping stone into Omniverse practice and advanced Composition.*
