"""TwoFloors の Float。単位 mm、標準積層時のモールド下端が原点、シャフトは X 方向。"""
from math import pi, sqrt
import cadquery as cq

from build_runs import start_part
from design import W, axle, block, bounds, export_mesh, rounded
from dimensions import (BORE_R, GROOVE_R, GROOVE_WIDTH, HEAD_HEIGHT, HEAD_R,
                        LOWER_BORE_R, NUT_FLATS, NUT_HEIGHT, RAIL_R, SCREW_LENGTH,
                        SCREW_R, SEAL_SECTION)
from verify import check_mesh

# USB-IF Type-C R2.5 図3-12の端面上限と公称突出長。長さ・保護部は仮定。
MOLD_X, MOLD_Y, MOLD_Z = 7., 12.85, 18.
TIP_LENGTH = 6.65
BOOT_R, BOOT_LENGTH = 4., 8.
WIRE_R, BEND_R = 3., 10.  # 曲げ形状は配線例。許容曲げ半径はケーブルごとに要確認。
PAD_T, SQUEEZE = 1., .20
PAD_W, PAD_H = 8., 13.
PAD_Z = 9.05
# 座面を1 mm下げ、0.5～2 mmを収容。単位はmm、末尾は出力名。
SPACERS = {0.5: "FloatSpacer05", 1.: "FloatSpacer10", 2.: "FloatSpacer20"}
STACK = (.5, .5)
SEAT_Z, MAX_STACK = -1., 2.
SHIM_SIDE, SHIM_R = 12.4, 1.2
SHIM_NOTCH = BOOT_R + .25
BOOT_PASS = BOOT_R + .35
GAP = .20
PAD_SEAT = MOLD_X/2 + PAD_T*(1-SQUEEZE)
# 圧縮で広がる分を主に幅方向へ逃がす
PAD_SPAN = PAD_W/(1-SQUEEZE)
POCKET_W, POCKET_H = PAD_SPAN + .40, PAD_H + .60

# 右半体。合わせ面 X=0 から各シャフト穴に同じ深さの座ぐりを設ける。
HALF = 9.5
SEAT_DEPTH = GROOVE_WIDTH / 2
TOP = MOLD_Z - .5
END = 38.
END_R = 9.
RAIL_Y, RAIL_Z, RAIL_LENGTH = END - END_R, TOP - END_R, 150.
PITCH = 2 * RAIL_Y
LEG_W = 6.
GUIDE_HALF = 3.  # 合わせ面からの厚さ。左右合計でφ6のケーブルと同じ幅
TAPER_TOP = RAIL_Z - END_R
TAPER_BOTTOM = TAPER_TOP - (HALF - GUIDE_HALF)
EXIT_Y = END - LEG_W - WIRE_R - .5
BEND_START = SEAT_Z + min(SPACERS) - BOOT_LENGTH
WIRE_Z = BEND_START - BEND_R
FLOOR = -14.5  # ガイドの位置は積層厚によらず共通
FOOT = -36.
TIE_SLOT = 2.4  # バンド厚さ方向。幅2.5のバンドを想定
SLOT_Z = FLOOR + 3.7
OPEN_HALF, OPEN_R = 6.5, 4.
# 中央から脚へ向かう順に、長穴の中心距離と全長。
HORIZONTAL_SLOTS = ((11.5, 4.4), (18.9, 6.8), (28., 6.8))
# 脚先から上へ3段。穴間2 mm、脚先2.2 mmを残す。
LEG_SLOT_Y = END - LEG_W/2
LEG_SLOT_LENGTH = 4.4
LEG_SLOT_Z = tuple(FOOT+2.2+LEG_SLOT_LENGTH/2+i*(LEG_SLOT_LENGTH+2.) for i in range(3))
TIE_WIDTH, TIE_THICK = 2.5, .9
TIE_Y = HORIZONTAL_SLOTS[1][0]
TIE_Z = LEG_SLOT_Z[0]  # ケーブルが垂直に下りる位置
BOLT_Y, BOLT_Z = 10.8, 8.5
HEAD_SEAT, NUT_SEAT = 6.6, 5.7
EPS = 1e-5


def opposite(solid):
    return solid.rotate((0, 0, 0), (0, 0, 1), 180)


def hex_prism(y, z, flats, x0, x1):
    return W("YZ", origin=(x0, y, z)).polygon(6, flats, circumscribed=True).extrude(x1-x0)


def spacer(thickness):
    """+X側から保護部を通せるC字板。開口の向きは積層ごとに交互にする。"""
    a = SHIM_SIDE/2
    blank = rounded(SHIM_SIDE, -a, a, 0, thickness, SHIM_R)
    notch = W("XY", origin=(0, 0, -1)).circle(SHIM_NOTCH).extrude(thickness+2)
    mouth = block(a+1, -SHIM_NOTCH, SHIM_NOTCH, -1, thickness+1, (a+1)/2)
    return blank.cut(notch.union(mouth)).edges("|Z and >X").fillet(.4)


def half():
    # 合わせ面を造形台に向け、ガイドの外側を45°で絞る。
    side = [(END, TOP), (END, FOOT), (END-LEG_W, FOOT),
            (END-LEG_W, FLOOR), (OPEN_HALF, FLOOR), (OPEN_HALF, -3.5)]
    outline = side + [(-y, z) for y, z in reversed(side)]
    p = W("YZ").polyline(outline).close().extrude(HALF)
    p = p.edges("|X and >Z").fillet(END_R)
    # 根元の保護部の脇は垂直に下ろし、底面へ接線でつなぐ。
    p = p.edges("|X").filter(lambda e: abs(abs(e.Center().y)-OPEN_HALF) < EPS
                             and abs(e.Center().z-FLOOR) < EPS).fillet(OPEN_R)
    p = p.edges("|X").filter(lambda e: e.Center().z < TAPER_TOP and
                             (abs(e.Center().y) >= END-LEG_W-EPS or
                              abs(e.Center().z+3.5) < EPS)).fillet(1.35)
    # 中央部は45°の斜面、両端はシャフトを軸とする半頂角45°の円錐面。
    # 外面X=HALFで下側の円弧も上側と同じRになる。
    trim = (W("XZ").polyline([(HALF+1, TAPER_TOP+1), (GUIDE_HALF, TAPER_BOTTOM),
                             (GUIDE_HALF, FOOT-1), (HALF+1, FOOT-1)])
            .close().extrude(RAIL_Y, both=True))
    for sign in (-1, 1):
        y = sign * RAIL_Y
        end = block(HALF+1-GUIDE_HALF, min(y, sign*(END+1)), max(y, sign*(END+1)),
                    FOOT-1, RAIL_Z, (HALF+1+GUIDE_HALF)/2)
        cone = cq.Solid.makeCone(END_R+HALF-GUIDE_HALF, END_R-1,
                                HALF+1-GUIDE_HALF, (GUIDE_HALF, y, RAIL_Z), (1, 0, 0))
        trim = trim.union(end.cut(cone))
    p = p.cut(trim)
    p = p.faces("<X").edges().fillet(.65)
    p = p.faces("+X").filter(lambda f: abs(f.Center().x - GUIDE_HALF) < EPS).edges().fillet(.65)

    # 左右半体を合わせてスペーサーを囲む。座ぐりの上にゴム用の段を残す。
    w = MOLD_Y/2 + GAP
    depth = MOLD_X/2 + GAP
    p = p.cut(block(depth+1, -w, w, SEAT_Z, TOP+1, (depth-1)/2))
    a = SHIM_SIDE/2 + GAP
    p = p.cut(rounded(2*a, -a, a, SEAT_Z, SEAT_Z+MAX_STACK, SHIM_R+GAP))
    p = p.cut(W("XY", origin=(0, 0, FLOOR-1)).circle(BOOT_PASS).extrude(1-FLOOR))
    p = p.cut(block(PAD_SEAT+1, -POCKET_W/2, POCKET_W/2,
                    PAD_Z-POCKET_H/2, PAD_Z+POCKET_H/2, (PAD_SEAT-1)/2))
    for y in (BOLT_Y, -BOLT_Y):
        p = p.cut(axle(y, BOLT_Z, BORE_R))
    p = p.cut(axle(BOLT_Y, BOLT_Z, HEAD_R+.15, HEAD_SEAT, HALF+1))
    p = p.cut(hex_prism(-BOLT_Y, BOLT_Z, NUT_FLATS+.25, NUT_SEAT, HALF+1))

    for sign in (1, -1):
        y = sign * RAIL_Y
        p = p.cut(axle(y, RAIL_Z, LOWER_BORE_R, -1, HALF+1))
        p = p.cut(axle(y, RAIL_Z, GROOVE_R, -1, SEAT_DEPTH))
        slots = [(pos, SLOT_Z, length, 0) for pos, length in HORIZONTAL_SLOTS]
        slots.extend((LEG_SLOT_Y, z, LEG_SLOT_LENGTH, 90) for z in LEG_SLOT_Z)
        for pos, z, length, angle in slots:
            slot = W("YZ", origin=(-1, sign*pos, z)).slot2D(length, TIE_SLOT, angle)
            p = p.cut(slot.extrude(HALF+2))
    return p


def cable(lift):
    """YZ平面に接線をそろえた2つの円弧。反対側はZ軸回転で検証。"""
    r, d = BEND_R, BEND_R/sqrt(2)
    z, y = WIRE_Z, EXIT_Y
    assert y > 2*r
    start = lift-BOOT_LENGTH
    path = W("YZ").moveTo(0, start)
    if start > BEND_START + EPS:
        path = path.lineTo(0, BEND_START)
    path = (path
            .threePointArc((r-d, z+r-d), (r, z)).lineTo(y-r, z)
            .threePointArc((y-r+d, z-r+d), (y, z-r)).lineTo(y, FOOT-8))
    return W("XY", origin=(0, 0, start)).circle(WIRE_R).sweep(path)


def ties():
    """ロック頭を除いたバンドの通過例。内側に隙間を残し、締結変形は扱わない。"""
    def loop(plane, center, span, normal):
        def ring(extra):
            return (W(plane, origin=center)
                    .rect(2*(max(GUIDE_HALF, WIRE_R)+.6+extra), span+2*extra)
                    .extrude(TIE_WIDTH/2, both=True).edges(normal).fillet(.9+extra))
        return ring(TIE_THICK).cut(ring(0))

    bottom = WIRE_Z-WIRE_R-.35
    top = SLOT_Z-TIE_THICK/2
    inside = EXIT_Y-WIRE_R-.3
    outside = LEG_SLOT_Y-TIE_THICK/2
    return (loop("XZ", (0, TIE_Y, (bottom+top)/2), top-bottom, "|Y"),
            loop("XY", (0, (inside+outside)/2, TIE_Z), outside-inside, "|Z"))


def connector(stack):
    assert stack and all(t in SPACERS for t in stack) and sum(stack) <= MAX_STACK
    z = SEAT_Z
    parts = {}
    for i, t in enumerate(stack):
        shim = spacer(t)
        parts[f"Shim{i}"] = (opposite(shim) if i % 2 else shim).translate((0, 0, z))
        z += t
    body = rounded(MOLD_X, -MOLD_Y/2, MOLD_Y/2, 0, MOLD_Z, 1.25)
    tip = rounded(2.40, -4.125, 4.125, MOLD_Z, MOLD_Z+TIP_LENGTH, 1.18)
    tip = tip.cut(rounded(2., -3.925, 3.925, MOLD_Z+1, MOLD_Z+TIP_LENGTH+1, .98))
    boot = W("XY").circle(BOOT_R).extrude(-BOOT_LENGTH)
    parts.update({key: part.translate((0, 0, z)) for key, part in
                  (("Mold", body), ("Plug", tip), ("Boot", boot))})
    parts["Wire"] = cable(z)
    return parts


def assembly():
    unit = half()
    pad = block(PAD_SEAT-MOLD_X/2, -PAD_SPAN/2, PAD_SPAN/2,
                PAD_Z-PAD_H/2, PAD_Z+PAD_H/2, (PAD_SEAT+MOLD_X/2)/2)
    bolt = axle(BOLT_Y, BOLT_Z, SCREW_R, HEAD_SEAT-SCREW_LENGTH, HEAD_SEAT)
    head = axle(BOLT_Y, BOLT_Z, HEAD_R, HEAD_SEAT, HEAD_SEAT+HEAD_HEIGHT)
    socket = hex_prism(BOLT_Y, BOLT_Z, 1.5, HEAD_SEAT+1, HALF+1)
    bolt = bolt.union(head.cut(socket))
    nut = hex_prism(-BOLT_Y, BOLT_Z, NUT_FLATS, NUT_SEAT, NUT_SEAT+NUT_HEIGHT)
    nut = nut.cut(axle(-BOLT_Y, BOLT_Z, SCREW_R))
    rail = axle(RAIL_Y, RAIL_Z, RAIL_R, -RAIL_LENGTH/2, RAIL_LENGTH/2)
    # 治具側と同じ公称圧縮量。断面積を保つ矩形でOリングを近似。
    h = pi*SEAL_SECTION**2/(8*(GROOVE_R-RAIL_R))
    seal = axle(RAIL_Y, RAIL_Z, GROOVE_R, -h, h).cut(rail)
    parts = {}
    for name, part in dict(Half=unit, Pad=pad, Bolt=bolt, Nut=nut, Rail=rail, Seal=seal).items():
        parts[name+"0"], parts[name+"1"] = part, opposite(part)
    parts.update(connector(STACK))
    parts["Tie0"], parts["Tie1"] = ties()
    return parts


def verify(parts):
    assert HEAD_SEAT + HEAD_HEIGHT < HALF
    assert NUT_SEAT + NUT_HEIGHT <= SCREW_LENGTH-HEAD_SEAT < HALF
    assert PAD_SEAT > MOLD_X/2 + GAP and MOLD_Y > POCKET_W
    assert PAD_Z-POCKET_H/2 >= SEAT_Z+MAX_STACK+1.2
    assert TOP-(PAD_Z+POCKET_H/2) >= 1.2
    assert BOOT_R < SHIM_NOTCH < SHIM_SIDE/2-1.2
    assert abs((2*PAD_SEAT-MOLD_X)/2 - PAD_T*(1-SQUEEZE)) < EPS
    assert abs(bounds(parts["Half0"])[3]-HALF) < EPS
    assert abs(bounds(parts["Half0"])[4]-END) < EPS
    assert abs(bounds(parts["Half0"])[2]-FOOT) < EPS
    assert abs(bounds(parts["Half0"])[5]-TOP) < EPS
    assert 1.2 <= GUIDE_HALF < HALF
    assert SLOT_Z + TIE_SLOT/2 + 1.2 <= TAPER_BOTTOM
    guide = parts["Half0"].val().intersect(block(2*HALF+2, -END-1, END+1, FOOT-1, SLOT_Z+TIE_SLOT/2).val())
    assert abs(guide.BoundingBox().xlen-GUIDE_HALF) < EPS
    assert (LEG_W-TIE_SLOT)/2 >= 1.2
    # 全ての固定穴でバンド断面が左右両半体を貫通することを確認。
    def check_band(pos, z, width, height):
        for y in (-pos, pos):
            band = block(2*HALF+2, y-width/2, y+width/2, z-height/2, z+height/2)
            for key in ("Half0", "Half1"):
                assert parts[key].val().distance(band.val()) >= .25-EPS

    last = OPEN_HALF
    for pos, length in HORIZONTAL_SLOTS:
        assert pos-length/2-last >= 1.8-EPS
        last = pos+length/2
        check_band(pos, SLOT_Z, TIE_WIDTH, TIE_THICK)
    last = FOOT
    for z in LEG_SLOT_Z:
        assert z-LEG_SLOT_LENGTH/2-last >= 2.-EPS
        last = z+LEG_SLOT_LENGTH/2
        check_band(LEG_SLOT_Y, z, TIE_THICK, TIE_WIDTH)
    assert FLOOR-last >= 1.8-EPS
    assert BOLT_Y-NUT_FLATS/sqrt(3)-MOLD_Y/2-GAP > 1.2
    # 組立前にナットとボルトを外側から挿入するための掃引領域。
    head_path = axle(BOLT_Y, BOLT_Z, HEAD_R, HEAD_SEAT, HALF+10)
    nut_path = hex_prism(-BOLT_Y, BOLT_Z, NUT_FLATS, NUT_SEAT, HALF+10)
    for path in (head_path, nut_path):
        assert parts["Half0"].val().intersect(path.val()).Volume() < EPS
    tested = []
    for name, part in parts.items():
        shape = part.val()
        assert shape.isValid() and len(shape.Solids()) == 1, name
        for other in tested:
            assert shape.intersect(parts[other].val()).Volume() < EPS, (name, other)
        tested.append(name)
    straight = W("XY", origin=(0, 0, BEND_START)).circle(WIRE_R).extrude(FOOT-8)
    for i in (0, 1):
        face = parts[f"Half{i}"].val()
        for wire in (straight, opposite(parts["Wire"])):
            assert face.intersect(wire.val()).Volume() < EPS
        for key in ("Pad", "Bolt", "Nut"):
            assert face.distance(parts[f"{key}{i}"].val()) < EPS, key
        assert parts[f"Pad{i}"].val().distance(parts["Mold"].val()) < EPS
        assert face.distance(parts["Shim0"].val()) < EPS
        # 外面の上下の円弧がシャフトと同心の半円を構成することを確認。
        outer = parts[f"Half{i}"].faces(">X" if i == 0 else "<X")
        circles = outer.edges("%CIRCLE").vals()
        # 左右それぞれで前後の座ぐり全周と、その奥の段を検査する。
        for j, y in enumerate((RAIL_Y, -RAIL_Y)):
            center = cq.Vector(HALF if i == 0 else -HALF, y, RAIL_Z)
            for radius, length in ((END_R, pi*END_R), (LOWER_BORE_R, 2*pi*LOWER_BORE_R)):
                arc = sum(e.Length() for e in circles if abs(e.radius()-radius) < EPS
                          and (e.arcCenter()-center).Length < EPS)
                assert abs(arc-length) < EPS, (i, j, radius, arc)
            assert face.distance(parts[f"Seal{j}"].val()) < EPS
            assert abs(face.distance(parts[f"Rail{j}"].val()) - (LOWER_BORE_R-RAIL_R)) < EPS
            x0, x1 = (0, HALF) if i == 0 else (-HALF, 0)
            probe = axle(y, RAIL_Z, GROOVE_R, x0, x1).val()
            shoulder = face.intersect(probe)
            area = pi * (GROOVE_R**2 - LOWER_BORE_R**2)
            assert abs(shoulder.Volume() - area*(HALF-SEAT_DEPTH)) < EPS
            box = shoulder.BoundingBox()
            assert abs((box.xmin if i == 0 else -box.xmax) - SEAT_DEPTH) < EPS
        for key in ("Tie0", "Tie1"):
            assert face.intersect(opposite(parts[key]).val()).Volume() < EPS
    verify_stack(parts, STACK)
    print(f"Float: 2 identical halves, 2 fasteners, 2 rails (R{END_R}, pitch {PITCH}), 4 seats x {SEAT_DEPTH} mm, 3 cable paths, 2 tie loops OK", bounds(parts["Half0"]))


def verify_stack(parts, stack):
    chain = [parts[f"Shim{i}"].val() for i in range(len(stack))] + [parts["Mold"].val()]
    for lower, upper in zip(chain, chain[1:]):
        assert lower.distance(upper) < EPS
    height = bounds(parts["Plug"])[5] - TOP
    assert abs(height - (MOLD_Z+TIP_LENGTH+SEAT_Z+sum(stack)-TOP)) < EPS
    print(f"Spacer {stack} mm, tip above Float {height:.2f} mm")


def verify_options(parts):
    fixed = {k: v for k, v in parts.items() if k.startswith(("Half", "Pad", "Tie"))}
    # 半体を閉じる前に、保護部が開口を横から通過できることを確認。
    sweep = W("XY").circle(BOOT_R).extrude(MAX_STACK)
    sweep = sweep.union(block(SHIM_SIDE, -BOOT_R, BOOT_R, 0, MAX_STACK, SHIM_SIDE/2))
    for thickness in SPACERS:
        assert spacer(thickness).val().distance(sweep.val()) >= .2-EPS
    for stack in ((.5,), (1.,), (1., .5), (.5,)*3, (2.,), (1., 1.), (1., .5, .5), (.5,)*4):
        option = connector(stack)
        verify_stack(option, stack)
        tested = list(fixed.values())
        for part in option.values():
            assert part.val().isValid()
            for other in tested:
                assert part.val().intersect(other.val()).Volume() < EPS, stack
            tested.append(part)
        for i in (0, 1):
            assert fixed[f"Half{i}"].val().distance(option["Shim0"].val()) < EPS
            assert fixed[f"Pad{i}"].val().distance(option["Mold"].val()) < EPS


def main():
    start_part()
    from build_paths import ASSEMBLY, PRINT, RENDER
    parts = assembly()
    verify(parts)
    verify_options(parts)
    model = cq.Assembly(name="Float")
    colors = {"Shim0": (.96, .64, .09), "Shim1": (.48, .76, .13),
              "Half0": (.12, .53, .62), "Half1": (.45, .73, .77),
              "Pad": (.94, .56, .12), "Tie": (.98, .28, .1),
              "Mold": (.16, .17, .2), "Wire": (.16, .17, .2),
              "Boot": (.16, .17, .2), "Seal": (.10, .11, .13)}
    for name, part in parts.items():
        key = f"Shim{int(name[4:]) % 2}" if name.startswith("Shim") else name
        rgb = colors.get(key, colors.get(key.rstrip("01"), (.65, .69, .73)))
        model.add(part, name=name, color=cq.Color(*rgb))
        export_mesh(part, RENDER / f"Float{name}.stl")
    model.export(str(ASSEMBLY / "Float.step"))
    unit = parts["Half0"]
    cq.exporters.export(unit, str(ASSEMBLY / "FloatHalf.step"))
    # 薄い脚も造形台に接するよう合わせ面を下にする。1台につき同じSTLを2個。
    flat = unit.rotate((0, 0, 0), (0, 1, 0), -90)
    path = PRINT / "FloatHalfPrint.stl"
    export_mesh(flat, path)
    check_mesh(path)
    for thickness, name in SPACERS.items():
        shim = spacer(thickness)
        cq.exporters.export(shim, str(ASSEMBLY / f"{name}.step"))
        path = PRINT / f"{name}Print.stl"
        export_mesh(shim, path)
        check_mesh(path)


if __name__ == "__main__":
    main()
