"""Blender用。Floatの単体、分解状態、配線を表示する。"""
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_paths import RENDER
from presentation import studio, material, neutral_background, render


def draw_float():
    scene = studio()
    neutral_background(scene)
    scene.objects['Plane'].hide_render = True
    materials = {
        "Half0": material("Ocean", (.048, .29, .38)),
        "Half1": material("Mist", (.25, .51, .57)),
        "Shim0": material("Amber", (.96, .51, .024)),
        "Shim1": material("Lime", (.36, .70, .06)),
        "Pad": material("Silicone", (.87, .26, .045)),
        "Steel": material("Steel", (.36, .41, .48), .86, .23),
        "Seal": material("NBR", (.013, .014, .016)),
        "Cable": material("PVC", (.024, .029, .04)),
        "Tie": material("Nylon", (.91, .12, .035)),
    }
    objects = {}
    for path in sorted(RENDER.glob("Float*.stl")):
        name = path.stem[5:]
        kind = name.rstrip("0123456789")
        bpy.ops.wm.stl_import(filepath=str(path))
        obj = bpy.context.object
        objects[name] = obj
        key = name if kind == "Half" else kind
        if kind == "Shim":
            key = f"Shim{int(name[4:]) % 2}"
        if kind in ("Mold", "Boot", "Wire"):
            key = "Cable"
        obj.data.materials.append(materials.get(key, materials["Steel"]))
        if kind == "Rail":
            obj.scale.x = .34  # 図だけ端を短縮
    render(scene, "Float", (180, -102, 90), 1500, 1200, 121, -9)
    for name, obj in objects.items():
        if name.startswith(("Rail", "Seal")):
            obj.hide_render = True
    render(scene, "FloatSide", (320, 0, -9), 1440, 1200, 98, -9)
    for name, obj in objects.items():
        kind = name.rstrip("0123456789")
        side = 1 if name.endswith("0") else -1
        obj.hide_render = kind in ("Rail", "Tie")
        obj.location.x = side * {"Half": 22, "Bolt": 41, "Nut": 34, "Pad": 10}.get(kind, 0)
        if kind == "Shim":
            obj.location.x = -side*5
    render(scene, "FloatExploded", (118, -230, 119), 1800, 1300, 157, -9)
    # 開口から保護部を通す向き。下から交互に左右へ引き出して表示。
    for name, obj in objects.items():
        obj.hide_render = name not in ("Mold", "Boot", "Wire", "Plug") and not name.startswith("Shim")
        if name.startswith("Shim"):
            i = int(name[4:])
            obj.location.x = (-1 if i % 2 == 0 else 1)*(12 + 15*(i//2))
    render(scene, "FloatSpacers", (35, -170, 105), 1500, 1010, 56, 7.5)


if __name__ == "__main__":
    draw_float()
