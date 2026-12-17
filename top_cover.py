"""カバーの前後からナットを挿入し、底面から締める四隅M2式。"""
from math import sqrt
from shutil import copyfile

import cadquery as cq

from build_runs import start_part
from design import W, adapter, axle, block, bounds, curve, export_mesh, hardware, rounded
from dimensions import (
    NUT_RECESS, NUT_RECESS_CLEARANCE,
    BORE_R, HEAD_HEIGHT, NUT_HEIGHT, SCREW_LENGTH, SCREW_R,
    ADAPTER_W, CABLE_BOTTOM, CABLE_HEIGHT, DESK_Z, END_Y, FASTENERS, END_RADIUS,
    EXTENSION_SIDE, EXTENSION_CEILING, EXTENSION_INNER_W,
    LID_WALL_Y, LID_LEDGE_Z, LID_CHANNEL_W, LID_INNER_Y, LID_RELIEF,
    GROOVE_R, GROOVE_WIDTH, SEAL_ENTRY_WIDTH, HEAD_R, LID_BOTTOM, LID_GAP, LID_ROOT_R, LID_W, LID_WEB, LID_Y0,
    LOWER_BORE_R, NUT_CATCH, NUT_STOP, NUT_TAPER_RUN, NUT_TAPER_WIDTH, SLOT_Z, SLOT_HEIGHT, NUT_FLATS, NUT_POCKET, POCKET_W, RAIL_R, RAIL_Y, RAIL_Z, SCREW_X, SCREW_YS,
    SHELF_Z, SOCKET_Y, STAND_W, STOP_Y, TOP_Z,
)
from verify import check_mesh

UPPER_SIDE_R = 5.0  # 台とカバーの側面上端
BOTTOM_R = 2.0
CABLE_EDGE_R = 2.0
CABLE_CHANNEL_W = 14.5
CABLE_ROOT_R = 1.0
NUT_TOP = SLOT_Z + NUT_HEIGHT
SLOT_ROOF = SLOT_Z + SLOT_HEIGHT
RECESS_ROOF = SLOT_ROOF + NUT_RECESS
HEAD_SEAT = DESK_Z + HEAD_HEIGHT + .5
TIP = HEAD_SEAT + SCREW_LENGTH
BLIND_END = TIP + 1.0  # ボルト先端から止まり穴の奥までの公称隙間


def cylinder(r, z0, z1, x=0, y=0):
    return W("XY", origin=(x, y, z0)).circle(r).extrude(z1-z0)


def hexagon(x, y, flats, bottom, top):
    """六角ナットの対辺を挿入方向のY軸に合わせる。"""
    return (W("XY", origin=(x, y, bottom))
            .polygon(6, flats, circumscribed=True).extrude(top-bottom))


def nut_slot(x, y):
    """ネジ軸を原点、入口方向を正として、左右の二段テーパーと奥のV字を作る。"""
    direction = -1 if y == SCREW_YS[0] else 1
    edge = LID_WALL_Y if direction < 0 else STOP_Y
    length = abs(edge-y)
    # 六角形の奥側で二面幅を形成する2頂点を基準にする。
    corner = NUT_FLATS / (2*sqrt(3)) + NUT_CATCH
    transition = NUT_TAPER_RUN - corner
    slope = (NUT_TAPER_WIDTH-NUT_FLATS) / (2*NUT_TAPER_RUN)
    assert 0 < (NUT_POCKET-NUT_TAPER_WIDTH)/(2*(length-transition)) < slope < sqrt(3)
    stop = NUT_FLATS / sqrt(3) + NUT_STOP
    # 半幅 w = NUT_FLATS/2 + slope*(v+corner) と v = -stop + w/√3 の交点。
    w = (NUT_FLATS/2 + slope*(corner-stop)) / (1-slope/sqrt(3))
    side = [(w, -stop+w/sqrt(3)), (NUT_TAPER_WIDTH/2, transition),
            (NUT_POCKET/2, length),
            (NUT_POCKET/2, length+1)]
    points = [(0, -stop)] + side + [(-u,v) for u,v in reversed(side)]
    slot = (W("XY", origin=(x,y,SLOT_Z)).polyline([(u,direction*v) for u,v in points])
            .close().extrude(SLOT_HEIGHT))
    # 天井だけを掘り込む。テーパーの外側まで広げず、締結時の座面は変えない。
    pocket = hexagon(x, y, NUT_FLATS + 2*NUT_RECESS_CLEARANCE, SLOT_ROOF, RECESS_ROOF)
    return slot.union(pocket.intersect(slot.translate((0, 0, NUT_RECESS))))


def fasteners(x, y):
    nut = hexagon(x, y, NUT_FLATS, SLOT_Z, NUT_TOP)
    nut = nut.cut(cylinder(SCREW_R, DESK_Z, NUT_TOP+1, x, y))
    bottom = HEAD_SEAT - HEAD_HEIGHT
    head = cylinder(1.9, bottom, HEAD_SEAT, x, y)
    socket = W("XY", origin=(x, y, bottom-1)).polygon(6, 1.5, circumscribed=True)
    screw = head.cut(socket.extrude(2)).union(cylinder(SCREW_R, HEAD_SEAT, TIP, x, y))
    return screw, nut


def make():
    assert STOP_Y + LID_GAP <= END_Y - END_RADIUS
    # 上端のR5を前後の円弧に沿わせ、底面の周囲はR2にする。
    base = (W("YZ").polyline([(-END_Y, DESK_Z), (END_Y, DESK_Z),
                              (END_Y, TOP_Z - END_RADIUS)])
            .radiusArc((END_Y - END_RADIUS, TOP_Z), -END_RADIUS)
            .lineTo(-END_Y + END_RADIUS, TOP_Z)
            .radiusArc((-END_Y, TOP_Z - END_RADIUS), -END_RADIUS)
            .close().extrude(STAND_W / 2, both=True)
            .edges("|Y").edges(">Z").fillet(UPPER_SIDE_R)
            .faces("<Z").edges().fillet(BOTTOM_R))
    # 溝底の両隅をR1にし、前縁から左右の肩に続く接線稜線をまとめてR2にする。
    channel = (block(CABLE_CHANNEL_W, STOP_Y, END_Y+1, SHELF_Z, TOP_Z+1)
               .edges("|Y").edges("<Z").fillet(CABLE_ROOT_R))
    base = base.cut(channel)
    lip = cq.selectors.NearestToPointSelector((0, END_Y, SHELF_Z))
    base = base.edges(lip).fillet(CABLE_EDGE_R)
    for y in RAIL_Y:
        base = base.cut(axle(y, RAIL_Z, LOWER_BORE_R, -STAND_W, STAND_W))
        base = base.cut(axle(y, RAIL_Z, GROOVE_R, -GROOVE_WIDTH/2, GROOVE_WIDTH/2))
        base = base.cut(block(GROOVE_WIDTH, y-SEAL_ENTRY_WIDTH/2, y+SEAL_ENTRY_WIDTH/2, 0, RAIL_Z))
    # アダプタ受けの曲率はアダプタ下面に合わせる。
    bed = block(POCKET_W, LID_INNER_Y, STOP_Y, 15, 26).intersect(curve(56))
    base = base.cut(bed)
    # 左右と後壁の下を同じ深さに掘り、中央の受けは後壁からも離す。
    pocket = block(STAND_W + 2, LID_Y0-LID_GAP, STOP_Y+LID_GAP, LID_BOTTOM-LID_RELIEF, 26)
    center = block(LID_CHANNEL_W - 2*LID_GAP, LID_INNER_Y + LID_GAP, END_Y,
                   DESK_Z, LID_LEDGE_Z - LID_RELIEF)
    # 後端から後壁の手前まで台を残す。天板が下がっても内角のRに当てない。
    inner_r = UPPER_SIDE_R - EXTENSION_SIDE
    backing = (block(EXTENSION_INNER_W - 2*LID_GAP, -END_Y, LID_WALL_Y-LID_GAP,
                     DESK_Z, EXTENSION_CEILING-LID_RELIEF)
               .edges("|Y").edges(">Z").fillet(inner_r))
    base = base.cut(pocket.cut(center).cut(backing))
    lid = (block(LID_W, LID_Y0, STOP_Y, LID_BOTTOM, TOP_Z)
           .edges("|Y").edges(">Z").fillet(UPPER_SIDE_R))
    # 後壁から−Y端までは下面と端面を開放し、側壁の内面をナットのガイドにする。
    cavity = (block(EXTENSION_INNER_W, LID_Y0-1, LID_WALL_Y,
                    DESK_Z, EXTENSION_CEILING)
              .edges("|Y").edges(">Z").fillet(inner_r))
    lid = lid.cut(cavity)
    lid = lid.cut(block(LID_CHANNEL_W, LID_INNER_Y, END_Y, DESK_Z, LID_LEDGE_Z))
    # 側壁と天板の内角を丸め、アダプタの肩に沿って肉を残す。
    recess = block(POCKET_W, LID_INNER_Y, STOP_Y+1, 15, 23).intersect(curve(-17.7))
    recess = recess.edges("|Y").edges(">Z").fillet(LID_ROOT_R)
    lid = lid.cut(recess)
    lid = lid.cut(rounded(5.2, -5.7, 5.7, 19, 26, 2.1))
    body, plug = adapter()
    parts = dict(Body=body, Plug=plug, **hardware())
    for i, (x, y) in enumerate(FASTENERS):
        base = base.cut(cylinder(HEAD_R, DESK_Z-1, HEAD_SEAT, x, y))
        base = base.cut(cylinder(BORE_R, HEAD_SEAT-1, TOP_Z+1, x, y))
        lid = lid.cut(nut_slot(x, y)).cut(cylinder(BORE_R, LID_BOTTOM-1, BLIND_END, x, y))
        parts[f"Screw{i}"], parts[f"Nut{i}"] = fasteners(x, y)
    return dict(Cover=lid, Sleeper=base, **parts)


def verify_recess(lid, nut, x, y, direction):
    """ゲージとは独立に、反転時の落ち込みと締結位置への復帰を検査する。"""
    assert NUT_TOP < SLOT_ROOF < RECESS_ROOF < TIP
    for offset in (0, -direction*NUT_CATCH):
        # ネジ軸上と治具の押し止め位置のどちらでも、上下の掃引体が通る。
        travel = hexagon(x, y+offset, NUT_FLATS, SLOT_Z, RECESS_ROOF)
        assert travel.val().intersect(lid).Volume() < 1e-7
        seated = nut.translate((0, offset, RECESS_ROOF-NUT_TOP)).val()
        assert seated.translate((0, 0, .01)).intersect(lid).Volume() > .001
        # くぼみに入ったままでは入口側へずらせない。
        assert seated.translate((0, direction*.25, 0)).intersect(lid).Volume() > .001
    # 通常の挿入経路は従来の高さのままで、入口までくぼみが続いていない。
    approach = nut.translate((0, direction, SLOT_ROOF-NUT_TOP)).val()
    assert approach.intersect(lid).Volume() < 1e-7
    assert approach.translate((0, 0, .01)).intersect(lid).Volume() > .001


def verify(parts):
    lid, base = parts["Cover"], parts["Sleeper"]
    # 正対したモールドの挿抜範囲を台の外まで一括で検査する。
    gauge = block(12.35, SOCKET_Y, END_Y+32, CABLE_BOTTOM, CABLE_BOTTOM+CABLE_HEIGHT)
    for part in (lid, base):
        assert part.val().distance(gauge.val()) >= SOCKET_Y - STOP_Y - 1e-5
    checks = dict(**parts, Cable=gauge)
    for i, (name, part) in enumerate(checks.items()):
        assert len(part.solids().vals()) == 1 and part.val().isValid(), name
        for key, other in list(checks.items())[:i]:
            overlap = part.val().intersect(other.val()).Volume()
            assert overlap < .001, (name, key, overlap)
    for i, y in enumerate(RAIL_Y):
        rail = parts[f"Rail{i}"]
        assert abs(base.val().distance(rail.val()) - (LOWER_BORE_R - RAIL_R)) < 1e-5
    assert abs(bounds(base)[4]-bounds(base)[1]-64) < 1e-5
    assert abs(bounds(base)[3] - bounds(lid)[3]) < 1e-5
    assert abs(bounds(base)[0] - bounds(lid)[0]) < 1e-5
    assert abs(bounds(lid)[5]-bounds(base)[5]) < 1e-5
    assert abs(bounds(lid)[4]-SOCKET_Y+1) < 1e-5
    face = block(12.35, SOCKET_Y-.001, SOCKET_Y+.001, 0, 24)
    assert abs(CABLE_BOTTOM-bounds(base.intersect(face))[5]-1.97) < 1e-5
    for obj in (lid, base):
        assert obj.val().distance(parts['Body'].val()) < 1e-5
    assert TIP > NUT_TOP and BLIND_END - TIP >= LID_RELIEF - 1e-6
    assert TOP_Z - BLIND_END >= .8 and SLOT_HEIGHT > NUT_HEIGHT
    assert NUT_POCKET > NUT_TAPER_WIDTH > NUT_FLATS and NUT_TAPER_RUN > 0
    assert 0 < NUT_CATCH < min(NUT_STOP, BORE_R-SCREW_R)
    assert SCREW_X - NUT_POCKET/2 - LID_CHANNEL_W/2 >= 1 - 1e-6
    assert SCREW_X - HEAD_R - POCKET_W/2 >= LID_WEB - 1e-6
    assert LID_W/2 - SCREW_X - HEAD_R >= 1.5 - 1e-6
    assert (LID_CHANNEL_W - POCKET_W)/2 - LID_GAP >= 1.30 - 1e-6
    assert abs(bounds(lid)[2] - LID_BOTTOM) < 1e-5
    # カバーを逃がし量だけ下げた位置で、左右と中央の両方が初めて台に当たる。
    lowered = lid.translate((0, 0, -LID_RELIEF)).val()
    assert lowered.intersect(base.val()).Volume() < 1e-5
    for z in (LID_BOTTOM, LID_LEDGE_Z, EXTENSION_CEILING):
        pads = [f for f in lowered.Faces() if f.geomType() == "PLANE"
                and abs(f.Center().z - (z - LID_RELIEF)) < 1e-6 and f.normalAt().z < -.99]
        assert pads and all(f.distance(base.val()) < 1e-5 for f in pads)
    rear = block(LID_CHANNEL_W, LID_WALL_Y, LID_INNER_Y, LID_BOTTOM, LID_LEDGE_Z)
    assert abs(EXTENSION_INNER_W/2 - SCREW_X - NUT_POCKET/2) < 1e-6
    mid_y = (LID_Y0 + LID_WALL_Y)/2
    ceiling = cq.Vertex.makeVertex(0, mid_y, EXTENSION_CEILING)
    assert abs(ceiling.distance(base.val()) - LID_RELIEF) < 1e-6
    for sign in (-1, 1):
        guide = cq.Vertex.makeVertex(sign*EXTENSION_INNER_W/2, mid_y, SLOT_Z)
        assert guide.distance(lid.val()) < 1e-6
        assert abs(guide.distance(base.val()) - LID_GAP) < 1e-6
    for x in (-SCREW_X, SCREW_X):
        access = block(NUT_POCKET, LID_Y0, LID_WALL_Y, LID_BOTTOM, SLOT_Z+SLOT_HEIGHT, x)
        assert lid.val().intersect(access.val()).Volume() < 1e-5
    assert rear.cut(lid).val().Volume() < 1e-5
    assert abs(rear.val().distance(base.val()) - LID_GAP) < 1e-5
    assert LID_INNER_Y + LID_GAP <= -6.5
    support = block(POCKET_W, LID_INNER_Y + LID_GAP, STOP_Y, 14, 16)
    assert support.cut(base).val().Volume() < 1e-5
    throat = block(ADAPTER_W, -6.5, SOCKET_Y, 15, 35).intersect(curve(56))
    for i, (x, y) in enumerate(FASTENERS):
        direction = -1 if y == SCREW_YS[0] else 1
        edge = LID_Y0 if direction < 0 else STOP_Y
        nut = parts[f"Nut{i}"]
        verify_recess(lid.val(), nut, x, y, direction)
        assert abs(bounds(parts[f"Screw{i}"])[2]-DESK_Z-.5) < 1e-5
        # 台の端壁がスリット入口の全幅・全高を覆う。
        y1 = edge + direction*(LID_GAP+.01)
        y2 = y1 + direction*.1
        shield = block(NUT_POCKET, min(y1,y2), max(y1,y2), SLOT_Z, SLOT_Z+SLOT_HEIGHT, x)
        assert shield.cut(base).val().Volume() < 1e-5
        # 仮保持位置までの掃引体は通り、さらに奥ではV字に届く前に両側が当たる。
        cy = y - direction*NUT_CATCH
        end = hexagon(x,cy,NUT_FLATS,SLOT_Z,NUT_TOP)
        shoulder = cy - direction*NUT_FLATS/(2*sqrt(3))
        sweep = end.union(block(NUT_FLATS, min(shoulder,edge), max(shoulder,edge),
                                SLOT_Z,NUT_TOP,x))
        assert lid.val().intersect(sweep.val()).Volume() < 1e-7
        for sign in (-1, 1):
            vertex = cq.Vertex.makeVertex(x+sign*NUT_FLATS/2, shoulder, SLOT_Z+NUT_HEIGHT/2)
            assert lid.val().distance(vertex) < 1e-6
        # 仮保持位置でボルトの頭と軸が通ること。V字は公差用の逃げ。
        screw = parts[f"Screw{i}"].translate((0, -direction*NUT_CATCH, 0))
        for part in (base, lid):
            assert part.val().intersect(screw.val()).Volume() < 1e-7
        tip = cq.Vertex.makeVertex(x, y-direction*(NUT_STOP+NUT_FLATS/sqrt(3)), SLOT_Z+NUT_HEIGHT/2)
        assert lid.val().distance(tip) < 1e-6
        deeper = end.translate((0, -direction*(NUT_STOP-NUT_CATCH)/2, 0))
        assert len(lid.val().intersect(deeper.val()).Solids()) == 2
        turned = nut.rotate((x,y,0), (x,y,1), 30)
        assert lid.val().intersect(turned.val()).Volume() > .001
        assert nut.val().intersect(throat.val()).Volume() < 1e-5
    # カバーを裏返し、アダプタ、台の順に下ろす。組立座標では-Z側から近づく。
    for dz in (-12, -6, -1, -.1):
        for moving, target in (("Plug", "Cover"), ("Body", "Cover"),
                               ("Sleeper", "Body"), ("Sleeper", "Cover")):
            obj = parts[moving].val().translate((0, 0, dz))
            assert obj.intersect(parts[target].val()).Volume() < 1e-6, (moving, target, dz)
    assert base.val().intersect(throat.val()).Volume() < 1e-5
    assert lid.val().intersect(rounded(4.8,-5.2,5.2,22.1,35,2).val()).Volume() < 1e-5
    print(f"CAD OK: width {STAND_W}, lid {LID_W:.3f}, X ±{SCREW_X:.3f}, nut paths x4, recess +Z {NUT_RECESS:.2f} x4")


def main():
    start_part()
    from build_paths import ASSEMBLY, PRINT, RENDER, PARTS

    parts = make()
    verify(parts)
    assembly = cq.Assembly(name="TopCover")
    assert set(parts) == set(PARTS)
    for name, part in parts.items():
        export_mesh(part, RENDER / f"{name}.stl")
        if name in ("Cover", "Sleeper"):
            cq.exporters.export(part, str(ASSEMBLY / f"{name}.step"))
        assembly.add(part, name=name)
    step = ASSEMBLY / "TopCover.step"
    assembly.export(str(step))
    assert len(cq.Assembly.load(str(step)).objects) == len(parts)+1
    # カバーと本体は組立座標を維持する。
    for name, source in (("OuterPrint", "Cover"), ("LowerPrint", "Sleeper")):
        path = PRINT / f"{name}.stl"
        copyfile(RENDER / f"{source}.stl", path)
        check_mesh(path)


if __name__ == "__main__":
    main()
