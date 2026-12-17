import sys
from pathlib import Path

# Blender の -P はスクリプトのディレクトリを検索パスに追加しない。
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_paths import assembly_parts, IMAGES, RENDER

import bpy as b
from mathutils import Vector
b.ops.wm.read_factory_settings(use_empty=True)
s=b.context.scene;s.render.engine='CYCLES';s.cycles.samples=8;s.cycles.use_denoising=False
s.render.resolution_x=1350;s.render.resolution_y=1000
s.world=b.data.worlds.new('w');s.world.use_nodes=True;s.world.node_tree.nodes['Background'].inputs[0].default_value=(.6,.66,.73,1)
def mat(c,m=0):
 a=b.data.materials.new('m');a.use_nodes=True;p=a.node_tree.nodes['Principled BSDF'];p.inputs[0].default_value=(*c,1);p.inputs['Metallic'].default_value=m;p.inputs['Roughness'].default_value=.36;return a
blue=mat((.012,.235,.27));metal=mat((.62,.68,.75),.8);black=mat((.01,.012,.017));gold=mat((.95,.29,.035),.25)
def finish(m,r=0):
 o=b.context.object;o.data.materials.append(m)
 if r:
  a=o.modifiers.new('b','BEVEL');a.width=r;a.segments=3;a.harden_normals=True
 return o
def load(n,m,pos):
 b.ops.wm.stl_import(filepath=str(RENDER / f"{n}.stl"));o=finish(m,0);o.location=pos;return o
def aim(o,z):o.rotation_euler=(Vector((0,0,z))-o.location).to_track_quat('-Z','Y').to_euler()
for xyz,p in [((40,-45,110),185000),((-55,45,70),110000)]:
 b.ops.object.light_add(type='AREA',location=xyz);o=b.context.object;o.data.energy=p;o.data.size=65;aim(o,0)
b.ops.object.camera_add(location=(140,75,106));s.camera=c=b.context.object;c.data.type='ORTHO';c.data.ortho_scale=105
s.view_settings.view_transform='AgX'
def render(n,z):
 aim(c,z);s.render.filepath=str(IMAGES / f"{n}.png");b.ops.render.render(write_still=True)
green=mat((.11,.35,.21));white=mat((.62,.74,.82));dark=mat((.09,.12,.17));red=mat((.66,.065,.02))
s.render.resolution_x=1600;s.render.resolution_y=880
O={}
for n in assembly_parts():
 o=load(n,next(m for k,m in [('Rail',metal),('Screw',metal),('Plug',metal),('Nut',metal),('Cover',gold),('Body',black),('Shim',mat((.5,.02,.52))),('Pad',red),('Spacer',green),('Seal',black),('',blue)] if n.startswith(k)),(0,0,0))
 O[n]=o
 if not n.startswith('Rail'):
  o.location.x=-49.5
  for x in [-16.5,16.5,49.5]:
   u=o.copy();s.collection.objects.link(u);u.location.x=x
b.ops.mesh.primitive_plane_add(size=2000,location=(0,0,1.96));finish(mat((.85,.88,.9)))
for o in s.objects:
 if o.type=='LIGHT':o.location*=2;o.data.energy*=4
for o in list(s.objects):
 if o.type=='MESH' and o not in O.values() and not o.name.startswith('Plane'):o.hide_render=True
for n,o in O.items():o.hide_render=n!='Sleeper';o.location.x=0
def shot(name,pos,target,w,h):
 c.location=pos;c.rotation_euler=(Vector(target)-c.location).to_track_quat('-Z','Y').to_euler();c.data.ortho_scale=w
 s.render.resolution_y=h;s.render.filepath=str(IMAGES / f"{name}.png");b.ops.render.render(write_still=True)
b.ops.object.light_add(type='AREA',location=(54,-15,-95));o=b.context.object;o.data.energy=230000;o.data.size=75;aim(o,4)
for o in s.objects:
 if o.name.startswith('Plane'):o.hide_render=True
for o in s.objects:
 if o.name.startswith('Plane'):o.hide_render=False
shot("Wall",(-195,-130,125),(0,0,9),78,950)
shot('Sleeper',(220,94,144),(0,0,7),77,1090)
for n,o in O.items():
 o.hide_render=False
 if n.startswith('Rail'):o.scale.x=.28
shot('Unit',(-240,84,95),(0,0,11),83,1050)
for n,o in O.items():o.hide_render=n!='Sleeper'
shot('Profile',(250,0,7),(0,0,7),77,650)
shot('Top',(1,0,300),(0,0,7),74,530)
for o in s.objects:
 if o.name.startswith('Plane'):o.hide_render=True
shot('Slots',(132,62,-265),(0,0,1),74,790)
for n,o in O.items():o.hide_render=False
shot('Side',(-260,0,15),(0,0,15),73,740)
