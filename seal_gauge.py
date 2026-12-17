"""Oリング挿入口・環状溝の検査と挿入を兼ねるT字治具。単位mm。"""
import cadquery as cq

from build_runs import start_part
from design import axle, block, export_mesh
from dimensions import (
    DESK_Z, GROOVE_R, GROOVE_WIDTH, LOWER_BORE_R, RAIL_Y, RAIL_Z,
    SEAL_ENTRY_WIDTH, STAND_W,
)
from verify import check_mesh

# どちらも溝幅両側に0.15、外周に0.10の公称隙間を残す。
BLADE = GROOVE_WIDTH - .30
ENTRY = SEAL_ENTRY_WIDTH - .30
REACH = GROOVE_R - .10
SIDE = STAND_W/2
OFFSET = .90  # 爪と反対側に寄せて穴を通す
BEARING = LOWER_BORE_R - .10  # 合わせた軸の外周半径
HALF = 2.2  # 軸の両側を平らにして挿入時の逃げを確保
SPLIT = -.45
FIT = .15  # 摺動面およびアリの片側の公称隙間
KEY_NECK = .80  # アリの根元の半幅
KEY_HEAD = 1.45
KEY_HEIGHT = 1.30
NOSE = 1.0  # スライダー先端を環状溝の手前に置く
RAMP_LENGTH = 2.4  # シャフト穴に入る側の下面を斜めに落とす
RAMP_RISE = 1.2
STROKE = SIDE - NOSE + .5  # 引いたとき先端を側面の外に出す

GRIP_LENGTH = 19
GRIP_WIDTH = 12


# 横棒の両端の薄板を、柄の後端と同じ造形面に置く。
BACK_X = SIDE + GRIP_LENGTH
BAR_HALF = 8
BAR_DEPTH = 6
BAR_Z = (SPLIT + GRIP_WIDTH/2)/2
BOTTOM = DESK_Z - RAIL_Z
PUSH_DEPTH = -BOTTOM - GROOVE_R


def blade(push):
    """底面から差した姿勢。凸側は溝上端を検査し、凹側はリング下端を支える。"""
    if push:
        pad = block(BLADE, -ENTRY/2, ENTRY/2, BOTTOM, 0)
        pad = pad.cut(axle(0, 0, GROOVE_R))
        return pad.edges("|X").edges(">Z").fillet(.45)
    shank = block(BLADE, -ENTRY/2, ENTRY/2, BOTTOM, 0)
    cap = axle(0, 0, REACH).intersect(block(BLADE, -ENTRY/2, ENTRY/2, 0, REACH+1))
    return shank.union(cap)


def orient(part, push, into_tool):
    """底面検査座標と回転ゲージ座標の変換。"""
    angle = 90 if push else -90
    if into_tool:
        return part.translate((BACK_X-BLADE/2, 0, BAR_HALF-BOTTOM)).rotate(
            (0, 0, 0), (1, 0, 0), -angle).translate((0, 0, BAR_Z))
    return part.translate((0, 0, -BAR_Z)).rotate(
        (0, 0, 0), (1, 0, 0), angle).translate((BLADE/2-BACK_X, 0, BOTTOM-BAR_HALF))


def crossbar():
    bar = block(BAR_DEPTH, -BAR_HALF, BAR_HALF, SPLIT, GRIP_WIDTH/2,
                BACK_X-BAR_DEPTH/2)
    for push in (False, True):
        bar = bar.union(orient(blade(push), push, True))
    return bar


def dovetail(start, female=False):
    """軸方向のアリ。溝は柄の後端から通し、爪側にはストッパーを残す。"""
    gap = FIT if female else 0
    z0 = SPLIT - FIT
    z1 = z0 + KEY_HEIGHT + gap
    slope = (KEY_HEAD - KEY_NECK)/KEY_HEIGHT
    root, head = KEY_NECK + gap, KEY_HEAD + gap*(1+slope)
    profile = [(-root, z0), (root, z0), (head, z1), (-head, z1)]
    return (cq.Workplane("YZ", origin=(start, 0, 0)).polyline(profile).close()
            .extrude(SIDE+GRIP_LENGTH-start))


def rotary_gauge():
    """+Xから挿入、爪は+Z。スライダーを押し込んだ位置で作る。"""
    def segment(radius, start, end, low, high):
        return axle(0, 0, radius, start, end).intersect(
            block(end-start, -HALF, HALF, low, high, (end+start)/2))

    def grip(low, high):
        return block(GRIP_LENGTH, -HALF, HALF, low, high, SIDE+GRIP_LENGTH/2)

    stem = segment(BEARING, -BLADE/2, SIDE, SPLIT, BEARING+1)
    tooth = segment(REACH, -BLADE/2, BLADE/2, SPLIT, REACH+1)
    mark = cq.Workplane("XZ", origin=(SIDE+5, 0, 3.5)).circle(1.4).extrude(2*HALF, both=True)
    handle = grip(SPLIT, GRIP_WIDTH/2).edges("|X").edges(">Z").fillet(.8)
    upper = handle.cut(mark).union(stem).union(tooth).union(crossbar())
    upper = upper.cut(dovetail(NOSE-FIT, female=True))

    lower = segment(BEARING, NOSE, SIDE, -BEARING-1, SPLIT-FIT)
    # アリの先端は残し、外周側だけを削って穴の縁を乗り越えやすくする。
    tip_z = -BEARING + RAMP_RISE
    wedge = (cq.Workplane("XZ")
             .polyline([(NOSE, tip_z), (NOSE+RAMP_LENGTH, -BEARING), (NOSE, -BEARING)])
             .close().extrude(HALF+1, both=True))
    lower = lower.cut(wedge)
    thumb = grip(-GRIP_WIDTH/2, SPLIT-FIT).edges("|X").edges("<Z").fillet(.8)
    # 肩をそろえた後も下側だけをつまんで引き戻せるよう、側面に指掛かりを設ける。
    for dx in (5, 8, 11, 14):
        for sign in (-1, 1):
            groove = (cq.Workplane("XY", origin=(SIDE+dx, sign*HALF, -GRIP_WIDTH/2))
                      .circle(.65).extrude(4.4))
            thumb = thumb.cut(groove)
    slider = thumb.union(lower).union(dovetail(NOSE))
    return upper, slider


def verify(base, upper, slider):
    pair = upper.union(slider)
    entry, support = [orient(pair, push, False) for push in (False, True)]
    assert 0 < PUSH_DEPTH and BAR_HALF > HALF and ENTRY < GRIP_WIDTH/2-SPLIT
    assert abs(blade(True).val().distance(cq.Vertex.makeVertex(0, 0, 0))-GROOVE_R) < 1e-6
    assert support.val().intersect(axle(0, 0, GROOVE_R).val()).Volume() < 1e-7
    assert 0 < BLADE < GROOVE_WIDTH and 0 < ENTRY < SEAL_ENTRY_WIDTH
    assert BEARING < LOWER_BORE_R < REACH < GROOVE_R
    assert 0 < FIT and KEY_NECK + FIT*1.5 < KEY_HEAD
    assert NOSE-FIT > BLADE/2 and SIDE < NOSE+STROKE < SIDE+GRIP_LENGTH
    inside = block(SIDE+BLADE/2, -HALF-1, HALF+1, -GROOVE_R, GROOVE_R, (SIDE-BLADE/2)/2)
    probe = upper.intersect(inside).val()
    shoe = slider.intersect(inside).val()
    bore = axle(0, 0, LOWER_BORE_R, -SIDE, SIDE)
    # 引いた下半分は台の外。上半分だけを偏心させて挿入する。
    assert probe.translate((0, 0, -OFFSET)).cut(bore.val()).Volume() < 1e-7
    assert shoe.cut(bore.val()).Volume() < 1e-7
    # 先端の板厚と、斜面の後ろに残る案内面を確認する。
    assert SPLIT-FIT+BEARING-RAMP_RISE >= 1.2
    assert 0 < RAMP_LENGTH < SIDE-NOSE and RAMP_RISE > 0
    for fraction in (0, .5, 1):
        x = NOSE + fraction*RAMP_LENGTH
        z = -BEARING + (1-fraction)*RAMP_RISE
        assert shoe.distance(cq.Vertex.makeVertex(x, 0, z)) < 1e-6
        assert not shoe.isInside((x, 0, z-.05))
    # 後端まで同じアリ溝なので中間位置でも通る。
    for dx in (0, STROKE/2, STROKE, SIDE+GRIP_LENGTH):
        assert upper.val().intersect(slider.val().translate((dx, 0, 0))).Volume() < 1e-7
    # アリが上下に抜けず、爪側にも突き抜けない。
    for dx in (0, STROKE):
        assert upper.val().intersect(slider.val().translate((dx, 0, -.6))).Volume() > .01
    assert upper.val().intersect(slider.val().translate((-FIT-.1, 0, 0))).Volume() > .01
    # 全回転の包絡体を検査。両方の柄は台の側面より外にある。
    sweep = axle(0, 0, BEARING, -SIDE, SIDE).union(
        axle(0, 0, REACH, -BLADE/2, BLADE/2)).val()
    assert probe.cut(sweep).Volume() < 1e-7 and shoe.cut(sweep).Volume() < 1e-7
    assert abs(probe.BoundingBox().zmax - REACH) < 1e-6
    assert abs(entry.val().BoundingBox().zmax - REACH) < 1e-6
    for y in RAIL_Y:
        def overlap(shape, dx=0, dz=0):
            return base.intersect(shape.translate((dx, y, RAIL_Z+dz))).Volume()

        for tool in (entry, support):
            assert overlap(tool.val()) < 1e-6
            assert overlap(tool.val(), dz=.05) > .001
        assert overlap(upper.val(), dz=-OFFSET) < 1e-6
        assert overlap(slider.val(), dx=STROKE, dz=-OFFSET) < 1e-6
        assert overlap(sweep) < 1e-6
        for half in (upper, slider):
            assert overlap(half.val()) < 1e-6
            assert overlap(half.val(), dx=-.05) > .001
        assert overlap(shoe, dz=-OFFSET) > .01  # 下側で偏心を抑える
        assert overlap(probe, dx=1) > .001  # 引き抜く前に爪を外す
    print(f"O-ring gauges: entry {BLADE:.2f} x {ENTRY:.2f} x {RAIL_Z-DESK_Z+REACH:.2f}, "
          f"push {PUSH_DEPTH:.2f}, slide {STROKE:.2f}, rotary R{REACH:.2f}, 360 degrees x 2 OK")


def diagram(base, upper, slider, target):
    """実際の台とゲージを切断し、差し込みと回転の位置の違いを示す。"""
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon
    from section import BACK, COLORS, INK, ACCENT

    fig = plt.figure(figsize=(14, 8), facecolor=BACK)
    local = base.translate((0, -RAIL_Y[0], -RAIL_Z))
    green, red = "#58c7b9", "#ef8066"

    def panel(rect, limits, title, pieces, transverse=False, x=0):
        ax = fig.add_axes(rect)
        ax.axis(limits)
        ax.set_aspect("equal")
        ax.axis("off")
        ax.set_title(title, fontsize=15, color=INK, pad=10)
        normal = (1, 0, 0) if transverse else (0, 1, 0)
        plane = cq.Face.makePlane(160, 160, (x, 0, 0), normal)
        for obj, color in [(local, COLORS["Cover"]), *pieces]:
            for face in plane.intersect(obj).Faces():
                for i, wire in enumerate([face.outerWire(), *face.innerWires()]):
                    points = [(p.y if transverse else p.x, p.z) for p in wire.sample(.003)[0]]
                    ax.add_patch(Polygon(points, fc=BACK if i else color, ec=INK, lw=.8))
        return ax

    def arrow(ax, start, end):
        ax.annotate("", end, start, arrowprops=dict(arrowstyle="-|>", color=INK, lw=2.5))

    entry, support = [orient(upper, push, False) for push in (False, True)]
    ax = panel([.01, .53, .27, .35], [-10, 10, -12, 7], "①  底面から肩まで差し込む",
               [(entry.val(), green)], True)
    arrow(ax, (0, -10), (0, 2))
    ax.plot([-.7, .7], [REACH]*2, color="#ffb145", lw=4)
    for i, title in enumerate(("②  赤のスライダーを引いてシャフト穴に入れる",
                               "③  爪を溝に寄せ、スライダーを押し込んで一周")):
        dz, dx = (0, 0) if i else (-OFFSET, STROKE)
        pieces = [(upper.val().translate((0, 0, dz)), green),
                  (slider.val().translate((dx, 0, dz)), red)]
        ax = panel([.30, .53-.45*i, .69, .35], [-5, 50, -7.3, 6.5], title, pieces)
        if i == 0:
            arrow(ax, (31, 2), (23, 2))
            ax.text(39, -4, "スライダー", ha="center", va="center", fontsize=13)
        else:
            arrow(ax, (31, -3.4), (18, -3.4))
            ax.text(38, 0, "肩をそろえる", fontsize=13, va="center")
        ax.plot([-BLADE/2, BLADE/2], [REACH+dz]*2, color="#ffb145", lw=4)
    ax = panel([.01, .08, .27, .35], [-10, 10, -12, 7],
               "④  凹側でOリングを押す", [(support.val(), green)], True)
    from matplotlib.patches import Wedge
    from dimensions import SEAL_SECTION
    ax.add_patch(Wedge((0, 0), GROOVE_R, 0, 360, width=SEAL_SECTION, fc="#efac39", ec=INK))
    arrow(ax, (0, -11), (0, -4.5))
    fig.text(.65, .04, "抜くときは先にスライダーを引き、爪を溝から外す", ha="center",
             fontsize=14, color=ACCENT)
    fig.savefig(target, dpi=150)
    plt.close(fig)


def main():
    start_part()
    from build_paths import ASSEMBLY, PRINT, IMAGES

    path = ASSEMBLY / "Sleeper.step"
    if path.exists():
        base = cq.importers.importStep(str(path)).val()
    else:  # ゲージだけを単独生成した場合
        from top_cover import make
        base = make()["Sleeper"].val()
    upper, slider = rotary_gauge()
    verify(base, upper, slider)
    diagram(base, upper, slider, IMAGES / "SealGauges.png")
    pair = cq.Assembly(name="RotaryGauge")
    pair.add(upper, name="Claw")
    pair.add(slider, name="Slider")
    pair.export(str(ASSEMBLY / "SealJigPair.step"))
    for name, shape, axis, angle in [
        # 柄の後端を造形台に置き、アリ溝を縦に通す。
        ("SealJig", upper, (0, 1, 0), 90),
        ("SealSlider", slider, (0, 1, 0), 90),
    ]:
        flat = shape.rotate((0, 0, 0), axis, angle)
        flat = flat.translate((0, 0, -flat.val().BoundingBox().zmin))
        assert flat.val().isValid() and len(flat.solids().vals()) == 1
        path = PRINT / f"{name}Print.stl"
        export_mesh(flat, path)
        check_mesh(path)
        cq.exporters.export(flat, str(ASSEMBLY / f"{name}.step"))


if __name__ == "__main__":
    main()
