import sys
from pathlib import Path

# Blender の -P はスクリプトのディレクトリを検索パスに追加しない。
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_paths import assembly_parts, IMAGES, RENDER

import bpy as b
from mathutils import Vector
b.ops.wm.read_factory_settings(use_empty=True)
s=b.context.scene;s.render.engine='CYCLES';s.cycles.samples=7;s.cycles.use_denoising=False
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
  o.location.x=-55.5
  for x in [-18.5,18.5,55.5]:
   u=o.copy();s.collection.objects.link(u);u.location.x=x
b.ops.mesh.primitive_plane_add(size=2000,location=(0,0,1.96));finish(mat((.85,.88,.9)))
for o in s.objects:
 if o.type=='LIGHT':o.location*=2;o.data.energy*=4
s.render.resolution_x=1920;s.render.resolution_y=1080
s.cycles.samples=10;s.cycles.use_denoising=False
s.view_settings.look='AgX - Medium High Contrast'
s.world.node_tree.nodes['Background'].inputs[1].default_value=.56
c.location=(-168,315,190);c.data.ortho_scale=181
render('TWS-4',12)
