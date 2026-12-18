"""従来型スタンドの左右の脚。机を Z=0、単位 mm とする。"""
import argparse
import json
from math import isfinite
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
PITCH = 34.
EPS = 1.e-5


BORE_R = 3.1
SLIT = 1.
BEND_R = 2.5
CLAMP_Z = AXIS-8
HEAD_SEAT, NUT_SEAT = 31.5, 18.5  # 中心からの距離
SCREW_LENGTH = 16.


def transverse(start, end, radius=None, flats=None):
    """Y+側の横穴と締結部品。六角形はX方向に二面幅を取る。"""
    plane = W("XZ", origin=(WEB/2, MID+end, CLAMP_Z))
    profile = plane.circle(radius) if radius else plane.polygon(6, flats, circumscribed=True)
    return profile.extrude(end-start)


def slit():
    """軸穴の真下から、同心の四分円で脚の内側へ抜く。"""
    y = max(RAIL_Y)-BEND_R
    z = CLAMP_Z-3
    r, R = BEND_R-SLIT/2, BEND_R+SLIT/2
    return (W("YZ", origin=(-1,0,0)).moveTo(y+R,AXIS).lineTo(y+R,z)
            .radiusArc((y,z-R),R).lineTo(MID,z-R).lineTo(MID,z-r)
            .lineTo(y,z-r).radiusArc((y+r,z),-r).lineTo(y+r,AXIS)
            .close().extrude(WEB+2))


def paired(part):
    return (part, part.mirror("XZ", (0,MID,0)))


def support():
    """内側を造形台に向ける。左右は垂直、前後だけ末広がり。"""
    top = AXIS+HEADROOM
    side = [(32,top), (BASE,0), (22,0), (14,AXIS-4)]
    outline = [(MID+y,z) for y,z in side + [(-y,z) for y,z in reversed(side)]]
    p = W("YZ").polyline(outline).close().extrude(WEB)
    p = p.edges("|X and >Z").fillet(8)
    p = p.edges("|X").filter(lambda e: abs(e.Center().z-(AXIS-4)) < EPS).fillet(5)
    p = p.edges("|X and <Z").fillet(2)
    p = p.faces(">X").edges().fillet(.8)
    p = p.faces("<X").edges().fillet(.7)
    for y in RAIL_Y:
        p = p.cut(axle(y,AXIS,BORE_R,-1,WEB+1))
    for tool in (slit(), transverse(0, BASE, 1.7), transverse(HEAD_SEAT, BASE, 3.2),
                 transverse(0, NUT_SEAT, flats=5.8)):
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
    screw = transverse(HEAD_SEAT-SCREW_LENGTH, HEAD_SEAT, 1.5).union(
        transverse(HEAD_SEAT, HEAD_SEAT+3, 2.75)).cut(
        transverse(HEAD_SEAT+1.5, HEAD_SEAT+4, flats=2.5))
    nut = transverse(NUT_SEAT-2.4, NUT_SEAT, flats=5.5).cut(transverse(0, NUT_SEAT+1, 1.5))
    for kind, item in (("Clamp",screw), ("Nut",nut)):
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
            nut = parts[f"Nut{side}{i}"].val()
            washer = parts[f"Washer{side}{i}"].val()
            bolt = parts[f"Stop{side}{i}"].val()
            assert abs(leg.distance(bar) - (BORE_R-RAIL_R)) < EPS
            assert leg.distance(clamp)<EPS and leg.distance(nut)<EPS
            assert clamp.distance(nut)<EPS
            # 内側からナット、外側からボルトを通す全経路を掃引体で検査。
            for path in (transverse(0,NUT_SEAT,flats=5.5),
                         transverse(HEAD_SEAT,BASE+10,2.75),
                         transverse(HEAD_SEAT-SCREW_LENGTH,BASE+10,1.5)):
                swept = paired(path)[1-i].translate((end-WEB,0,0))
                if sign < 0:
                    swept = swept.mirror("YZ")
                assert leg.intersect(swept.val()).Volume()<EPS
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
        color = resin if name.startswith("Foot") else cq.Color(.16,.17,.19)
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
    model.export(str(ASSEMBLY/"ShaftStand.step"))
    cq.exporters.export(unit,str(ASSEMBLY/"ShaftFoot.step"))
    flat = unit.rotate((0,0,0),(0,1,0),-90)
    path = PRINT/"ShaftFootPrint.stl"
    export_mesh(flat,path)
    check_mesh(path)
    (RENDER/"Support.json").write_text(json.dumps(dict(length=length, centers=centers, lift=LIFT)))


if __name__ == "__main__":
    main()
