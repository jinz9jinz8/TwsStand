"""M3ナット式。前側パイプの先に、外装から内向きに張り出す左右の縦ホゾを設ける。"""
from math import sqrt
from shutil import copyfile

import cadquery as cq

from build_runs import start_part
from design import (W, adapter, axle, block, bounds, check_assembly, curve, export_mesh,
                    hardware, lower, outside, rounded)
from dimensions import (END_WALL, END_Y, LOWER_BACK, LOWER_BORE_R, LOWER_WIDTH,
                        LOWER_Z, OPEN_WIDTH, OUTER_BORE_R, RAIL_Y, RAIL_Z, SHELF_Z,
                        SOCKET_Y, STOP_Y, TOP_Z)
from verify import check_mesh

WALL_Y = -6.6
SCREW_Y = -12.5
SEAT_D = 10.0
SEAT_RELIEF = 0.5
LOWER_BACK_RADIUS = 4.03
NUT_Z = 17.0
FLATS = 5.5
SLOT_FLOOR = LOWER_Z + 2.20  # 溝底は従来どおりZ = 4.2
TENON_Z = SLOT_FLOOR + .50
FIT = .20
PROJECTION = .90
# 下固定具の溝とパイプ穴の間、溝と前端の間にそれぞれ0.90残す。
LAND = .90
START_Y = RAIL_Y[1] + LOWER_BORE_R + LAND
END_TENON_Y = END_Y - LAND - FIT


def key(side, *, groove=False):
    """XYの台形をZに押し出す。−Yから積む最初の面だけ45°にする。"""
    wall = OPEN_WIDTH / 2
    tip = wall - PROJECTION
    start = START_Y + wall
    end = END_TENON_Y
    z = TENON_Z
    if groove:
        tip -= FIT
        start -= .30  # 45°面に垂直な隙間は0.30 / √2
        end += FIT
        z = SLOT_FLOOR
    root = wall + .1
    points = [(side*x, y) for x, y in [(root, start-root), (tip, start-tip),
                                        (tip, end), (root, end)]]
    return W("XY", origin=(0, 0, z)).polyline(points).close().extrude(TOP_Z-z)


def cylinder(diameter, z0, z1):
    return W("XY", origin=(0, SCREW_Y, z0)).circle(diameter/2).extrude(z1-z0)


def fasteners():
    # 組立確認用。ねじ山は呼び径の円筒で近似する。
    hexagon = W("XY", origin=(0, SCREW_Y, NUT_Z)).polygon(6, FLATS, circumscribed=True)
    nut = hexagon.extrude(2.4).cut(cylinder(3, 16, 20))
    socket = W("XY", origin=(0, SCREW_Y, 4.9)).polygon(6, 2.5, circumscribed=True)
    screw = cylinder(5.5, 5, 8).cut(socket.extrude(1.45)).union(cylinder(3, 8, 20))
    return screw, nut


def make():
    # 外形から空洞を引くときにホゾを残す。上端も外装先端のR2に沿う。
    void = block(OPEN_WIDTH, -END_Y+END_WALL, END_Y+1, -3, SHELF_Z)
    void = void.union(block(OPEN_WIDTH, WALL_Y, END_Y+1, -3, 20))
    base = lower().cut(cylinder(3.4, 0, 23)).cut(cylinder(6.5, 0, 8))
    # 締結面だけを下げ、M3穴と同心の座面を外装の受け壁に当てる。
    relief = block(LOWER_WIDTH + 2, LOWER_BACK - 1, WALL_Y, SHELF_Z - SEAT_RELIEF, SHELF_Z + 1)
    base = base.cut(relief.cut(cylinder(SEAT_D, 0, TOP_Z)))
    # 座面周囲の逃げを加工した後で、−Y側の上角を上面に接する円弧にする。
    corner = [e for e in base.edges("|X").vals()
              if abs(e.Center().y - LOWER_BACK) < 1e-6
              and abs(e.Center().z - (SHELF_Z - SEAT_RELIEF)) < 1e-6]
    assert len(corner) == 1
    base = base.newObject(corner).fillet(LOWER_BACK_RADIUS)
    # 下固定具が外装に入るまでに通る全領域。溝の底はホゾよりも常に下。
    sweep = block(LOWER_WIDTH, LOWER_BACK, END_Y, -35, SHELF_Z)
    sweep = sweep.union(block(LOWER_WIDTH, WALL_Y, STOP_Y, -35, 17.5))
    for side in (-1, 1):
        void = void.cut(key(side))
        groove = key(side, groove=True)
        base = base.cut(groove)
        sweep = sweep.cut(groove)
    shell = outside().cut(void)
    shell = shell.cut(curve(-17.7).intersect(block(OPEN_WIDTH, WALL_Y, STOP_Y+1, 18, 26)))
    shell = shell.cut(rounded(5.2, -5.7, 5.7, 19, 26, 2.1))
    for y in RAIL_Y:
        shell = shell.cut(axle(y, RAIL_Z, OUTER_BORE_R))
    shell = shell.cut(cylinder(3.4, 0, SHELF_Z+7.5))
    shell = shell.cut(block(5.9, SCREW_Y-3.2, WALL_Y+1, NUT_Z, NUT_Z+2.8))
    body, plug = adapter()
    screw, nut = fasteners()
    pipes = hardware()
    return dict(Cover=shell, Sleeper=base, Body=body, Plug=plug, Screw=screw, Nut=nut,
                **pipes), sweep


def verify(parts, sweep):
    check_assembly(parts, sweep)
    shell, base, nut = (parts[k] for k in ("Cover", "Sleeper", "Nut"))
    # 用意した溝がアダプタより前にあり、穴を削らず、底面まで貫通しないこと。
    bore = axle(RAIL_Y[1], RAIL_Z, LOWER_BORE_R)
    for side in (-1, 1):
        x = side * LOWER_WIDTH/4
        groove = key(side, groove=True).intersect(block(LOWER_WIDTH/2, 0, END_Y, 0, TOP_Z, x))
        tenon = shell.intersect(block(OPEN_WIDTH/2, SOCKET_Y, END_Y, 0, 15, side*OPEN_WIDTH/4))
        _, y0, z0, _, y1, _ = bounds(groove)
        assert y0 > SOCKET_Y and abs(z0 - SLOT_FLOOR) < 1e-5
        assert abs(END_Y - y1 - LAND) < 1e-5
        assert abs(groove.val().distance(bore.val()) - LAND) < 1e-5
        assert abs(tenon.val().distance(base.val()) - FIT) < 1e-5
        assert abs(bounds(tenon)[2] - TENON_Z) < 1e-5
        assert abs(bounds(tenon)[1] - START_Y) < 1e-5
        assert bounds(tenon)[5] <= SHELF_Z + 1e-5
    # ナットだけは先に空洞から受け壁へ差し込む。
    r = FLATS / sqrt(3)
    for route in (block(FLATS, -r, r, -20, NUT_Z+2.6),
                  block(FLATS, SCREW_Y-r, r, NUT_Z, NUT_Z+2.6)):
        assert shell.val().intersect(route.val()).Volume() < .0001
    turned = nut.rotate((0, SCREW_Y, 0), (0, SCREW_Y, 1), 30)
    assert shell.val().intersect(turned.val()).Volume() > .001
    for name, obj in parts.items():
        if name != "Screw":
            for tool in (cylinder(5.5, -40, 8), cylinder(3, -40, 20)):
                assert obj.val().intersect(tool.val()).Volume() < .0001
    print(f"Front tenons: Y {START_Y:.2f}..{END_TENON_Y:.2f}, lands {LAND:.2f} mm")
    print("CAD OK: +Z only, nut, screw, tool, rails, cable 1.00 / 1.97 mm")


def main():
    start_part()
    from build_paths import ASSEMBLY, PRINT, RENDER

    parts, sweep = make()
    verify(parts, sweep)
    assembly = cq.Assembly(name="FrontTenons")
    assert set(parts) == {"Cover", "Sleeper", "Body", "Plug", "Screw", "Nut", "Rail0", "Rail1", "Seal0", "Seal1"}
    for name, part in parts.items():
        export_mesh(part, RENDER / f"{name}.stl")
        if name in ("Cover", "Sleeper"):
            cq.exporters.export(part, str(ASSEMBLY / f"{name}.step"))
        assembly.add(part, name=name)
    step = ASSEMBLY / "FrontTenons.step"
    assembly.export(str(step))
    assert len(cq.Assembly.load(str(step)).objects) == len(parts)+1
    # 外装と下固定具は組立座標を維持する。
    for name, source in (("OuterPrint", "Cover"), ("LowerPrint", "Sleeper")):
        path = PRINT / f"{name}.stl"
        copyfile(RENDER / f"{source}.stl", path)
        check_mesh(path)


if __name__ == "__main__":
    main()
