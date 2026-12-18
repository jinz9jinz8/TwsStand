import subprocess
import sys
from tempfile import TemporaryDirectory, TemporaryFile

from PIL import Image

from build_runs import ROOT, finish, start


def main():
    folder, info = start()
    from build_paths import IMAGES, OUT, PRINT, PRINT_FILES
    from verify import check_mesh

    for script in ("top_cover.py", "cup_washer.py", "nut_jig.py", "seal_gauge.py", "float_model.py", "shaft_stand.py"):
        subprocess.run([sys.executable, ROOT / script], cwd=OUT, check=True)

    # 印刷用だけを回転し、Blender用の組立座標は保持する。
    for name in PRINT_FILES:
        source = PRINT / name
        target = source.with_suffix(".Y-UP.stl")
        subprocess.run(["admesh", "--no-check", "--x-rotate=-90",
                        f"--write-binary-stl={target}", source],
                       check=True, stdout=subprocess.DEVNULL)
        check_mesh(target)

    subprocess.run([sys.executable, ROOT / "section.py"], cwd=OUT, check=True)
    with TemporaryDirectory(dir=IMAGES) as tmp:
        print("Blenderで描画中…", flush=True)
        with TemporaryFile(mode="w+", encoding="utf-8", errors="replace") as log:
            try:
                subprocess.run(["blender", "-b", "--python-exit-code", "1", "-P",
                                ROOT / "float_view.py", "-P", ROOT / "shaft_view.py",
                                "-P", ROOT / "presentation.py", "--", "--all", "--views", tmp],
                               cwd=OUT, check=True, stdout=log, stderr=subprocess.STDOUT)
            except subprocess.CalledProcessError:
                log.seek(0)
                sys.stderr.write(log.read())
                raise
        with Image.open(f"{tmp}/Front.png") as front, Image.open(f"{tmp}/Back.png") as back:
            sheet = Image.new("RGB", (front.width, front.height + back.height))
            sheet.paste(front, (0, 0))
            sheet.paste(back, (0, front.height))
            sheet.save(IMAGES / "FrontBack.png")
    images = ("ShaftFrame", "ShaftDesk", "ShaftFront",
              "Float", "FloatSide", "FloatExploded", "FloatSpacers",
              "SealGauges", "NutJig", "CoverUnderside", "Side", "RoundFront", "NutPaths", "TopCover", "Assembly", "FrontBack", "FourStands", "FourStandsInUse",
              "FourStandsLow", "FourStandsInUseWhiteSteel", "FourStandsLowWhiteSteel",
              "FourStandsInUseWoodBrick", "FourStandsLowWoodBrick",
              "FourStandsInUseTranslucent", "FourStandsLowTranslucent",
              "FourStandsInUseGlow", "FourStandsLowGlow", "Desk", "DeskRear", "Section")
    for name in images:
        with Image.open(IMAGES / f"{name}.png") as image:
            image.verify()
    finish(folder, info)
    print(f"画像生成完了  {len(images)}枚  {IMAGES.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
