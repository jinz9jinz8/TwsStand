"""組立STEPの X=0 断面を、メス端子側を左にして描く。"""
from pathlib import Path

import cadquery as cq
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
from matplotlib.patches import Polygon, Rectangle

from build_paths import IMAGES, ASSEMBLY
from dimensions import (
    CABLE_BOTTOM, CABLE_HEIGHT, DESK_Z, LOWER_Z, RAIL_Y, RAIL_Z,
    SHELF_Z, SOCKET_Y, SOCKET_Z, STOP_Y,
)

FONT = Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")
if FONT.exists():
    plt.rcParams["font.family"] = FontProperties(fname=FONT).get_name()
INK, BACK, ACCENT = "#20373D", "#F9F9F6", "#BC4822"
COLORS = {
    "Cover": "#52616C", "Sleeper": "#51B483", "Body": "#23333C", "Plug": "#B9C9D3",
    "Seal0": "#879698", "Seal1": "#879698", "Rail0": "#D2DCE1", "Rail1": "#D2DCE1",
    "Nut": "#AEBDCA", "Screw": "#EA673D",
}
plt.rcParams["text.color"] = INK


def cross_sections(parts):
    plane = cq.Face.makePlane(110, 110, (0, 0, 0), (1, 0, 0))
    polygons = []
    for name, color in COLORS.items():
        if name not in parts:
            continue
        for face in plane.intersect(parts[name]).Faces():
            for wire in [face.outerWire(), *face.innerWires()]:
                points = [(-p.y, p.z) for p in wire.sample(.002)[0]]
                polygons.append((points, color))
                color = BACK
            color = COLORS[name]
    return polygons


def draw(polygons, size, limits):
    fig, ax = plt.subplots(figsize=size, facecolor=BACK)
    fig.subplots_adjust(.02, .02, .98, .98)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.axis(limits)
    for points, color in polygons:
        ax.add_patch(Polygon(points, facecolor=color, edgecolor=INK, lw=.7))
    ax.add_patch(Rectangle((-SOCKET_Y-16, CABLE_BOTTOM), 16, CABLE_HEIGHT,
                           fc="#EFECE4", ls="--", ec="#87785D"))
    return fig, ax


def label(ax, text, x, z, size=12, color=INK):
    ax.text(x, z, text, ha="center", va="center", fontsize=size, color=color)


def leader(ax, text, anchor, pos, color=INK):
    ax.annotate(text, anchor, xytext=pos, ha="center", va="center", color=color, fontsize=12,
                arrowprops=dict(arrowstyle="-", lw=1.1, color=color, shrinkB=0))
    ax.plot(*anchor, "o", ms=4, color=color)


def overview(polygons, path):
    fig, ax = draw(polygons, (12, 7), [-38, 38, -8, 36])
    ax.add_patch(Rectangle((-37, DESK_Z-1.3), 74, 1.3, fc="#D4DADD"))
    ax.plot([-37, 37], [DESK_Z]*2, lw=1.1, color="#64757A")
    label(ax, "机", 36, -.6)
    label(ax, "ケーブル想定", -28.2, SOCKET_Z, 11, "#635538")
    label(ax, "アダプタ", 0, 19, 11, "white")
    label(ax, "本体", -12, 8.3, 12)
    ax.annotate("", (-23, CABLE_BOTTOM), (-23, SHELF_Z),
                arrowprops=dict(arrowstyle="|-|", shrinkA=0, shrinkB=0, color=ACCENT))
    label(ax, f"{CABLE_BOTTOM-SHELF_Z:.2f}", -25, 14.91, 10, ACCENT)
    leader(ax, "上面カバー", (5, 23.2), (15, 29))
    leader(ax, "ケーブル用開口", (-26, SHELF_Z), (-26, 25))
    title = "四隅M2固定式"
    left, right = -RAIL_Y[1], -RAIL_Y[0]
    for x in (left, right):
        ax.plot([x, x], [RAIL_Z, -6.5], ls=":", lw=.85, color="#6B8286")
    ax.annotate("", (left, -5.7), (right, -5.7),
                arrowprops=dict(arrowstyle="<->", shrinkA=0, shrinkB=0))
    ax.text(0, -5.7, f" パイプ中心間  {right-left:g} mm ", ha="center", va="center",
            backgroundcolor=BACK, fontsize=12)
    ax.text(-37, 33, f"{title}    中央断面   X = 0", fontsize=15, weight="bold")
    ax.text(37, 33, "単位 mm", fontsize=11, ha="right")
    fig.savefig(path, dpi=125)
    plt.close(fig)


def cable_gap(polygons):
    fig, ax = draw(polygons, (10, 5), [-28, -14, 11.6, 18.6])
    label(ax, f"モールド厚さ {CABLE_HEIGHT:g} mm", -24, 17.2)
    for y in (SOCKET_Y, STOP_Y):
        ax.plot([-y]*2, [12.2, 16.6], ls="--", color=INK, lw=.8)
    ax.annotate("", (-SOCKET_Y,12.85),(-STOP_Y,12.85),arrowprops=dict(arrowstyle="<->"))
    label(ax, f"{SOCKET_Y-STOP_Y:.2f} mm", -19.8, 12.1)
    ax.annotate("", (-22, CABLE_BOTTOM), (-22, SHELF_Z),
                arrowprops=dict(arrowstyle="<->", color=ACCENT))
    label(ax, f"{CABLE_BOTTOM-SHELF_Z:.2f} mm", -23.6, 14.9, 13, ACCENT)
    fig.savefig(IMAGES / "Gap.png", dpi=130)
    plt.close(fig)


def nut_plan(parts):
    """水平断面はナットが通る高さ、縦断面はネジ軸を通る位置で切る。"""
    from dimensions import FASTENERS, SCREW_YS, LID_Y0, LID_WALL_Y, SLOT_Z, SCREW_LENGTH, NUT_POCKET, NUT_TAPER_WIDTH, NUT_FLATS
    from top_cover import BLIND_END, NUT_TOP
    fig, axes = plt.subplots(1, 2, figsize=(12, 9), facecolor=BACK)
    fig.subplots_adjust(.04, .37, .96, .94, wspace=.14)
    for horizontal, ax in zip((True, False), axes):
        if horizontal:
            plane = cq.Face.makePlane(100, 100, (0, 0, NUT_TOP-1), (0, 0, 1))
            ax.axis([-21, 21, LID_Y0-5, STOP_Y+7])
            ax.set_title("カバー単体    /    ナット高さの水平断面", color=INK)
        else:
            plane = cq.Face.makePlane(100, 100, (0, SCREW_YS[0], 0), (0, 1, 0))
            ax.axis([-21, 21, -5, 33])
            ax.set_title("上面カバーの固定    /    ネジ軸での断面", color=INK)
        ax.set_aspect("equal")
        ax.axis("off")
        for name in ["Sleeper", "Cover", "Body", "Plug"] + [f"{key}{i}" for i in range(4) for key in ("Nut", "Screw")]:
            if horizontal and name != "Cover" and not name.startswith("Nut"):
                continue
            for face in plane.intersect(parts[name]).Faces():
                for j, wire in enumerate([face.outerWire(), *face.innerWires()]):
                    xy = [(p.x, p.y if horizontal else p.z) for p in wire.sample(.003)[0]]
                    ax.add_patch(Polygon(xy, facecolor=BACK if j else COLORS[name.rstrip("0123")],
                                         edgecolor=INK, lw=.8))
    label(axes[0], "ケーブル側", 0, 23.5)
    label(axes[0], f"溝幅 (mm)\n入口    {NUT_POCKET:.2f}\n切替部  {NUT_TAPER_WIDTH:.2f}\n保持部  {NUT_FLATS:.2f}", 0, 6, 11)
    for x, y in FASTENERS:
        edge, sign = (LID_WALL_Y, -1) if y == SCREW_YS[0] else (STOP_Y, 1)
        axes[0].annotate("", (x, edge), (x, edge+3.6*sign),
                         arrowprops=dict(arrowstyle="-|>", color=ACCENT, lw=1.7))
    ax = axes[1]
    for x in (-FASTENERS[1][0], FASTENERS[1][0]):
        ax.annotate("", (x, 2), (x, -3), arrowprops=dict(arrowstyle="-|>", color=ACCENT, lw=1.7))
    leader(ax, "止まり穴", (FASTENERS[1][0], BLIND_END), (11, 30))
    leader(ax, "M2ナット", (FASTENERS[0][0]-1.5, SLOT_Z+.8), (-10, 30))
    label(ax, "底面から挿入", 0, -2)
    leader(ax, f"M2 × {SCREW_LENGTH}", (FASTENERS[1][0], 12), (4, 15))
    # ケーブル側のスリットを軸で切り、組立中の向き（+Zが下）で拡大。
    from dimensions import NUT_RECESS, BORE_R
    from top_cover import RECESS_ROOF
    i = len(FASTENERS) - 1
    x, y = FASTENERS[i]
    plane = cq.Face.makePlane(90, 90, (x, 0, 0), (1, 0, 0))
    for j, title in enumerate((f"裏返して仮置き　くぼみ {NUT_RECESS:.2f} mm", "締結後　ナットは座面に戻る")):
        ax = fig.add_axes([.04+.49*j, .025, .43, .265])
        ax.set_aspect("equal")
        ax.axis([-6.5, 4, 20, 15.15])
        ax.axis("off")
        ax.set_title(title, color=INK, fontsize=14)
        nut = parts[f"Nut{i}"]
        pieces = [("Cover", parts["Cover"])]
        if j == 0:
            nut = nut.translate((0, 0, RECESS_ROOF-NUT_TOP))
        else:
            pieces.extend([("Sleeper", parts["Sleeper"]), ("Screw", parts[f"Screw{i}"])])
        pieces.append(("Nut", nut))
        for name, solid in pieces:
            for face in plane.intersect(solid).Faces():
                for k, wire in enumerate([face.outerWire(), *face.innerWires()]):
                    ax.add_patch(Polygon([(y-p.y, p.z) for p in wire.sample(.002)[0]],
                                         fc=BACK if k else COLORS[name], ec=INK, lw=.8))
        if j == 0:
            ax.annotate("", (-2.55, 17), (-6, 17),
                        arrowprops=dict(arrowstyle="-|>", color=ACCENT, lw=2))
            ax.plot([-NUT_FLATS / 3**.5, -BORE_R], [RECESS_ROOF]*2, lw=2.5, color="#FFBE56")
    fig.savefig(IMAGES / "NutPaths.png", dpi=140)
    plt.close(fig)


if __name__ == "__main__":
    assembly = cq.Assembly.load(str(ASSEMBLY / "TopCover.step"))
    parts = {name: assembly.objects[name].obj for name in COLORS if name in assembly.objects}
    outlines = cross_sections(parts)
    overview(outlines, IMAGES / "Section.png")
    cable_gap(outlines)
    nut_plan({name: obj.obj for name, obj in assembly.objects.items() if obj.obj is not None})
