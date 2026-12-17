import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory, TemporaryFile

from PIL import Image, ImageDraw, ImageFont

from build_runs import ROOT, finish, start


def spacing_sheet(directory, target):
    """正投影の台の側面に寸法補助線を合わせる。"""
    from dimensions import STAND_W, STAND_CENTERS

    sheet = Image.new("RGB", (1840, 2248), "white")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=56)
    for count, top in ((4, 0), (3, 1128)):
        with Image.open(directory / f"Spacing{count}.png") as view:
            sheet.paste(view, (0, top))
        pitch = (STAND_CENTERS[-1] - STAND_CENTERS[0]) / (count - 1)
        gap = pitch - STAND_W
        # 4台は中央、3台は左側の隙間。投影倍率は10 px/mm。
        center = 920 if count == 4 else 920 - pitch * 5
        left, right = center - gap * 5, center + gap * 5
        y = top + 1020
        ink = "#102f3b"
        for x, sign in ((left, -1), (right, 1)):
            draw.line((x, y - 74, x, y + 32), ink, 4)
            draw.line((x, y, x + sign * 78, y), ink, 5)
            draw.polygon([(x, y), (x + sign * 30, y - 12), (x + sign * 30, y + 12)], ink)
        draw.text((right + 105, y), f"{gap:.1f} mm", font=font, fill=ink, anchor="lm")
    sheet.save(target)


def main():
    folder, info = start()
    from build_paths import IMAGES, OUT, PRINT, PRINT_FILES
    from verify import check_mesh

    for script in ("top_cover.py", "cup_washer.py", "nut_jig.py", "seal_gauge.py"):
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
                                ROOT / "presentation.py", "--", "--all", "--views", tmp],
                               cwd=OUT, check=True, stdout=log, stderr=subprocess.STDOUT)
            except subprocess.CalledProcessError:
                log.seek(0)
                sys.stderr.write(log.read())
                raise
        spacing_sheet(Path(tmp), IMAGES / "Spacing.png")
        with Image.open(f"{tmp}/Front.png") as front, Image.open(f"{tmp}/Back.png") as back:
            sheet = Image.new("RGB", (front.width, front.height + back.height))
            sheet.paste(front, (0, 0))
            sheet.paste(back, (0, front.height))
            sheet.save(IMAGES / "FrontBack.png")
    images = ("SealGauges", "NutJig", "Spacing", "CoverUnderside", "Side", "RoundFront", "NutPaths", "TopCover", "Assembly", "FrontBack", "FourStands", "FourStandsInUse",
              "FourStandsLow", "FourStandsInUseWhiteSteel", "FourStandsLowWhiteSteel",
              "FourStandsInUseWoodBrick", "FourStandsLowWoodBrick",
              "FourStandsInUseTranslucent", "FourStandsLowTranslucent",
              "FourStandsInUseGlow", "FourStandsLowGlow", "Desk", "DeskRear", "Section", "Gap")
    for name in images:
        with Image.open(IMAGES / f"{name}.png") as image:
            image.verify()
    finish(folder, info)
    print(f"画像生成完了  {len(images)}枚  {IMAGES.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
