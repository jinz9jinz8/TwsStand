"""従来型スタンドの左右の脚。机を Z=0、単位 mm とする。"""
import argparse
import json
from math import isfinite, pi, tan, sin, cos, asin, atan2, hypot, degrees, radians
import cadquery as cq

from build_runs import start_part
from design import W, axle, bounds, export_mesh
from dimensions import (DESK_Z, RAIL_Z, RAIL_Y, RAIL_R, STAND_W)

CHARGER = (111.8, 62., 34.)
GAP = 10.
LIFT = CHARGER[2] + GAP - DESK_Z
AXIS = LIFT + RAIL_Z
MID = sum(RAIL_Y)/2
WEB = 8.
HEADROOM = 8.
BASE = 42.
BASE_INNER = 22.
BEAM_HEIGHT = 10.
BEAM_R = 4.
PITCH = 34.
EPS = 1.e-5


BORE_R = 3.1
SLIT = 1.
TIP_R = BEAM_R-SLIT
TIP_WALL = 1.3  # 頭の逃げの下に残す肉厚
OFFSET = max(RAIL_Y)-MID
CLAMP_DISTANCE = 6.8
CLAMP_Z = AXIS-CLAMP_DISTANCE
HEAD_SEAT, NUT_SEAT = OFFSET-2.4, OFFSET+3.6
HEAD_R, HEAD_H = 2.75, 2.0  # M3 十字穴付きなべ小ねじ
RECESS_R = 3.4
CAP_ROOT_R = 3.30
CAP_FACE_R = 3.35
RIB_COUNT = 8
RIB_HEIGHT = .15
RIB_R = .30
RIB_START, RIB_END = .16, 2.95
CAVITY_R, CAVITY_DEPTH = 2.8, 2.5
FACE_WALL = .75
CAP_INNER_R = .8
NOTCH_WIDTH, NOTCH_DEPTH = 2., .85
CAVITY_SHOULDER = 2.4  # ねじ中心から溝両脇の肩まで。入口の深さとは独立
NOTCH_BOTTOM = 3.4  # 顎の座面から溝の奥まで
SCREW_LENGTH = 10.
SCREW_X = WEB/2
DRIVER_R = 2.5
NUT_THICK = 2.4
NUT_FLATS = 5.5


def wrap_geometry():
    """頭の逃げ、先端の同心円弧、頭部の左右の接線を同時に合わせる。"""
    span = BASE-OFFSET
    flare = atan2(span,AXIS)-asin(HEADROOM/hypot(span,AXIS))
    along = CLAMP_DISTANCE+RECESS_R+TIP_WALL-TIP_R
    across = TIP_R+SLIT/2
    a = radians(28)
    for _ in range(30):
        # 軸から先端中心までの落差で梁上面を決め、R8とR3の共通接線で角度を更新。
        drop = along*cos(a)-across*sin(a)
        inset = (HEADROOM-TIP_R+drop*sin(flare))/cos(flare)
        next_a = atan2(inset,drop)-asin(across/hypot(inset,drop))
        if abs(next_a-a)<1.e-12:
            return degrees(a), AXIS-drop-BEAM_R, OFFSET-inset, flare
        a = next_a
    raise ValueError("顎先と梁の寸法が収束しません")


ANGLE, BEAM_HI, TIP_Y, FLARE = wrap_geometry()
BEAM_LO = BEAM_HI-BEAM_HEIGHT


def transverse(start, end, radius):
    """傾斜前のねじ軸に沿った円柱。"""
    return (W("XZ", origin=(SCREW_X,MID+end,CLAMP_Z))
            .circle(radius).extrude(end-start))


def nut_profile(thickness, flats, entry=False):
    """二面を上下に向け、X−の内側面から奥のV字まで直線で差し込む。"""
    half = flats/2
    r = flats / 3**.5
    left = -SCREW_X-1 if entry else -r/2
    points = [(left,half),(r/2,half),(r,0),(r/2,-half),(left,-half)]
    if not entry:
        points.append((-r,0))
    return (W("XZ", origin=(SCREW_X,MID+NUT_SEAT+thickness,CLAMP_Z))
            .polyline(points).close().extrude(thickness))


def incline(part):
    """後脚の軸を中心にねじとナットを一緒に傾ける。前脚は鏡映。"""
    y = max(RAIL_Y)
    return part.rotate((0,y,AXIS),(1,y,AXIS),-ANGLE)


def pan_screw():
    """M3×10。なべ頭の丸みと十字穴は表示用、ねじ山は公称径で近似。"""
    head = (W("XY",origin=(SCREW_X,MID+HEAD_SEAT,CLAMP_Z))
            .moveTo(0,0).lineTo(HEAD_R,0).lineTo(HEAD_R,-1.15)
            .threePointArc((2.48,-1.62),(1.98,-1.85))
            .threePointArc((1,-1.97),(0,-HEAD_H)).close().revolve(360,(0,0),(0,1)))
    screw = head.union(transverse(HEAD_SEAT,HEAD_SEAT+SCREW_LENGTH,1.5))
    for w,h in ((3.4,.75),(.75,3.4)):
        slot = W("XZ",origin=(SCREW_X,MID+HEAD_SEAT-.65,CLAMP_Z)).rect(w,h).extrude(2)
        screw = screw.cut(slot)
    return screw


def removal_blade(thickness=.4):
    """溝の奥から空洞へ入れる薄い平刃。座面から刃先中央まで2.25 mmの位置まで挿入。"""
    return (W("XY").box(1.5,thickness,15)
            .translate((0,0,7.5)).rotate((0,0,0),(1,0,0),-18)
            .translate((0,2.01,2.25)))


def screw_cap():
    """顎の座面に当たる環状の縁を下に造形。Y+が溝側、Z+が化粧面。"""
    r = CAP_FACE_R
    # シャフト周りの接線と巻き先端のRを、ねじ軸を基準にした断面に変換。
    delta = radians(ANGLE)-FLARE
    cy = TIP_R-RECESS_R-TIP_WALL
    cz = HEAD_SEAT-OFFSET+TIP_R+SLIT/2
    def arc(t):
        return cy-TIP_R*sin(t), cz+TIP_R*cos(t)
    end = asin((cy+r+.1)/TIP_R)
    def front(y):
        return HEAD_SEAT-OFFSET+(HEADROOM-(CLAMP_DISTANCE-y)*sin(delta))/cos(delta)
    def back(y):
        return front(y)-FACE_WALL/cos(delta)
    top = front(r+.1)
    profile = (W("YZ",origin=(-r-.1,0,0)).moveTo(-r-.1,0)
               .lineTo(*arc(end)).threePointArc(arc((end+delta)/2),arc(delta))
               .lineTo(r+.1,top).lineTo(r+.1,0).close().extrude(2*r+.2))
    # 座面側は面取り。化粧面の手前で円形の縁に戻す。
    plug = (W("XZ").polyline([(0,0),(CAP_ROOT_R-.1,0),(CAP_ROOT_R,.1),
                             (CAP_ROOT_R,3.05),(r,3.20),(r,top+.1),(0,top+.1)])
            .close().revolve(360,(0,0),(0,1)))
    # 溝をリブ間の中央に置く。両端を丸めて挿入と抜き取りを案内する。
    rib = (W("XY",origin=(CAP_ROOT_R+RIB_HEIGHT-RIB_R,0,RIB_START))
           .circle(RIB_R).extrude(RIB_END-RIB_START).edges("%CIRCLE").fillet(.26))
    for i in range(RIB_COUNT):
        plug = plug.union(rib.rotate((0,0,0),(0,0,1),360*(i+.5)/RIB_COUNT))
    # 座面を原点とし、ねじ頭を丸ごと避ける。フタの長さは顎の外形だけで決まる。
    floor = r-NOTCH_DEPTH
    inner = floor-.35
    z = NOTCH_BOTTOM
    # 化粧面の平坦部と平行に裏を抜く。溝側の肩は角穴の両脇に残す。
    limit = (W("YZ",origin=(-r,0,0))
             .polyline([(-r,-1),(-r,back(-r)),(r,back(r)),(r,-1)])
             .close().extrude(2*r))
    # 化粧面裏と内周の境目を丸めてから、溝両脇の肩を残す。
    shoulder = (W("YZ",origin=(-r,0,0)).moveTo(CAVITY_SHOULDER,CAVITY_DEPTH)
                .rect(r,top,centered=False).extrude(2*r))
    cavity = (W("XY",origin=(0,0,-1)).circle(CAVITY_R).extrude(top+2)
              .intersect(limit).edges("%ELLIPSE").fillet(CAP_INNER_R)
              .cut(shoulder))
    # 入口の斜面から化粧面裏に沿って中心まで抜き、溝幅内に内周Rを残さない。
    # 座面側は内径の位置で止め、外周とリブを維持する。
    notch = (W("YZ",origin=(-NOTCH_WIDTH/2,0,0))
             .polyline([(floor,top+.2),(floor,front(floor)),(inner,back(inner)),
                        (0,back(0)),(0,CAVITY_DEPTH),(CAVITY_R,CAVITY_DEPTH),
                        (CAVITY_R,z),(r+.2,z),(r+.2,top+.2)])
             .close().extrude(NOTCH_WIDTH))
    return plug.intersect(profile).cut(cavity).cut(notch)


def cap_position(part):
    return incline(part.rotate((0,0,0),(1,0,0),90).translate(
        (SCREW_X,MID+HEAD_SEAT,CLAMP_Z)))


def seated_cap():
    return cap_position(screw_cap())


def paired(part):
    return (part, part.mirror("XZ", (0,MID,0)))


def support():
    """ナット挿入口のない側を造形台に向ける。左右は垂直、前後だけ末広がり。"""
    a = radians(ANGLE)
    tip_z = BEAM_HI+BEAM_R

    def arc(radius, angle):
        return TIP_Y+radius*cos(angle), tip_z-radius*sin(angle)

    # 軸穴の内側まで斜めの割りを延ばし、最後にφ6.2で開口させる。
    r = SLIT/(2*cos(a))
    span = BASE_INNER-OFFSET
    inner = atan2(span,AXIS)+asin(HEADROOM/hypot(span,AXIS))
    bottom_inner = BASE_INNER-BEAM_LO*tan(inner)
    path = (W("YZ",origin=(0,MID,0)).moveTo(0,BEAM_HI)
            .lineTo(TIP_Y,BEAM_HI)
            .threePointArc(arc(BEAM_R,(a+pi/2)/2),arc(BEAM_R,a))
            .lineTo(OFFSET+r,AXIS).lineTo(OFFSET-r,AXIS)
            .lineTo(*arc(TIP_R,a))
            .threePointArc((TIP_Y,tip_z-TIP_R),
                           (TIP_Y-TIP_R*cos(FLARE),tip_z+TIP_R*sin(FLARE)))
            .lineTo(OFFSET-HEADROOM*cos(FLARE),AXIS+HEADROOM*sin(FLARE))
            .threePointArc((OFFSET,AXIS+HEADROOM),
                           (OFFSET+HEADROOM*cos(FLARE),AXIS+HEADROOM*sin(FLARE)))
            .lineTo(BASE,0).lineTo(BASE_INNER,0)
            .lineTo(bottom_inner,BEAM_LO).lineTo(0,BEAM_LO))
    p = path.mirrorY().extrude(WEB)
    p = p.edges("|X").filter(lambda e: abs(e.Center().z-BEAM_LO)<EPS).fillet(BEAM_R)
    p = p.edges("|X and <Z").fillet(2)
    p = p.faces(">X").edges().fillet(.55)
    p = p.faces("<X").edges().fillet(.55)
    for y in RAIL_Y:
        p = p.cut(axle(y,AXIS,BORE_R,-1,WEB+1))
    # 座ぐり前の顎に丸頭の最大径が軸方向に0.3 mmの余裕をもって収まる。
    envelope = incline(transverse(HEAD_SEAT-HEAD_H-.3,HEAD_SEAT+.1,HEAD_R))
    for head in paired(envelope):
        assert head.val().cut(p.val()).Volume()<EPS
    for tool in (incline(transverse(0,HEAD_SEAT,RECESS_R)),
                 incline(transverse(0,HEAD_SEAT+SCREW_LENGTH+.8,1.7)),
                 incline(nut_profile(2.65,5.8,entry=True))):
        for cutter in paired(tool):
            p = p.cut(cutter)
    return p


def layout(length):
    # 既存スタンドを34 mmピッチで最大4台並べる表示例。脚の印刷形状には影響しない。
    span = length-2*WEB
    if not isfinite(length) or span <= CHARGER[0]:
        raise ValueError("充電器と脚が重なります。例示配置には127.8 mmを超える長さが必要です。")
    count = min(4, 1+int((span-STAND_W-2)/PITCH))
    return [(i-(count-1)/2)*PITCH for i in range(count)]


def frame(unit, length):
    """座金とねじはシャフト端の外側。ねじ山は公称径の円筒で代用。"""
    end = length/2
    parts = {}
    right = unit.translate((end-WEB,0,0))
    parts["FootR"] = right
    parts["FootL"] = right.rotate((0,MID,0),(0,MID,1),180)
    screw = incline(pan_screw())
    nut = incline(nut_profile(NUT_THICK,NUT_FLATS).cut(transverse(0,BASE,1.5)))
    for kind, item in (("Clamp",screw), ("Nut",nut), ("Cap",seated_cap())):
        for i, piece in enumerate(reversed(paired(item))):
            placed = piece.translate((end-WEB,0,0))
            parts[f"{kind}R{i}"] = placed
            parts[f"{kind}L{i}"] = placed.mirror("YZ")
    for i,y in enumerate(RAIL_Y):
        rod = axle(y,AXIS,RAIL_R,-end,end)
        # M3めねじの有効深さは参考形状。中心部は中実。
        rod = rod.cut(axle(y,AXIS,1.5,end-7,end+1)).cut(axle(y,AXIS,1.5,-end-1,-end+7))
        parts[f"Bar{i}"] = rod
        washer = axle(y,AXIS,4.5,end,end+.8).cut(axle(y,AXIS,1.6,end-1,end+1))
        bolt = axle(y,AXIS,1.5,end-5.2,end+.8).union(axle(y,AXIS,2.75,end+.8,end+3.8))
        key = W("YZ",origin=(end+2.4,y,AXIS)).polygon(6,2.5,circumscribed=True).extrude(3)
        for name, part in (("Washer",washer), ("Stop",bolt.cut(key))):
            parts[f"{name}R{i}"] = part
            parts[f"{name}L{i}"] = part.mirror("YZ")
    return parts


def check(unit, parts, charger, length, centers):
    end = length/2
    assert unit.val().isValid() and len(unit.val().Solids()) == 1
    x0, _, z0, x1, _, _ = bounds(unit)
    assert abs(z0) < EPS and abs(x0) < EPS and abs(x1-WEB) < EPS
    assert CAVITY_R>HEAD_R and CAVITY_DEPTH>HEAD_H+.15
    assert NOTCH_BOTTOM>CAVITY_DEPTH
    # 座面から奥へ0.1 mmの環状領域が全周で中実であること。
    seat = incline(transverse(HEAD_SEAT,HEAD_SEAT+.1,RECESS_R).cut(
        transverse(0,BASE,CAVITY_R)))
    for ring in paired(seat):
        assert ring.val().cut(unit.val()).Volume()<EPS
    # 刃先が溝奥の開口を通り、フタ裏の空洞に達してもねじ頭には触れない。
    blade = removal_blade()
    assert bounds(blade)[2]<CAVITY_DEPTH
    assert cap_position(blade).val().distance(incline(pan_screw()).val())>EPS
    # 変形前のモデルでは座ぐりを超えるのは縦リブの山だけ。
    assert CAP_ROOT_R<CAP_FACE_R<RECESS_R<CAP_ROOT_R+RIB_HEIGHT
    bore = W("XY",origin=(0,0,-1)).circle(RECESS_R).extrude(10)
    # 内側のRがねじ頭用の円筒空間に張り出さないこと。
    cap = screw_cap().val()
    head_space = W("XY").circle(CAVITY_R).extrude(CAVITY_DEPTH)
    assert cap.intersect(head_space.val()).Volume()<EPS
    excess = cap.cut(bore.val())
    assert len(excess.Solids())==RIB_COUNT
    for peak in excess.Solids():
        box = peak.BoundingBox()
        assert box.zmin>RIB_START and box.zmax<RIB_END
    sweep = incline(transverse(0,HEAD_SEAT,RECESS_R))
    for tool, lid, path in zip(paired(cap_position(blade)),paired(seated_cap()),paired(sweep)):
        assert tool.val().distance(unit.val())>EPS
        assert tool.val().distance(lid.val())>EPS
        assert path.val().intersect(unit.val()).Volume()<EPS
    # 梁の周縁Rを除き、脚の中心まで厚さ8 mmの中実断面が連続する。
    beam = W("XY").box(WEB,2*OFFSET,BEAM_HI-BEAM_LO-1.6).translate(
        (WEB/2,MID,(BEAM_LO+BEAM_HI)/2))
    assert beam.val().cut(unit.val()).Volume()<EPS
    # 軸穴の上は閉じ、スリットは下から梁の上の開口へ抜ける。
    for y in RAIL_Y:
        crown = axle(y,AXIS+(HEADROOM+BORE_R)/2,1.5,0,WEB)
        assert crown.val().cut(unit.val()).Volume()<EPS
    # 板厚中央の断面で、梁の上下の平面につながる前後の円弧を検査。
    section = W("YZ", origin=(WEB/2,0,0)).add(unit.val()).section()
    for z in (BEAM_LO,BEAM_HI):
        arcs = [e for e in section.edges().vals() if e.geomType()=="CIRCLE"
                and any(abs(v.Z-z)<EPS for v in e.Vertices())]
        assert len(arcs)==2 and all(abs(e.radius()-BEAM_R)<EPS for e in arcs)
    tips = [e for e in section.edges().vals() if e.geomType()=="CIRCLE"
            and abs(e.radius()-TIP_R)<EPS]
    for root in arcs:  # 梁上面のR4と顎先のR3は同心。
        assert any((tip.arcCenter()-root.arcCenter()).Length<EPS for tip in tips)
    assert centers[-1]+STAND_W/2 < end-WEB
    for name, part in parts.items():
        assert part.val().isValid() and len(part.val().Solids()) == 1, name
    assert abs(bounds(parts["FootL"])[3]+end-WEB)<EPS
    assert abs(bounds(parts["FootR"])[0]-end+WEB)<EPS
    assert abs(AXIS-RAIL_Z+DESK_Z-CHARGER[2]-GAP) < EPS
    for side, sign in (("R",1), ("L",-1)):
        leg = parts["Foot"+side].val()
        assert abs(leg.distance(charger.val()) - (end-WEB-CHARGER[0]/2)) < EPS
        for i,y in enumerate(RAIL_Y):
            bar = parts[f"Bar{i}"].val()
            clamp = parts[f"Clamp{side}{i}"].val()
            lid = parts[f"Cap{side}{i}"].val()
            assert lid.distance(clamp)>=CAVITY_R-HEAD_R-EPS
            # 座ぐりの通過域は上で検査済み。全リブが同じ締め代で穴の内壁に当たる。
            contact = lid.intersect(leg)
            assert len(contact.Solids())==RIB_COUNT
            assert abs(contact.Volume()-excess.Volume())<EPS
            nut = parts[f"Nut{side}{i}"].val()
            washer = parts[f"Washer{side}{i}"].val()
            bolt = parts[f"Stop{side}{i}"].val()
            assert abs(leg.distance(bar) - (BORE_R-RAIL_R)) < EPS
            assert leg.distance(clamp)<EPS and leg.distance(nut)<EPS
            assert clamp.distance(nut)<EPS
            # 内側面からのナット、中央開口からの頭・軸・プラスドライバーの通過域。
            for path in (nut_profile(NUT_THICK,NUT_FLATS,entry=True),
                         transverse(0,HEAD_SEAT,HEAD_R),
                         transverse(0,HEAD_SEAT+SCREW_LENGTH,1.5),
                         transverse(-60,HEAD_SEAT-HEAD_H,DRIVER_R)):
                swept = paired(incline(path))[1-i].translate((end-WEB,0,0))
                if sign < 0:
                    swept = swept.mirror("YZ")
                assert leg.intersect(swept.val()).Volume()<EPS
            # 外周の壁は貫通させず、ねじ先に余裕を残す。
            cap = paired(incline(transverse(OFFSET+8.6,OFFSET+9.1,1.5)))[1-i]
            assert cap.val().cut(unit.val()).Volume()<EPS
            assert abs(leg.distance(washer))<EPS and bar.distance(washer)<EPS
            assert washer.distance(bolt)<EPS and bar.distance(bolt)<EPS
            # 軸を最後まで通せること、座金の全厚が端面より外にあること。
            assert leg.intersect(axle(y,AXIS,RAIL_R,-end-1,end+1).val()).Volume()<EPS
            assert abs((washer.BoundingBox().xmin if sign>0 else -washer.BoundingBox().xmax)-end)<EPS
            for a,b in ((leg,washer),(leg,clamp),(leg,nut),(clamp,nut),
                        (bar,clamp),(washer,clamp),(leg,bolt),(bar,bolt),(bolt,washer)):
                assert a.intersect(b).Volume()<EPS
    print(f"Rail {length:g} mm, inner span {length-2*WEB:g}, axis Z{AXIS:g}, gap {GAP:g}, {len(centers)} docks")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--length",type=float,default=150,help="組立例のシャフト長 mm")
    length = parser.parse_args().length
    centers = layout(length)
    start_part()
    from build_paths import PRINT, ASSEMBLY, RENDER
    from verify import check_mesh
    from top_cover import make
    unit = support()
    charger = W("XY").box(*CHARGER,centered=(True,True,False)).edges().fillet(3.1)
    parts = frame(unit,length)
    check(unit,parts,charger,length,centers)
    model = cq.Assembly(name="ShaftStand")
    resin = cq.Color(.24,.25,.28)
    model.add(charger,name="Charger",color=cq.Color(.12,.13,.15))
    for name, part in parts.items():
        color = resin if name.startswith(("Foot","Cap")) else cq.Color(.16,.17,.19)
        model.add(part,name=name,color=color)
        export_mesh(part,RENDER/f"Support{name}.stl")
    station = make()
    for name, part in station.items():
        path = RENDER/f"{name}.stl"
        if not path.exists():
            export_mesh(part,path)
    for i,x in enumerate(centers):
        for name, part in station.items():
            if name.startswith("Rail"):
                continue
            obj = part.translate((x,0,LIFT))
            x0, _, z0, x1, _, _ = bounds(obj)
            assert max(abs(x0),abs(x1)) < length/2-WEB
            assert z0 >= CHARGER[2]+GAP-EPS
            if name == "Sleeper":
                assert abs(bounds(obj)[2]-CHARGER[2]-GAP)<EPS
                assert obj.val().distance(charger.val()) >= GAP-EPS
            model.add(obj,name=f"Dock{i}_{name}",color=resin)
    lid = screw_cap()
    cq.exporters.export(lid,str(ASSEMBLY/"ShaftCap.step"))
    cap_path = PRINT/"ShaftCapPrint.stl"
    export_mesh(lid,cap_path)
    check_mesh(cap_path)
    model.export(str(ASSEMBLY/"ShaftStand.step"))
    cq.exporters.export(unit,str(ASSEMBLY/"ShaftFoot.step"))
    flat = unit.rotate((0,0,0),(0,1,0),90).translate((0,0,WEB))
    path = PRINT/"ShaftFootPrint.stl"
    export_mesh(flat,path)
    check_mesh(path)
    (RENDER/"Support.json").write_text(json.dumps(dict(length=length, centers=centers, lift=LIFT)))


if __name__ == "__main__":
    main()
