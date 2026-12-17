"""M2ナットの通り確認・挿入・押し戻し用の任意印刷の治具。底面Z=0で平置き。"""
from math import isclose, sqrt

import cadquery as cq

from build_runs import start_part
from design import export_mesh
from dimensions import (
    BORE_R, LID_BOTTOM, FASTENERS, LID_WALL_Y, LID_Y0, NUT_CATCH, NUT_FLATS, NUT_HEIGHT,
    SCREW_YS, SLOT_HEIGHT, SLOT_Z, STOP_Y,
)
from top_cover import BLIND_END, RECESS_ROOF, hexagon, make as make_stand
from verify import check_mesh

GRIP = 22.0
GRIP_RADIUS = 6.0
HEIGHT = 4.0
REACH = LID_WALL_Y - LID_Y0 + 5.0  # 延長部の外に柄を出す
SHOULDER = GRIP/2 + REACH
DEPTH = SCREW_YS[0] - LID_WALL_Y + NUT_CATCH
R = NUT_FLATS / sqrt(3)  # 六角形の外接半径
TIP_LAND = .8  # V字の両端に残す平坦部
PIN_FLATS = 1.30  # 正八角形の対辺。下側の平面を造形台に置く。
PIN_LENGTH = 8.10  # 反転時にもナットを通り、根元まで差しても底に0.50残す。
PIN_GAP = .20  # CADで横に動かす際に根元を浮かせる量
PIN_BASE = 23.0  # 柄の中心から左の棒の根元まで
PIN_STROKE = .35  # テーパーから外すための移動量。全抜去用ではない。
# M2×0.4 6H めねじ内径の範囲。出典とモデルの限界は docs/強度計算.md 参照。
THREAD_IDS = (1.567, 1.679)
TOOL_Z = SLOT_Z + (SLOT_HEIGHT - NUT_HEIGHT)/2


def profile(push):
    """入口を原点に、+Yへ挿入。ナットの掃引形状と、そこからナットを除いた押し面。"""
    w = NUT_FLATS/2
    if push:
        # 鋭い二股を作らず、ナットの入口側2面の中央寄りだけを押す。
        y = DEPTH - R + (w-TIP_LAND)/sqrt(3)
        end = [(w, y), (w-TIP_LAND, y), (0, DEPTH-R), (-w+TIP_LAND, y), (-w, y)]
    else:
        end = [(w, DEPTH+R/2), (0, DEPTH+R), (-w, DEPTH+R/2)]
    return [(-w, 0), (w, 0), *end]


def blade(push):
    return cq.Workplane("XY").polyline(profile(push)).close().extrude(NUT_HEIGHT)


def jig():
    part = (cq.Workplane("XY").box(GRIP, GRIP, HEIGHT, centered=(True, True, False))
            .edges("|Z").fillet(GRIP_RADIUS))
    for push in (False, True):
        # 延長部の内側の丸みを避ける。先端の幅・厚さは変えない。
        neck = (cq.Workplane("XY")
                .box(NUT_FLATS, SHOULDER, HEIGHT, centered=(True, False, False))
                .edges("|Y").edges(">Z").chamfer(1.2))
        arm = neck.union(blade(push).translate((0, SHOULDER, 0)))
        if push:
            arm = arm.rotate((0, 0, 0), (0, 0, 1), -90)
        part = part.union(arm)
    # 左腕。棒の軸は積層面と平行、横荷重は造形台に平行な方向を想定。
    stem = cq.Workplane("XY").box(PIN_BASE, NUT_FLATS, HEIGHT,
                                   centered=(False, True, False)).translate((-PIN_BASE, 0, 0))
    pin = (cq.Workplane("YZ", origin=(-PIN_BASE, 0, PIN_FLATS/2))
           .polygon(8, PIN_FLATS, circumscribed=True).extrude(-PIN_LENGTH))
    part = part.union(stem).union(pin)
    # 指掛かりは上面だけ。3本の腕の根元を丸め、先端と当て止めの寸法は維持する。
    roots = [e for e in part.edges("|Z").vals()
             if sorted(round(abs(v), 5) for v in e.Center().toTuple()[:2])
             == [NUT_FLATS/2, GRIP/2]]
    assert len(roots) == 6
    part = part.newObject(roots).fillet(2)
    for y in (-6, -3, 0, 3, 6):
        groove = cq.Workplane("XY", origin=(0, y, HEIGHT-.8)).slot2D(14, 1.4).extrude(1)
        part = part.cut(groove)
    return part


def placed(part, x, y, push):
    sign = 1 if y == SCREW_YS[0] else -1
    edge = LID_WALL_Y if sign == 1 else STOP_Y
    angle = (90 if push else 0) + (180 if sign < 0 else 0)
    return (part.rotate((0, 0, 0), (0, 0, 1), angle)
            .translate((x, edge-sign*SHOULDER, TOOL_Z)))


def pin_pose(part, x, y):
    """カバー単体を天板が上の向きにし、下面から棒を差し込む。"""
    return (part.rotate((0, 0, 0), (0, 1, 0), 90)
            .translate((x-PIN_FLATS/2, y, LID_BOTTOM-PIN_GAP-PIN_BASE)).val())


def verify_pin(part, lid, x, y, sign):
    # ねじ山は内径の円筒で近似。反転時は挿入だけ、溝底に戻してから横移動する。
    cy = y + sign*NUT_CATCH
    inserted = pin_pose(part, x, cy)
    assert inserted.intersect(lid).Volume() < 1e-6
    assert RECESS_ROOF < inserted.BoundingBox().zmax < BLIND_END
    assert LID_BOTTOM + PIN_LENGTH < BLIND_END
    half = PIN_FLATS/2
    corner = half*(sqrt(2)-1)
    for diameter in THREAD_IDS:
        # 横に平行移動すると、棒の角がめねじ内面に当たる。
        play = sqrt((diameter/2)**2 - corner**2) - half
        assert play > 0
        assert (half+max(NUT_CATCH, play+PIN_STROKE-NUT_CATCH))**2 + corner**2 < BORE_R**2
        hole = cq.Workplane("XY", origin=(x, cy, 0)).circle(diameter/2).extrude(BLIND_END)
        nut = hexagon(x, cy, NUT_FLATS, SLOT_Z, SLOT_Z+NUT_HEIGHT).cut(hole).val()
        seated = nut.translate((0, 0, RECESS_ROOF-SLOT_Z-NUT_HEIGHT))
        assert seated.intersect(inserted).Volume() < 1e-6
        assert seated.intersect(lid).Volume() < 1e-6
        for travel in (0, PIN_STROKE):
            tool = inserted.translate((0, -sign*(play+travel), 0))
            moved = nut.translate((0, -sign*travel, 0))
            assert moved.intersect(lid).Volume() < 1e-6
            assert tool.intersect(lid).Volume() < 1e-6
            assert tool.distance(moved) < 1e-6 and tool.intersect(moved).Volume() < 1e-6


def verify(part, lid):
    assert part.val().isValid() and len(part.solids().vals()) == 1
    assert isclose(DEPTH, STOP_Y-SCREW_YS[1]+NUT_CATCH)
    assert 0 < NUT_HEIGHT < SLOT_HEIGHT < HEIGHT
    bounds = part.val().BoundingBox()
    assert abs(bounds.zmin) < 1e-6 and isclose(bounds.zlen, HEIGHT, abs_tol=1e-6)
    assert blade(True).val().cut(blade(False).val()).Volume() < 1e-6
    assert isclose(bounds.xmin, -PIN_BASE-PIN_LENGTH, abs_tol=1e-6)
    assert isclose(bounds.ymax, SHOULDER+DEPTH+R, abs_tol=1e-6)
    assert isclose(bounds.xmax, SHOULDER+DEPTH-R+(NUT_FLATS/2-TIP_LAND)/sqrt(3), abs_tol=1e-6)
    assert SHOULDER-GRIP/2-2 > LID_WALL_Y-LID_Y0
    # 直進中の先端とナットはGO側の掃引領域に収まる。入口より外は同幅の柄で覆う。
    for x, y in FASTENERS:
        sign = 1 if y == SCREW_YS[0] else -1
        verify_pin(part, lid, x, y, sign)
        center = y + sign*NUT_CATCH
        nut = hexagon(x, center, NUT_FLATS, TOOL_Z, TOOL_Z+NUT_HEIGHT).val()
        go = placed(part, x, y, False).val()
        assert nut.cut(go).Volume() < 1e-6
        for push in (False, True):
            tool = placed(part, x, y, push).val()
            assert tool.intersect(lid).Volume() < 1e-6
            assert tool.distance(lid) < 1e-6
            if push:
                assert tool.intersect(nut).Volume() < 1e-6
                assert tool.distance(nut) < 1e-6
            # 当て止めが入口で接触し、さらに0.05進むと干渉する。
            edge = LID_WALL_Y if sign == 1 else STOP_Y
            shoulder = cq.Vertex.makeVertex(x, edge, TOOL_Z + HEIGHT - .5)
            assert shoulder.distance(tool) < 1e-6 and shoulder.distance(lid) < 1e-6
            assert tool.translate((0, sign*.05, 0)).intersect(lid).Volume() > .001
    print(f"Nut jig: {bounds.xlen:.2f} x {bounds.ylen:.2f} x {bounds.zlen:.2f} mm, "
          f"GO {DEPTH+R:.3f}, pusher V {DEPTH-R:.3f}, pin travel {PIN_STROKE:.2f}, 4 slots x 3 ends OK")


if __name__ == "__main__":
    start_part()
    from build_paths import PRINT, ASSEMBLY

    part = jig()
    lid = make_stand()["Cover"].val()
    verify(part, lid)
    path = PRINT / "NutJigPrint.stl"
    export_mesh(part, path)
    check_mesh(path)
    cq.exporters.export(part, str(ASSEMBLY / "NutJig.step"))
    from nut_jig_figure import draw_jig
    draw_jig(part, lid)
