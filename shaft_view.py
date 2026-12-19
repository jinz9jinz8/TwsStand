"""机上の左右独立脚。blender -b -P shaft_view.py [-- --draft]"""
import json
import math
import sys
from pathlib import Path
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_paths import IMAGES, RENDER, OUT
from dimensions import TOP_Z, SOCKET_Y, SOCKET_Z, CABLE_HEIGHT
from presentation import (studio, material, aim, neutral_background, black_resin,
                          walnut_surface, stands, case_mesh, THICKNESS, WIDTH, HEIGHT, CASE_GAP)


def box(name, center, size, mat, radius=0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat)
    if radius:
        edge = obj.modifiers.new('Edge', 'BEVEL')
        edge.width, edge.segments = radius, 6
        obj.modifiers.new('Normals', 'WEIGHTED_NORMAL')
    return obj


def cord(name, points, radius, mat):
    curve = bpy.data.curves.new(name, 'CURVE')
    curve.dimensions = '3D'
    curve.bevel_depth, curve.bevel_resolution = radius, 5
    curve.resolution_u = 36
    curve.use_fill_caps = True
    line = curve.splines.new('BEZIER')
    line.bezier_points.add(len(points)-1)
    for knot, (center, tangent) in zip(line.bezier_points, points):
        knot.co = center
        knot.handle_left = Vector(center) - Vector(tangent)
        knot.handle_right = Vector(center) + Vector(tangent)
    obj = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(obj)
    curve.materials.append(mat)


def upper(scene, black, centers, lift, resin):
    old = set(scene.objects)
    housings, rails = stands(scene, black, centers)
    # シャフトはリフト用の長さで生成したものを使う。
    for rail in rails:
        bpy.data.objects.remove(rail, do_unlink=True)
    for housing in housings:
        for part in housing:
            part.active_material = resin
    for obj in set(scene.objects)-old:
        obj.location.z += lift
    for i, size, color in [(0,(31,72,47),(.043,.052,.071)),
                           (2,(23,48,52),(.91,.89,.81)),
                           (3,(27,60,39),(.043,.116,.275))]:
        if i >= len(centers):
            continue
        mesh = case_mesh()
        mesh.materials.append(material('Porcelain', color, roughness=.31))
        mesh.materials.append(black)
        obj = bpy.data.objects.new('Earbuds', mesh)
        scene.collection.objects.link(obj)
        obj.location = (centers[i], 0, lift+TOP_Z+CASE_GAP)
        obj.scale = (size[0]/THICKNESS, size[1]/WIDTH, size[2]/HEIGHT)
    return lift+SOCKET_Z


def tie(ac, usb, y, z):
    """径の異なる2本に沿うバンド。XZ断面は2円と外接線。"""
    strap = material('Cable tie', (.26,.35,.39), roughness=.42)
    angle = math.acos((2.7-1.75)/(usb-ac))
    verts, faces = [], []
    for dy, extra in ((-1.8,.12), (1.8,.12), (1.8,.9), (-1.8,.9)):
        for x, r, start, end in ((usb,1.75,-angle,angle),
                                 (ac,2.7,angle,2*math.pi-angle)):
            for i in range(33):
                a = start + (end-start)*i/32
                verts.append((x+(r+extra)*math.cos(a), y+dy, z+(r+extra)*math.sin(a)))
    for j in range(4):
        for i in range(66):
            u, v = j*66, (j+1)%4*66
            k = (i+1)%66
            faces.append((u+i,u+k,v+k,v+i))
    mesh = bpy.data.meshes.new('Band')
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new('USB + AC', mesh)
    bpy.context.collection.objects.link(obj)
    mesh.materials.append(strap)
    edge = obj.modifiers.new('Edge', 'BEVEL')
    edge.width, edge.segments = .13, 3
    box('Lock', (ac+1.6,y,z+4.4), (4.6,4.8,2.6), strap,.43)


def power(black, rubber, top, centers, side_x):
    # 無記名の参考機器。前面に10ポート、各スタンドに1ポート。
    housing = material('Charger', (.027,.032,.04), roughness=.36)
    steel = material('Connector', (.29,.32,.34), .72, .27)
    dark = material('Port', (.003,.004,.005))
    # 充電器を奥行中央に置き。
    box('Power supply', (0,0,17), (111.8,62,34), housing, 3.1)
    for i in range(10):
        x = (i-4.5)*10.4
        box('Socket rim', (x,31,17), (6.6,.5,14.7), steel, .22)
        box('Socket cavity', (x,31.26,17), (5.7,.22,13.7), dark, .1)
        box('Tongue', (x-1.35,31.42,17), (1.35,.18,11.7), black, .08)
    usb_x = -4.5*10.4
    ac_x = usb_x-4.7
    turn_z, tangent = (top+17)/2, (top-17)/4
    for i,x in enumerate(centers):
        u = (i*3-4.5)*10.4
        box('Type A', (u,41.4,17), (8.7,20,16), black, 1.65)
        box('Boot A', (u,54,17), (5.8,8,6.2), rubber, 2.2)
        y = SOCKET_Y
        box('Type C', (x,y+9,top), (12.35,18,CABLE_HEIGHT), black, 1.45)
        box('Boot C', (x,y+21,top), (6,9,5.3), rubber, 2.35)
        cord('USB', [((x,y+25,top),(0,22,0)),
                     (((x+u)/2,93,turn_z),(0,0,-tangent)),
                     ((u,73,17),(0,-7,0)), ((u,57,17),(0,-4,0))], 1.75, rubber)
    # 電源プラグから脚の内側へUターンし、端のUSB線と平行な区間で結束。
    box('Mains',(-33,-38,17),(18,16,12),black,2)
    bend_y, side_y, reach, lead = -45,30,14,9
    cord('AC', [((-33,-45,17),(0,-9,0)),((-49,-61,17),(-9,0,0)),
                ((side_x,bend_y,17),(0,lead,0)),((side_x,side_y,17),(0,reach,0)),
                ((ac_x,66,17),(0,7,0)),((ac_x,75,17),(0,7,0)),
                ((-73,115,2.7),(-19,16,0)),((-420,290,2.7),(-115,35,0))], 2.7, rubber)
    tie(ac_x, usb_x, 69, 17)


def desk(scene):
    floor = scene.objects['Plane']
    floor.location.z = 0
    floor.data.materials[0] = walnut_surface()
    graphite = material('Graphite', (.042,.05,.063), .35, .31)
    paper = material('Paper', (.82,.75,.62), roughness=.7)
    cover = material('Linen', (.03,.082,.077), roughness=.65)
    for z in (.7,13):
        box('Journal',(-207,-4,z),(143,203,1.4),cover,.68)
    box('Pages',(-207,-4,6.8),(139,198,11),paper,.95)
    box('Elastic',(-150,-4,14),(6,203,.75),graphite,.32)
    # アルミ軸のペン
    for y,h,r,mat in [(0,128,4.1,graphite),(-65,2,4.15,paper),(-71,10,4,graphite)]:
        bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=r,depth=h,
            location=(-117,y,4.1),rotation=(math.pi/2,0,0))
        bpy.context.object.data.materials.append(mat)
    box('Clip',(-117,46,8.5),(2.9,35,1.1),graphite,.5)
    box('Clip base',(-117,60,7.9),(3,5,2),graphite,.4)


def draw():
    cfg = json.loads((RENDER/'Support.json').read_text())
    length, lift, centers = cfg['length'], cfg['lift'], cfg['centers']
    scene = studio()
    black = material('Onyx',(.017,.022,.029),roughness=.34)
    rubber = material('Rubber',(.012,.015,.019),roughness=.49)
    resin = black_resin()
    metal = material('Satin steel',(.34,.38,.44),.83,.24)
    for file in sorted(RENDER.glob('Support*.stl')):
        bpy.ops.wm.stl_import(filepath=str(file))
        name = file.stem[7:]
        mat = resin if name.startswith(("Foot","Cap")) else rubber if name.startswith('Washer') else metal
        bpy.context.object.data.materials.append(mat)
    draft = '--draft' in sys.argv
    scene.cycles.samples = 5 if draft else 32
    scene.render.resolution_percentage = 44 if draft else 100

    def view(name, pos, scale, z):
        scene.render.resolution_x, scene.render.resolution_y = 1800,1200
        scene.camera.location = pos
        aim(scene.camera,z)
        scene.camera.data.ortho_scale = scale
        scene.render.filepath = str((OUT if draft else IMAGES)/(name+'.png'))
        bpy.ops.render.render(write_still=True)

    neutral_background(scene)
    scene.objects['Plane'].location.z = 0
    view('ShaftFrame', (270,-380,211), length+79, 27)
    before = set(scene.objects)
    desk(scene)
    for prop in set(scene.objects)-before:
        prop.location.x -= max(0, length/2-75)
    top = upper(scene,black,centers,lift,resin)
    if length >= 146:
        power(black,rubber,top,centers,side_x=-61.5)
    else:
        # 狭い脚間にACコードを通す前提は置かない。
        box('Power supply',(0,0,17),(111.8,62,34),black,3.1)
    for light,pos,size,watts in zip([o for o in scene.objects if o.type=='LIGHT'],
            [(-90,180,340),(210,-165,265),(235,170,110)],[235,175,135],[1350000,1650000,430000]):
        light.location, light.data.size, light.data.energy = pos,size,watts
        aim(light,52)
    view('ShaftDesk', (305,415,224), length+114, 51)
    if not draft:
        scene.render.filepath = "//images/ShaftDesk.png"
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"ShaftDesk.blend"),compress=True)
    view('ShaftFront', (-195,-475,151), length+104, 51)


if __name__ == '__main__':
    draw()
