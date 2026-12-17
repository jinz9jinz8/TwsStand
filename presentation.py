"""通常は4台連結、--assembly は分解図、--all --views 保存先 は通常ビルド用。"""
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_paths import IMAGES, RENDER, assembly_parts
from dimensions import RAIL_R, SOCKET_Y, SOCKET_Z, CABLE_HEIGHT, FASTENERS, SCREW_YS, LID_Y0, STOP_Y, DESK_Z, TOP_Z, RAIL_Y, RAIL_Z

from dimensions import STAND_CENTERS as POSITIONS
# READMEのケース寸法例。底の隙間、角の丸み、蓋の位置は外観用の仮定。
THICKNESS, WIDTH, HEIGHT = 25.9, 67.31, 50.07
CASE_GAP = 0.5


def material(name, color, metallic=0, roughness=.38):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    shader = mat.node_tree.nodes['Principled BSDF']
    shader.inputs['Base Color'].default_value = (*color, 1)
    shader.inputs['Metallic'].default_value = metallic
    shader.inputs['Roughness'].default_value = roughness
    return mat


def black_resin():
    # 台とカバーに共通の半艶黒。実物の測色値ではなく描画用の近似。
    return material('Black Resin', (.008, .009, .011), roughness=.42)


def aim(obj, height):
    direction = Vector((0, 0, height)) - obj.location
    obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()


def studio():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 22
    scene.cycles.use_denoising = True
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.world = bpy.data.worlds.new('Studio')
    scene.world.use_nodes = True
    scene.world.node_tree.nodes['Background'].inputs[0].default_value = (.56, .60, .68, 1)
    for position, power, size in [
        ((-48, -120, 148), 380000, 130),
        ((25, 108, 120), 240000, 95),
        ((156, -20, 66), 105000, 115),
    ]:
        bpy.ops.object.light_add(type='AREA', location=position)
        light = bpy.context.object
        light.data.energy = power
        light.data.size = size
        aim(light, 7)
    bpy.ops.mesh.primitive_plane_add(size=3000, location=(0, 0, DESK_Z - .01))
    bpy.context.object.data.materials.append(material('Grey', (.37, .397, .425)))
    bpy.ops.object.camera_add()
    scene.camera = bpy.context.object
    scene.camera.data.type = 'ORTHO'
    scene.camera.data.clip_end = 2000
    return scene


def walnut_surface():
    """天板の長手方向に木目を伸ばす。座標は組立モデルと同じmm単位。"""
    wood = material('Walnut desk', (.3, .15, .07), roughness=.52)
    nodes = wood.node_tree.nodes
    link = wood.node_tree.links.new
    coords = nodes.new('ShaderNodeTexCoord')
    stretch = nodes.new('ShaderNodeVectorMath')
    stretch.operation = 'MULTIPLY'
    stretch.inputs[1].default_value = (.009, .21, 1)
    link(coords.outputs['Object'], stretch.inputs[0])
    grain = nodes.new('ShaderNodeTexNoise')
    grain.inputs['Scale'].default_value = 1
    grain.inputs['Detail'].default_value = 5
    grain.inputs['Roughness'].default_value = .62
    grain.inputs['Distortion'].default_value = .25
    link(stretch.outputs[0], grain.inputs['Vector'])
    tones = nodes.new('ShaderNodeValToRGB')
    dark, light = tones.color_ramp.elements
    dark.position, dark.color = .22, (.12, .046, .021, 1)
    light.position, light.color = .78, (.46, .245, .115, 1)
    link(grain.outputs['Fac'], tones.inputs['Fac'])
    link(tones.outputs['Color'], nodes['Principled BSDF'].inputs['Base Color'])
    return wood


def stands(scene, black, positions=POSITIONS):
    resin = black_resin()
    metal = material('USB', (.59, .62, .64), .94, .22)
    rail = material('Oxide', (.041, .045, .052), .65, .27)
    colors = {
        'Cover': resin,
        'Sleeper': resin,
        'Plug': metal, 'Nut': metal, 'Screw': rail,
    }
    housings = [[] for _ in positions]
    shafts = []
    for name in assembly_parts():
        bpy.ops.wm.stl_import(filepath=str(RENDER / f'{name}.stl'))
        obj = bpy.context.object
        if name.startswith('Rail'):
            shafts.append(obj)
            obj.data.materials.append(rail)
            continue
        obj.data.materials.append(colors.get(name.rstrip('0123'), black))
        for i, x in enumerate(positions):
            part = obj if i == 0 else obj.copy()
            if i:
                scene.collection.objects.link(part)
            part.location.x = x
            if name in ('Cover', 'Sleeper'):
                housings[i].append(part)
    return housings, shafts


def case_mesh():
    """高さごとの角丸長方形をつなぐ。蓋の継ぎ目だけを細くくぼませる。"""
    radius = 12.4
    dx, dy = THICKNESS / 2 - radius, WIDTH / 2 - radius
    angles = [math.pi * i / 48 for i in range(25)]
    profiles = [(12.1 * (1 - math.cos(t)), 12.05 * (1 - math.sin(t))) for t in angles]
    profiles.extend([(33, 0), (33.25, .045), (33.33, .15), (33.36, .38),
                     (33.55, .38), (33.6, .15), (33.7, .04), (34, 0)])
    profiles.extend((HEIGHT - 12.1 * (1 - math.sin(t)), 12.05 * (1 - math.cos(t)))
                    for t in angles)
    verts, faces = [], []
    for z, inset in profiles:
        for j, (cx, cy) in enumerate([(dx, dy), (-dx, dy), (-dx, -dy), (dx, -dy)]):
            for k in range(33):
                angle = math.pi / 2 * (j + k / 32)
                verts.append((cx + (radius - inset) * math.cos(angle),
                              cy + (radius - inset) * math.sin(angle), z))
    ring = len(verts) // len(profiles)
    for i in range(len(profiles) - 1):
        for j in range(ring):
            u, v = i * ring + j, i * ring + (j + 1) % ring
            faces.append((u, v, v + ring, u + ring))
    faces.extend([tuple(reversed(range(ring))), tuple(range(len(verts) - ring, len(verts)))])
    mesh = bpy.data.meshes.new('TWS')
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    for face in mesh.polygons:
        face.use_smooth = True
        if 33.33 < face.center.z < 33.6:
            face.material_index = 1
    return mesh


def render(scene, name, position, width, height, scale, target_z, offset_x=0):
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.camera.location = position
    aim(scene.camera, target_z)
    scene.camera.location.x += offset_x
    scene.camera.data.ortho_scale = scale
    scene.render.filepath = str(IMAGES / f'{name}.png')
    bpy.ops.render.render(write_still=True)


def neutral_background(scene):
    scene.world.node_tree.nodes['Background'].inputs[0].default_value = (.72, .72, .72, 1)
    floor = scene.objects['Plane'].active_material.node_tree.nodes['Principled BSDF']
    floor.inputs['Base Color'].default_value = (.33, .33, .33, 1)
    floor.inputs['Emission Color'].default_value = (1, 1, 1, 1)
    floor.inputs['Emission Strength'].default_value = .69


def shaft_ends(rail, rubber):
    """描画専用の抜け止め。シャフト端に外径9の座金とM3六角穴付きボルト頭を置く。"""
    def cylinder(radius, depth, x, vertices=64):
        bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth,
            rotation=(0, math.pi/2, 0), location=(side*(75+x), y, RAIL_Z))
        return bpy.context.object

    for y in RAIL_Y:
        for side in (-1, 1):
            washer = cylinder(4.5, .8, .4)
            washer.data.materials.append(rubber)
            head = cylinder(2.75, 3, 2.3)
            head.data.materials.append(rail)
            socket = cylinder(2.5/math.sqrt(3), 2, 3.4, 6)
            cut = head.modifiers.new('Hex', 'BOOLEAN')
            cut.operation = 'DIFFERENCE'
            cut.object = socket
            socket.hide_render = True
            bevel = head.modifiers.new('Edge', 'BEVEL')
            bevel.width = .12
            bevel.segments = 3


def spacing_views(directory):
    """軸と両端の台を動かさず、同一の正投影で4台と3台を比較する。"""
    for positions in (POSITIONS, (POSITIONS[0], 0, POSITIONS[-1])):
        scene = studio()
        black = material('Body', (.014, .015, .018))
        stands(scene, black, positions)
        shaft_ends(bpy.data.materials['Oxide'], black)
        mesh = case_mesh()
        mesh.materials.append(material('Porcelain', (.78, .81, .84), roughness=.32))
        mesh.materials.append(black)
        for x in positions:
            case = bpy.data.objects.new('Case', mesh)
            scene.collection.objects.link(case)
            case.location = (x, 0, TOP_Z + CASE_GAP)
        render(scene, directory / f'Spacing{len(positions)}',
               (0, -320, 104), 1840, 1120, 184, 32)


def front_back(scene, directory):
    neutral_background(scene)
    black = material('Black', (.013, .015, .019))
    stands(scene, black, positions=POSITIONS)
    shaft_ends(bpy.data.materials['Oxide'], black)
    render(scene, directory / 'Front', (140, -280, 166), 1920, 1080, 205, 16)
    render(scene, directory / 'Back', (110, 280, 122), 1920, 1080, 205, 16)


def exploded_view(scene):
    """単体の分解図。ねじ軸と端子の位置を保ち、Oリングは手前に引き出す。"""
    neutral_background(scene)
    metal = material('Steel', (.42, .445, .46), .65, .35)
    black = material('Black', (.025, .028, .035))
    # 分解図では印刷部品だけを色分けする。
    layout = {
        'Cover': (0, 60, material('Powder Blue', (.27, .52, .84))),
        **{f'Nut{i}': (0, 60, metal) for i in range(len(FASTENERS))},
        'Body': (0, 39, black),
        'Plug': (0, 39, material('USB', (.58, .63, .69), .48, .32)),
        'Sleeper': (0, 3, material('Mint', (.23, .72, .49))),
        'Seal0': (24, 3, black),
        'Seal1': (24, 3, black),
        **{f'Screw{i}': (0, 1, black) for i in range(len(FASTENERS))},
    }
    for name, (x, z, mat) in layout.items():
        bpy.ops.wm.stl_import(filepath=str(RENDER / f'{name}.stl'))
        obj = bpy.context.object
        dy = 0
        if name.startswith("Nut"):
            y = FASTENERS[int(name[3:])][1]
            dy = (LID_Y0 - 6 if y == SCREW_YS[0] else STOP_Y + 6) - y
        obj.location = (x, dy, z if name.startswith("Screw") else z+23)
        obj.data.materials.append(mat)
    render(scene, 'Assembly', (185, 110, 172), 1440, 1800, 158, 54)


def single_view(scene):
    neutral_background(scene)
    black = material('Black', (.013, .015, .019))
    stands(scene, black, positions=(0,))
    for obj in scene.objects:
        if obj.type == 'MESH' and obj.name.startswith('Rail'):
            obj.hide_render = True
    render(scene, 'TopCover', (140, 108, 265), 1520, 1280, 91, 12)
    render(scene, 'RoundFront', (220, -125, 145), 1520, 1120, 86, 12)
    render(scene, "Side", (300, 0, 30), 1600, 760, 76, 15)


def cover_underside(scene):
    neutral_background(scene)
    bpy.ops.wm.stl_import(filepath=str(RENDER / "Cover.stl"))
    cover = bpy.context.object
    cover.data.materials.append(black_resin())
    cover.rotation_euler.y = math.pi
    cover.location.z = TOP_Z + DESK_Z
    render(scene, "CoverUnderside", (75, -195, 190), 1440, 1260, 59, 8)


def desk_view(scene):
    """実使用の外観例。ケース寸法と配線は描画用の仮定。"""
    positions = (-57, -14, 18, 55)
    black = material('Body', (.014, .015, .018))
    stands(scene, black, positions)
    shaft_ends(bpy.data.materials['Oxide'], black)
    for i, size, color in [
        (0, (31, 72, 47), (.033, .039, .051)),
        (2, (23, 48, 52), (.85, .84, .80)),
        (3, (27, 60, 39), (.038, .105, .21)),
    ]:
        mesh = case_mesh()
        mesh.materials.append(material('Case', color, roughness=.29))
        mesh.materials.append(black)
        case = bpy.data.objects.new('Case', mesh)
        scene.collection.objects.link(case)
        case.location = (positions[i], 0, TOP_Z + CASE_GAP)
        case.scale = (size[0] / THICKNESS, size[1] / WIDTH, size[2] / HEIGHT)

    rubber = material('Cable', (.012, .013, .016), roughness=.55)
    # 正面から右へ曲げ、外径3.2の4本を2列2段に集める。
    tie_x, tie_y = 105, 91
    radius = 1.6
    inner = radius * (1 + math.sqrt(2))
    tie_z = DESK_Z + inner + .65
    for i, x in enumerate(positions):
        # コネクタはCADのクリアランス確認用ゲージに合わせる。
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, SOCKET_Y + 9, SOCKET_Z))
        plug = bpy.context.object
        plug.dimensions = (12.35, 18, CABLE_HEIGHT)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        bevel = plug.modifiers.new('Rounded housing', 'BEVEL')
        bevel.width, bevel.segments = 1.45, 8
        plug.modifiers.new('Normals', 'WEIGHTED_NORMAL')
        plug.data.materials.append(black)
        bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=2.5, radius2=1.85,
                                        depth=8, rotation=(-math.pi / 2, 0, 0),
                                        location=(x, SOCKET_Y + 21.8, SOCKET_Z))
        bpy.context.object.data.materials.append(rubber)
        cord = bpy.data.curves.new('Cord', 'CURVE')
        cord.dimensions = '3D'
        cord.bevel_depth = radius
        cord.bevel_resolution = 5
        cord.resolution_u = 32
        path = cord.splines.new('BEZIER')
        y = tie_y + (radius if i < 2 else -radius)
        z = tie_z + (radius if i % 2 else -radius)
        turn = (x + 37, y + (12, 6, 2, 0)[i], z)
        # 各点の前後で接線方向を揃え、結束部以降は平行にする。
        path.bezier_points.add(3)
        for point, co, before, after in zip(path.bezier_points, [
            (x, SOCKET_Y + 25, SOCKET_Z), turn,
            (tie_x - 5, y, z), (260, y, z),
        ], [(0, 0, 0), (22, 0, 0), (3, 0, 0), (40, 0, 0)],
           [(0, 27, 0), ((tie_x - 5 - turn[0]) / 3, 0, 0), (40, 0, 0), (0, 0, 0)]):
            point.co = co
            point.handle_left = Vector(co) - Vector(before)
            point.handle_right = Vector(co) + Vector(after)
        cord.materials.append(rubber)
        scene.collection.objects.link(bpy.data.objects.new('Cable', cord))
    nylon = material('Cable tie', (.034, .037, .043), roughness=.36)
    bpy.ops.mesh.primitive_circle_add(vertices=64, radius=inner + .32, rotation=(0, math.pi/2, 0),
                                     location=(tie_x, tie_y, tie_z))
    band = bpy.context.object
    bpy.ops.object.convert(target='CURVE')
    band.data.dimensions = '2D'
    band.data.fill_mode = 'NONE'
    band.data.extrude = 1.7
    band.data.bevel_depth = .32
    band.data.materials.append(nylon)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(tie_x, tie_y, tie_z + inner + .9))
    lock = bpy.context.object
    lock.dimensions = (4.8, 5, 3)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    edge = lock.modifiers.new('Edges', 'BEVEL')
    edge.width, edge.segments = .45, 4
    lock.data.materials.append(nylon)
    render(scene, 'Desk', (140, -310, 227), 1680, 1120, 263, 37, offset_x=25)
    render(scene, 'DeskRear', (-147, 310, 178), 1680, 1120, 264, 17, offset_x=25)


def luminous_resin():
    """蓄光後の残光の外観例。輝度は実測値ではない。"""
    resin = material('Glow resin', (.55, .78, .4), roughness=.48)
    nodes = resin.node_tree.nodes
    shader = nodes['Principled BSDF']
    shader.inputs['Emission Color'].default_value = (.25, 1, .34, 1)
    # 斜めから見た輪郭は放射を弱め、丸みを残す。
    facing = nodes.new('ShaderNodeLayerWeight')
    strength = nodes.new('ShaderNodeMapRange')
    strength.inputs['To Min'].default_value = .72
    strength.inputs['To Max'].default_value = .23
    link = resin.node_tree.links.new
    link(facing.outputs['Facing'], strength.inputs['Value'])
    link(strength.outputs['Result'], shader.inputs['Emission Strength'])
    return resin


def translucent_parts(scene, shafts):
    """外観検討専用。透過率、屈折率、キャップ寸法は仮定。"""
    def optical(name, color, roughness, transmission, ior):
        mat = material(name, color, roughness=roughness)
        shader = mat.node_tree.nodes['Principled BSDF']
        shader.inputs['Transmission Weight'].default_value = transmission
        shader.inputs['IOR'].default_value = ior
        return mat

    frost = optical('Frosted resin', (.83, .94, .99), .32, .83, 1.49)
    polycarbonate = optical('Polycarbonate rod', (.97, .99, 1), .12, 1, 1.585)
    silicone = optical('Silicone', (.89, .95, .98), .26, .78, 1.41)
    scene.cycles.samples = 48
    scene.cycles.max_bounces = 18
    scene.cycles.transmission_bounces = 14
    for shaft in shafts:
        shaft.hide_render = True  # 中空シャフトをポリカーボネート中実丸棒に置き換える
    for y in RAIL_Y:
        bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=RAIL_R, depth=150,
            rotation=(0, math.pi/2, 0), location=(0, y, RAIL_Z))
        rod = bpy.context.object
        rod.data.materials.append(polycarbonate)
        for side in (-1, 1):
            bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=4.5, depth=5,
                rotation=(0, math.pi/2, 0), location=(side*75, y, RAIL_Z))
            cap = bpy.context.object
            cap.data.materials.append(silicone)
            edge = cap.modifiers.new('Rounded lip', 'BEVEL')
            edge.width, edge.segments = .55, 5
            bore = cap.modifiers.new('Rod socket', 'BOOLEAN')
            bore.operation = 'DIFFERENCE'
            bore.object = rod
    return frost


def main():
    if '--desk' in sys.argv:
        desk_view(studio())
        return
    if "--assembly" in sys.argv or "--all" in sys.argv:
        exploded_view(studio())
        if '--all' in sys.argv:
            single_view(studio())
            cover_underside(studio())
        if "--views" in sys.argv:
            directory = Path(sys.argv[sys.argv.index("--views") + 1])
            spacing_views(directory)
            front_back(studio(), directory)
        if "--all" not in sys.argv:
            return
    scene = studio()
    black = material('Body', (.014, .015, .018))
    housings, shafts = stands(scene, black)
    render(scene, 'FourStands', (185, -262, 133), 1600, 900, 185, 13)
    graphite = material('Graphite', (.028, .032, .04), .06, .32)
    ivory = material('Ivory', (.84, .832, .80), 0, .29)
    cases = []
    for x in POSITIONS:
        mesh = case_mesh()
        mesh.materials.append(graphite)
        mesh.materials.append(black)
        case = bpy.data.objects.new('Case', mesh)
        scene.collection.objects.link(case)
        case.location = (x, 0, TOP_Z + CASE_GAP)
        cases.append(case)

    white_surface = material('White desk', (.98, .98, .98), roughness=.62)
    ivory_surface = material('Ivory desk', (.95, .837, .65), roughness=.62)

    def render_cases(suffix, colors, surface):
        scene.objects['Plane'].active_material = surface
        for case, color in zip(cases, colors, strict=True):
            case.data.materials[0] = color
        render(scene, 'FourStandsInUse' + suffix, (160, -310, 160), 1680, 1120, 201, 38)
        render(scene, 'FourStandsLow' + suffix, (142, -345, 83), 1680, 1000, 196, 37)

    def recolor(resins, shaft):
        # 同じメッシュの複製でも、台ごとにカバーと本体を同じ色にする。
        for parts, resin in zip(housings, resins, strict=True):
            for part in parts:
                slot = part.material_slots[0]
                slot.link = 'OBJECT'
                slot.material = resin
        for obj in shafts:
            obj.active_material = shaft

    render_cases('', [graphite, ivory, graphite, graphite], walnut_surface())
    white = material('White Resin', (.87, .89, .91), roughness=.42)
    recolor([white] * len(POSITIONS), material('Stainless Steel', (.58, .60, .62), .95, .26))
    lemon = material('Lemon', (1.0, .83, .035), roughness=.29)
    render_cases('WhiteSteel', [ivory, lemon, ivory, ivory], white_surface)

    woods = [
        material('Cherry', (.37, .135, .071), roughness=.5),
        material('Birch', (.81, .60, .36), roughness=.5),
        material('Walnut', (.18, .076, .037), roughness=.5),
        material('Oak', (.54, .30, .115), roughness=.5),
    ]
    recolor(woods, material('White Tube', (.9, .9, .88), roughness=.46))
    orange = material('Orange', (1.0, .19, .018), roughness=.3)
    blue = material('Resin Blue', (.025, .23, .74), roughness=.3)
    render_cases('WoodBrick', [ivory, graphite, orange, blue], ivory_surface)

    recolor([luminous_resin()] * len(POSITIONS), bpy.data.materials['Oxide'])
    background = scene.world.node_tree.nodes['Background'].inputs[0]
    daylight = tuple(background.default_value)
    lights = [(obj.data, obj.data.energy) for obj in scene.objects if obj.type == 'LIGHT']
    background.default_value = (.009, .017, .04, 1)
    for light, power in lights:
        light.energy = power * .035
    render_cases('Glow', [graphite, ivory, graphite, graphite],
                 material('Night desk', (.115, .125, .16), roughness=.54))
    background.default_value = daylight
    for light, power in lights:
        light.energy = power

    frost = translucent_parts(scene, shafts)
    # 中空シャフトと同じ黒染め材を使っていた固定ネジをステンレス色にする。
    recolor([frost] * len(POSITIONS), bpy.data.materials['Stainless Steel'])
    for obj in scene.objects:
        if obj.type == 'MESH' and obj.active_material == bpy.data.materials['Oxide']:
            obj.active_material = bpy.data.materials['Stainless Steel']
    render_cases('Translucent', [graphite, ivory, graphite, graphite], white_surface)
    desk_view(studio())


if __name__ == '__main__':
    main()
