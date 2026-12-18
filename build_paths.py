"""CAD、検証、図面、強度解析の共通出力先。"""
from build_runs import current

OUT = current()
PRINT = OUT / "print"
ASSEMBLY = OUT / "assembly"
RENDER = OUT / "render"
IMAGES = OUT / "images"
ANALYSIS = OUT / "analysis"

PRINT_FILES = ("OuterPrint.stl", "LowerPrint.stl", "CupWasherPrint.stl", "NutJigPrint.stl",
               "SealJigPrint.stl", "SealSliderPrint.stl", "FloatHalfPrint.stl",
               "FloatSpacer05Print.stl", "FloatSpacer10Print.stl", "FloatSpacer20Print.stl",
               "ShaftFootPrint.stl")
PARTS = ("Cover", "Sleeper", "Body", "Plug",
         *(f"Screw{i}" for i in range(4)), *(f"Nut{i}" for i in range(4)),
         "Rail0", "Rail1", "Seal0", "Seal1")


def assembly_parts():
    """生成済みの旧部品が混在していても、現行の組立部品だけを使う。"""
    for name in PARTS:
        if not (RENDER / f"{name}.stl").is_file():
            raise FileNotFoundError(f"{name}がありません。先に python build.py で再生成してください。")
    return PARTS
