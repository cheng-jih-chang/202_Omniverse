# -*- coding: utf-8 -*-
"""Extract and validate USDA examples from note 03 with pxr."""
from __future__ import annotations

import re
import tempfile
from pathlib import Path

from pxr import Usd, UsdGeom

NOTE = Path(__file__).resolve().parents[1] / "openusd-omniverse" / "03_USDA-Format-Guide.zh_tw.md"
text = NOTE.read_text(encoding="utf-8")
blocks = re.findall(r"```usda\n(.*?)```", text, re.S)
print(f"Found {len(blocks)} usda blocks")

# Prefer complete stages (have #usda 1.0)
full = [b for b in blocks if b.lstrip().startswith("#usda")]
print(f"Full-stage blocks: {len(full)}")

ok = 0
fail = 0
tmpdir = Path(tempfile.mkdtemp(prefix="usda_note_"))
for i, block in enumerate(full):
    # Skip blocks that are intentionally incomplete fragments for composition arcs
    # that reference missing external files — still try open; may warn.
    path = tmpdir / f"ex_{i:02d}.usda"
    path.write_text(block, encoding="utf-8")
    stage = Usd.Stage.Open(str(path))
    if stage is None:
        print(f"FAIL open {path.name}")
        fail += 1
        continue
    # Basic sanity
    root = stage.GetPseudoRoot()
    prims = list(stage.Traverse())
    print(f"OK {path.name}: prims={len(prims)} defaultPrim={stage.GetDefaultPrim().GetPath() if stage.GetDefaultPrim() else None}")
    ok += 1

# Dedicated cube size check from note
cube_usda = """#usda 1.0
(
    defaultPrim = "Column_Corrected"
    metersPerUnit = 1
    upAxis = "Z"
)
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
"""
p = tmpdir / "cube.usda"
p.write_text(cube_usda, encoding="utf-8")
stage = Usd.Stage.Open(str(p))
geom = stage.GetPrimAtPath("/Column_Corrected/Geometry")
cube = UsdGeom.Cube(geom)
extent = UsdGeom.Boundable.ComputeExtentFromPlugins(UsdGeom.Boundable(geom), Usd.TimeCode.Default())
print("Cube size", cube.GetSizeAttr().Get(), "computed extent", extent)
assert abs(extent[0][0] - (-0.5)) < 1e-6
assert abs(extent[1][0] - 0.5) < 1e-6

# Full BIM example (last full block that contains Level_01)
bim = [b for b in full if "Level_01" in b and "Column_01" in b]
assert bim, "Full BIM example not found"
p2 = tmpdir / "bim.usda"
p2.write_text(bim[-1], encoding="utf-8")
stage2 = Usd.Stage.Open(str(p2))
assert stage2 is not None
assert stage2.GetPrimAtPath("/Building/Levels/Level_01/Columns/Column_01").IsValid()
assert stage2.GetPrimAtPath("/Building/Levels/Level_01/Beams/Beam_01").IsValid()
print("BIM example OK")
print(f"Summary: open_ok={ok} open_fail={fail} tmp={tmpdir}")
