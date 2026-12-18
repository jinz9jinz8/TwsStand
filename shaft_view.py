"""机上の左右独立脚。blender -b -P shaft_view.py [-- --draft]"""
import json
import sys
from pathlib import Path
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_paths import IMAGES, RENDER, OUT
from organizer import upper, desk, power
from presentation import studio, material, aim, neutral_background, black_resin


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
        mat = resin if name.startswith('Foot') else rubber if name.startswith('Washer') else metal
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
    top = upper(scene,black,centers,lift,with_rails=False,resin=resin)
    if length >= 146:
        power(black,rubber,top,centers,side_x=-61.5)
    else:
        # 狭い脚間にACコードを通す前提は置かない。
        from organizer import box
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
