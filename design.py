"""TWSスタンドの外装、下固定具と組立モデル。長さは mm。"""
from math import pi, sqrt
from pathlib import Path
from struct import Struct, pack

import cadquery as q
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet

from dimensions import (
    CABLE_BOTTOM, CABLE_HEIGHT, DESK_Z, END_Y, GROOVE_R, GROOVE_WIDTH, SEAL_SECTION, LOWER_BACK,
    LOWER_BORE_R, LOWER_WIDTH, LOWER_Z, OUTER_BORE_R,
    RAIL_R, RAIL_Y, RAIL_Z, SHELF_Z, SOCKET_Y, SOCKET_Z, STOP_Y, TOP_Z,
)

W = q.Workplane


def block(width, y0, y1, z0, z1, x=0):
    return W().box(width, y1-y0, z1-z0).translate((x, (y0+y1)/2, (z0+z1)/2))


def axle(y, z, r, x0=-12, x1=12):
    return W("YZ", origin=(x0, y, z)).circle(r).extrude(x1-x0)


def curve(z):
    return W("XZ", origin=(0, 0, z)).circle(40).extrude(45, both=True)


def rounded(width, y0, y1, z0, z1, r):
    return block(width, y0, y1, z0, z1).edges("|Z").fillet(r)


def outside():
    # Y両端と長辺はR2。メス端子の段では天板とケーブルの逃げを優先。
    profile = [(-END_Y, DESK_Z), (END_Y, DESK_Z), (END_Y, SHELF_Z),
               (STOP_Y, SHELF_Z), (STOP_Y, TOP_Z), (-END_Y, TOP_Z)]
    blank = W("YZ").polyline(profile).close().extrude(10, both=True)
    fillets = BRepFilletAPI_MakeFillet(blank.val().wrapped)
    for edge in blank.edges().vals():
        fillets.Add(0.8 if abs(edge.Center().y-STOP_Y) < 1e-6 else 2.0, edge.wrapped)
    fillets.Build()
    assert fillets.IsDone()
    return W(obj=q.Shape.cast(fillets.Shape()))


def fingers():
    # アダプタのR1に沿って接する左右各4本のリブ。
    xc = 5.15
    zc = 56 - sqrt(39**2-xc**2)

    def corner(x):
        return zc - sqrt(1-(x-xc)**2)

    rib = (W("XZ").moveTo(5.25, 11.4).lineTo(6.05, 11.4)
           .lineTo(6.05, corner(6.05))
           .threePointArc((5.7, corner(5.7)), (5.25, corner(5.25)))
           .close().extrude(1.25, both=True))
    for i in range(4):
        part = rib.translate((0, -4.9+3.2*i, 0))
        yield part.val()
        yield part.mirror("YZ").val()


def contact_dots():
    for row in range(-2, 3):
        x = row*sqrt(3)
        z = 56-sqrt(40.75**2-x*x)
        for i in range(13-abs(row) % 2):
            y = -5.5 + 2*i + abs(row) % 2
            yield q.Solid.makeSphere(.75, (x, y, z), (0, 1, 0), -90, 90)


def side_reliefs(base, rails):
    """左右に幅4 mmの逃げを切り、元の側面を幅2 mmの縦リブとして残す。"""
    gap, rib, depth = 4.0, 2.0, 0.4
    pitch = gap + rib
    # 底から2 mmと保持爪の根元より上を残す。シャフト周囲は半径5.5 mmを確保。
    z0, z1 = LOWER_Z + 2, 11.6 - 1
    for i in range(-3, 3):
        y0 = i * pitch + rib / 2
        y1 = y0 + gap
        assert rails[0] + 5.5 <= y0 and y1 <= rails[1] - 5.5
        for side in (-1, 1):
            base = base.cut(block(2 * depth, y0, y1, z0, z1, side * LOWER_WIDTH / 2))
    return base


def lower(rails=RAIL_Y):
    # 外装と同じ高さで接地する平底。+Yの低い段の中央を下固定具の先端で埋める。
    base = block(LOWER_WIDTH, LOWER_BACK, END_Y, LOWER_Z, SHELF_Z)
    top_edge = [e for e in base.edges("|X").vals()
                if abs(e.Center().y-END_Y) < 1e-6 and e.Center().z > RAIL_Z]
    base = base.newObject(top_edge).fillet(2)
    base = base.cut(block(14, -6.6, 6.65, 11.6, 18))
    shelf = block(LOWER_WIDTH, 6.65, STOP_Y, 11, 17.1)
    seat = block(9.3, -6.6, 6.65, 11, 16.9)
    base = base.union(shelf.union(seat).cut(curve(55.7)))
    ribs = list(fingers())
    base = W(obj=base.val().fuse(*ribs).clean())
    roots = [e for e in base.val().Edges()
             if abs(abs(e.Center().x)-5.25) < .001 and abs(e.Center().z-11.6) < .001
             and abs(e.Length()-2.5) < .001]
    assert len(roots) == 8
    base = base.newObject(roots).fillet(.4)
    base = base.union(block(LOWER_WIDTH, -3.15, 2.95, 11.3, 13.9))
    base = side_reliefs(base, rails)
    for y in rails:
        base = base.cut(axle(y, RAIL_Z, LOWER_BORE_R))
        base = base.cut(axle(y, RAIL_Z, GROOVE_R, -GROOVE_WIDTH/2, GROOVE_WIDTH/2))
        base = base.cut(block(GROOVE_WIDTH, y-2.8, y+2.8, 0, RAIL_Z))
    dots = list(contact_dots())
    assert len(dots) == 63
    return W(obj=base.val().fuse(*dots).clean())


def adapter():
    body = block(12.3, -6.5, SOCKET_Y, 16, 22.3)
    body = body.intersect(curve(56)).intersect(curve(-17.7)).edges("|Y").fillet(1)
    body = body.union(rounded(4.8, -5.2, 5.2, 22.1, 23.6, 2))
    body = body.cut(block(8.9, 16.5, 21.5, 17.5, 20.8).edges("|Y").fillet(1.5))
    plug = rounded(2.5, -4.15, 4.15, 23.6, 30.2, 1.2)
    return body, plug.cut(rounded(2.05, -3.925, 3.925, 24.5, 31.5, 1))


def hardware():
    parts = {}
    for i, y in enumerate(RAIL_Y):
        parts[f"Rail{i}"] = axle(y, RAIL_Z, RAIL_R, -75, 75).cut(axle(y, RAIL_Z, 2, -76, 76))
        # 圧縮した断面を同面積の長方形で近似
        half_width = pi * SEAL_SECTION**2 / (8 * (GROOVE_R - RAIL_R))
        assert 2 * half_width < GROOVE_WIDTH
        parts[f"Seal{i}"] = axle(y, RAIL_Z, GROOVE_R, -half_width, half_width).cut(axle(y, RAIL_Z, RAIL_R))
    return parts


def export_mesh(part, path: Path):
    # 球面フィレットの極で生じる同一点を含む三角形をSTLから除く。
    q.exporters.export(part, str(path), tolerance=.015)
    raw = path.read_bytes()
    tri = Struct("<12fH")
    faces = []
    for f in tri.iter_unpack(raw[84:]):
        a, b, c = (tuple(round(x, 5) for x in f[i:i+3]) for i in (3, 6, 9))
        if len({a, b, c}) == 3:
            faces.append(tri.pack(*f[:3], *a, *b, *c, f[-1]))
    path.write_bytes(raw[:80] + pack("<I", len(faces)) + b"".join(faces))


def bounds(part):
    # STL生成時の三角形近似の許容差は寸法検査に加算しない。
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(part.val().wrapped, box, False, False)
    return box.Get()


def check_assembly(parts, clearance):
    """組立位置と、下固定具にアダプタを載せたまま+Zに動かす全経路を検査。"""
    cap, base, body = (parts[n] for n in ("Cover", "Sleeper", "Body"))
    gauge = block(12.35, SOCKET_Y, SOCKET_Y+32, CABLE_BOTTOM, CABLE_BOTTOM+CABLE_HEIGHT)
    checks = {**parts, "Cable": gauge}
    for i, (name, part) in enumerate(checks.items()):
        assert len(part.solids().vals()) == 1 and part.val().isValid(), name
        for key, other in list(checks.items())[:i]:
            overlap = part.val().intersect(other.val()).Volume()
            assert overlap < .001, (name, key, overlap)
    for shapes in (list(contact_dots()), list(fingers())):
        assert max(s.distance(body.val()) for s in shapes) < 1e-5
    shoulder = block(25, -END_Y, END_Y, CABLE_BOTTOM, SOCKET_Z+3.25)
    face = block(12.35, SOCKET_Y-.001, SOCKET_Y+.001, 0, 24)
    for obj in (cap, base):
        assert abs(SOCKET_Y - bounds(obj.intersect(shoulder))[4] - 1) < 1e-5
    assert abs(CABLE_BOTTOM-bounds(base.intersect(face))[5]-1.97) < 1e-5
    for obj in (base, cap):
        assert abs(bounds(obj)[2] - DESK_Z) < 1e-5
    # 座ぐりとOリング挿入口を除いた平底全体が接地する。
    area = LOWER_WIDTH * (END_Y - LOWER_BACK) - pi * 3.25**2 - 2 * GROOVE_WIDTH * 5.6
    assert abs(base.faces("<Z").val().Area() - area) < 1e-5
    throat = block(12.3, -6.5, SOCKET_Y, -35, 24).intersect(curve(-17.7))
    neck = rounded(4.8, -5.2, 5.2, -35, 31, 2)
    assert base.cut(clearance).val().Volume() < .0001
    assert body.cut(neck).cut(throat).val().Volume() < .0001
    assert parts["Plug"].cut(neck).val().Volume() < .0001
    for fixed in (cap, parts.get("Nut")):
        if fixed is not None:
            for envelope in (clearance, throat, neck):
                assert fixed.val().intersect(envelope.val()).Volume() < .0001
    for i, y in enumerate(RAIL_Y):
        # 圧縮後のOリング近似形状と底面の挿入口を前後両方で検査。
        seal = parts[f"Seal{i}"].val()
        assert seal.intersect(base.val()).Volume() < .0001
        assert seal.intersect(parts[f"Rail{i}"].val()).Volume() < .0001
        slot = block(GROOVE_WIDTH, y-2.8, y+2.8, 0, RAIL_Z)
        assert base.val().intersect(slot.val()).Volume() < .0001
        path = axle(y, RAIL_Z, RAIL_R, -90, 90)
        for obj, r in ((cap, OUTER_BORE_R), (base, LOWER_BORE_R)):
            assert abs(obj.val().distance(parts[f"Rail{i}"].val())-(r-RAIL_R)) < 1e-5
            assert obj.val().intersect(path.val()).Volume() < .0001
