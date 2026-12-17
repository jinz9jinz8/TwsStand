"""治具の平面図、挿入時の水平断面と段差の縦断面を公称CAD形状から描く。"""
import cadquery as cq
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon

from build_paths import IMAGES
from dimensions import SCREW_X, SCREW_YS, LID_WALL_Y, NUT_CATCH, NUT_HEIGHT, NUT_FLATS, SCREW_R, SLOT_Z
from nut_jig import HEIGHT, SHOULDER, TOOL_Z, placed, pin_pose, THREAD_IDS, PIN_FLATS, PIN_LENGTH
from section import BACK, INK, ACCENT
from top_cover import hexagon

TEAL, DARK, GREY, GOLD = "#55c7bc", "#16877f", "#566875", "#ffb851"


def section(ax, solid, plane, project, color, inner=BACK):
    for face in plane.intersect(solid).Faces():
        for i, wire in enumerate([face.outerWire(), *face.innerWires()]):
            points = [project(p) for p in wire.sample(.002)[0]]
            ax.add_patch(Polygon(points, fc=inner if i else color, ec=INK, lw=.8))


def panel(fig, rect, limits):
    ax = fig.add_axes(rect)
    ax.axis(limits)
    ax.set_aspect("equal")
    ax.axis("off")
    return ax


def draw_jig(jig, lid):
    fig = plt.figure(figsize=(12, 7.2), facecolor=BACK)
    ax = panel(fig, [.01, .34, .48, .65], [-34, 35, -17, 40])
    for z, color in [(PIN_FLATS/2, TEAL), (HEIGHT/2, DARK), (HEIGHT-.01, TEAL)]:
        plane = cq.Face.makePlane(100, 100, (0, 0, z), (0, 0, 1))
        section(ax, jig.val(), plane, lambda p: (p.x, p.y), color, DARK)
    ax.text(5, SHOULDER+4, "①  GOゲージ", size=15, weight="bold", va="center")
    ax.text(23, 6, "②  挿入サポート", size=13, ha="center")
    ax.annotate("段差", (2, SHOULDER), (9, 20), size=14,
                arrowprops=dict(arrowstyle="->", color=ACCENT), color=ACCENT)
    ax.text(-22, 6, "③  押し戻し棒", size=13, ha="center")
    ax.text(-22, -5, f"対辺 {PIN_FLATS:.2f} × 長さ {PIN_LENGTH:.2f} mm", size=9, ha="center")
    ax.text(0, -15, "つまみ", ha="center", size=13)

    x, y = SCREW_X, SCREW_YS[0]
    mid = TOOL_Z + NUT_HEIGHT/2
    plane = cq.Face.makePlane(100, 100, (0, 0, mid), (0, 0, 1))
    nut = hexagon(x, y+NUT_CATCH, NUT_FLATS, TOOL_Z, TOOL_Z+NUT_HEIGHT)
    nut = nut.faces(">Z").workplane(centerOption="CenterOfMass").hole(2*SCREW_R)
    for i, title in enumerate(["①  空の溝を確認", "②  M2ナットを押す"]):
        ax = panel(fig, [.50+.245*i, .43, .225, .46], [-3.5, 3.5, -3, 8.3])
        ax.set_title(title, size=15, pad=10, color=INK)
        tool = placed(jig, x, y, bool(i)).val()
        for solid, color in [(lid, GREY), (tool, TEAL)] + ([(nut.val(), GOLD)] if i else []):
            section(ax, solid, plane, lambda p: (p.x-x, p.y-LID_WALL_Y), color)
        ax.annotate("", (0, 1.5), (0, -2.7), arrowprops=dict(arrowstyle="-|>", color=INK, lw=2))
    ax = panel(fig, [.50, .045, .47, .31], [-5, 9, -1, 4.7])
    plane = cq.Face.makePlane(100, 100, (x, 0, 0), (1, 0, 0))
    for solid, color in [(lid, GREY), (placed(jig, x, y, False).val(), TEAL)]:
        section(ax, solid, plane, lambda p: (p.y-LID_WALL_Y, p.z-TOOL_Z), color)
    ax.set_title("横から見たGOゲージ　段差が入口に当たる位置", size=13, color=INK)
    ax.annotate("", (0, 3), (-4.5, 3), arrowprops=dict(arrowstyle="-|>", color=INK, lw=2))
    ax = panel(fig, [.01, .025, .47, .275], [-6, 5, -5.8, 3])
    ax.set_title("③  カバー下面から差し、入口側へ戻す", size=13, color=INK)
    cy = y + NUT_CATCH
    nut = hexagon(x, cy, NUT_FLATS, SLOT_Z, SLOT_Z+NUT_HEIGHT)
    nut = nut.faces(">Z").workplane(centerOption="CenterOfMass").hole(THREAD_IDS[0])
    for solid, color in [(lid, GREY), (nut.val(), GOLD), (pin_pose(jig, x, cy), TEAL)]:
        section(ax, solid, plane, lambda p: (p.y-y, p.z-SLOT_Z), color)
    ax.annotate("", (-5.5, .8), (-2.5, .8), arrowprops=dict(arrowstyle="-|>", color=ACCENT, lw=2))
    fig.savefig(IMAGES / "NutJig.png", dpi=160)
    plt.close(fig)
