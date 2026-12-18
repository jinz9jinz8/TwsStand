"""コの字板と従来型4台の机上配置。表示用モデル、単位 mm。"""
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from presentation import (studio, material, walnut_surface, stands, shaft_ends, case_mesh,
                          THICKNESS, WIDTH, HEIGHT, CASE_GAP, aim)
from dimensions import DESK_Z, TOP_Z, SOCKET_Y, SOCKET_Z, CABLE_HEIGHT
from build_paths import IMAGES, OUT

W, D, H, T, R = 180, 130, 65, 5, 10
SHIFT = 0
LIFT = H - DESK_Z
CENTERS = (-52.5, -17.5, 17.5, 52.5)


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


def acrylic():
    # XZ断面の内外を同心円でつなぎ、奥行方向へ押し出す。
    glass = material('Clear acrylic', (.91, .975, .995), roughness=.063)
    shader = glass.node_tree.nodes['Principled BSDF']
    shader.inputs['Transmission Weight'].default_value = 1
    shader.inputs['IOR'].default_value = 1.49
    profile = []
    for radius in (R, R-T):
        half = [(W/2-R+radius*math.cos(i*math.pi/64),
                 R-radius*math.sin(i*math.pi/64)) for i in range(33)]
        half.insert(0, (W/2-R+radius, H))
        path = half + [(-x,z) for x,z in reversed(half)]
        profile.extend(path if radius == R else reversed(path))
    n = len(profile)
    verts = [(x,y,H-z) for y in (-D/2,D/2) for x,z in profile]
    faces = [(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    faces.extend([tuple(range(n)), tuple(reversed(range(n,2*n)))])
    mesh = bpy.data.meshes.new('Bent plate')
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new('Acrylic 180 x 130 x 65', mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    mesh.materials.append(glass)
    for f in mesh.polygons:
        f.use_smooth = len(f.vertices) == 4
    edge = obj.modifiers.new('Polished edge', 'BEVEL')
    edge.width, edge.segments = .48, 5
    obj.modifiers.new('Normals', 'WEIGHTED_NORMAL')
    obj.visible_shadow = False


def upper(scene, black, centers=CENTERS, lift=LIFT, with_rails=True, resin=None):
    old = set(scene.objects)
    _, rails = stands(scene, black, centers, resin=resin)
    if with_rails:
        shaft_ends(bpy.data.materials["Oxide"], black)
    else:
        for rail in rails:
            bpy.data.objects.remove(rail, do_unlink=True)
    for obj in set(scene.objects)-old:
        obj.location += Vector((0, SHIFT, lift))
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
        obj.location = (centers[i], SHIFT, lift+TOP_Z+CASE_GAP)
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


def power(black, rubber, top, centers=CENTERS, side_x=-69):
    # 無記名の参考機器。前面に10ポート、各スタンドに1ポート。
    housing = material('Charger', (.027,.032,.04), roughness=.36)
    steel = material('Connector', (.29,.32,.34), .72, .27)
    dark = material('Port', (.003,.004,.005))
    # 充電器を奥行中央に置き、正面側に折り返し用の34 mmを確保。
    box('Power supply', (0,0,17), (111.8,62,34), housing, 3.1)
    for i in range(10):
        x = (i-4.5)*10.4
        box('Socket rim', (x,31,17), (6.6,.5,14.7), steel, .22)
        box('Socket cavity', (x,31.26,17), (5.7,.22,13.7), dark, .1)
        box('Tongue', (x-1.35,31.42,17), (1.35,.18,11.7), black, .08)
    usb_x = -4.5*10.4
    ac_x = usb_x-4.7
    low = top < LIFT+SOCKET_Z
    turn_z, tangent = ((top+17)/2, (top-17)/4) if low else (50,16)
    for i,x in enumerate(centers):
        u = (i*3-4.5)*10.4
        box('Type A', (u,41.4,17), (8.7,20,16), black, 1.65)
        box('Boot A', (u,54,17), (5.8,8,6.2), rubber, 2.2)
        y = SHIFT+SOCKET_Y
        box('Type C', (x,y+9,top), (12.35,18,CABLE_HEIGHT), black, 1.45)
        box('Boot C', (x,y+21,top), (6,9,5.3), rubber, 2.35)
        cord('USB', [((x,y+25,top),(0,22,0)),
                     (((x+u)/2,93,turn_z),(0,0,-tangent)),
                     ((u,73,17),(0,-7,0)), ((u,57,17),(0,-4,0))], 1.75, rubber)
    # 電源プラグから側壁内へUターンし、端のUSB線と平行な区間で結束。
    box('Mains',(-33,-38,17),(18,16,12),black,2)
    bend_y, side_y, reach, lead = (-45,30,14,9) if low else (-41,23,18,11)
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


def main():
    scene = studio()
    desk(scene)
    black = material('Onyx',(.017,.022,.029),roughness=.34)
    rubber = material('Cable',(.012,.015,.019),roughness=.49)
    before = set(scene.objects)
    top = upper(scene, black)
    upper_parts = set(scene.objects) - before
    power(black, rubber, top)
    acrylic()
    for light, pos, size, power_w in zip([o for o in scene.objects if o.type=='LIGHT'],
            [(-90,180,340),(210,-165,265),(235,170,110)], [235,175,135], [1350000,1650000,430000]):
        light.location = pos
        light.data.size = size
        light.data.energy = power_w
        aim(light,58)
    scene.world.node_tree.nodes['Background'].inputs[0].default_value = (.48,.51,.59,1)
    scene.cycles.max_bounces = 12
    scene.cycles.transmission_bounces = 10
    scene.cycles.sample_clamp_indirect = 3
    scene.camera.data.type = 'PERSP'
    scene.camera.data.lens = 53
    scene.camera.data.clip_end = 2500
    preview = '--draft' in sys.argv
    scene.cycles.samples = 5 if preview else 48
    scene.render.resolution_x, scene.render.resolution_y = (840,570) if preview else (2100,1425)
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = .001
    for name, pos in [('Organizer', (240,433,255)), ('OrganizerFront', (-245,-440,252)),
                      ('OrganizerRouting', (-93,245,500))]:
        scene.camera.location = pos
        if name == 'OrganizerRouting':
            # 配線の確認用。上段のスタンドだけを非表示にして上から見る。
            for obj in upper_parts:
                obj.hide_render = True
            scene.camera.data.type = 'ORTHO'
            scene.camera.data.ortho_scale = 345
            aim(scene.camera, 0)
            scene.camera.location.y += 2
        else:
            aim(scene.camera,55)
        scene.render.filepath = str((OUT if preview else IMAGES)/(name+'.png'))
        bpy.ops.render.render(write_still=True)
        if not preview and name == "Organizer":
            scene.render.filepath = "//Organizer.png"
            bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "Organizer.blend"), compress=True)


if __name__ == '__main__':
    main()
