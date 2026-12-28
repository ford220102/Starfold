"""Original sculpted 3D controller and console/cloud artwork; Blender 4.x.
Run manually on a rendering machine, not in release CI. No external assets.
"""
import bpy, math, sys
from mathutils import Vector
from pathlib import Path

OUT=Path(sys.argv[sys.argv.index('--')+1]); OUT.mkdir(parents=True,exist_ok=True)
RES=int(sys.argv[sys.argv.index('--')+2]) if len(sys.argv)>sys.argv.index('--')+2 else 100


def mat(name,c,rough=.35,metal=.12,emit=0):
 m=bpy.data.materials.new(name);m.diffuse_color=(*c,1);m.use_nodes=True;p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*c,1);p.inputs['Roughness'].default_value=rough;p.inputs['Metallic'].default_value=metal
 if emit:p.inputs['Emission Color'].default_value=(*c,1);p.inputs['Emission Strength'].default_value=emit
 return m

def smooth(obj,bevel=None):
 if bevel:
  b=obj.modifiers.new('Sculpted edge','BEVEL');b.width=bevel;b.segments=5;b.limit_method='ANGLE';n=obj.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
 for poly in obj.data.polygons:poly.use_smooth=True
 return obj

def assign(obj,material):obj.data.materials.append(material);return obj

def box(name,loc,dimensions,material,bevel=.08):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.name=name;o.dimensions=dimensions;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);return assign(smooth(o,bevel),material)

def cyl(name,loc,r,depth,material,vertices=64):
 bpy.ops.mesh.primitive_cylinder_add(vertices=vertices,radius=r,depth=depth,location=loc);o=bpy.context.object;o.name=name;return assign(smooth(o,.035 if r>.09 else .012),material)

def sphere(name,loc,scale,material):
 bpy.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=24,location=loc);o=bpy.context.object;o.name=name;o.scale=scale;return assign(smooth(o),material)

def parent_group(objs,loc,rotz=0):
 bpy.ops.object.empty_add(type='PLAIN_AXES',location=(0,0,0));root=bpy.context.object
 for o in objs:o.parent=root
 root.location=loc;root.rotation_euler[2]=rotz;return root


def controller(loc,dark,accent):
 before=set(bpy.data.objects)
 shell=mat('satin graphite' if dark else 'ceramic white',(.025,.028,.030) if dark else (.76,.80,.83),.32,.11 if dark else .25)
 bottom=mat('rubber black',(.025,.034,.045),.52,.1);rubber=mat('stick texture',(.035,.045,.055),.64,.04); black=mat('gloss black',(.015,.02,.027),.24,.2); trim=mat('etched rim',(.22,.26,.30),.34,.4)
 # Symmetric ergonomic pad outline, extruded curved shell with beveled edges.
 points=[(-1.36,.40),(-1.23,.72),(-.83,.80),(-.44,.73),(0,.70),(.44,.73),(.83,.80),(1.23,.72),(1.36,.40),(1.55,-.25),(1.62,-.81),(1.49,-1.02),(1.23,-1.10),(.97,-.94),(.71,-.54),(.48,-.41),(0,-.52),(-.48,-.41),(-.71,-.54),(-.97,-.94),(-1.23,-1.10),(-1.49,-1.02),(-1.62,-.81),(-1.55,-.25)]
 n=len(points);v=[(x,y,z) for z in (.10,.49) for x,y in points];faces=[tuple(reversed(range(n))),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
 mesh=bpy.data.meshes.new('sculpted shell');mesh.from_pydata(v,[],faces);mesh.update();o=bpy.data.objects.new('controller sculpted shell',mesh);bpy.context.collection.objects.link(o);assign(smooth(o,.145),shell)
 # Lower grip surface, shoulder triggers, asymmetrical thumbsticks and action buttons.
 for x in (-1.12,1.12):
  box('shoulder',(x,.59,.31),(.59,.22,.21),bottom,.08)
 for x,y in ((-.80,.26),(.43,-.25)):
  cyl('analog well',(x,y,.48),.268,.065,black);cyl('analog shaft',(x,y,.59),.095,.19,black);cyl('textured cap',(x,y,.66),.20,.12,rubber);cyl('disk edge',(x,y,.715),.183,.025,trim);cyl('thumb surface',(x,y,.736),.166,.021,rubber)
 cyl('direction pad seat',(-.41,-.29,.50),.235,.055,black)
 box('dpad vertical',(-.41,-.29,.554),(.11,.35,.08),trim,.025);box('dpad horizontal',(-.41,-.29,.556),(.35,.11,.08),trim,.025)
 for x,y,c,label in ((.89,.46,(.67,.82,.16),'Y'),(1.11,.25,(.75,.045,.035),'B'),(.89,.035,(.05,.60,.25),'A'),(.67,.25,(.05,.38,.80),'X')):
  cyl('action well',(x,y,.49),.116,.055,black);cyl('action button',(x,y,.558),.089,.091,mat('button color',c,.23,.09))
  bpy.ops.object.text_add(location=(x,y,.605));glyph=bpy.context.object;glyph.data.body=label;glyph.data.align_x='CENTER';glyph.data.align_y='CENTER';glyph.data.size=.093;glyph.data.extrude=.0005;glyph.data.materials.append(mat('button lettering',(.93,.96,.93),.45,0))
 cyl('home button',(0,.43,.51),.112,.06,black);cyl('home glow',(0,.43,.548),.081,.018,mat('logo light',accent,.25,.1,.7))
 for angle in (-math.pi/4,math.pi/4):
  mark=box('guide cross',(0,.43,.561),(.095,.012,.007),mat('guide mark',(.91,.97,.92),.28,.04),.003);mark.rotation_euler[2]=angle
 for x in (-.17,.17):box('menu button',(x,.09,.52),(.105,.078,.06),black,.025)
 # Each hand grip is dark rubber contrast underneath, visible on side silhouette.
 for x in (-1.24,1.24):sphere('rubber grip',(x,-.69,.16),(.27,.40,.093),bottom)
 objs=list(set(bpy.data.objects)-before);parent_group(objs,loc,rotz=-.10 if dark else -.13);return objs

def body_remote(accent):
 b=set(bpy.data.objects);c=mat('console graphite',(.034,.051,.056),.29,.3);metal=mat('matte console panel',(.10,.12,.13),.35,.27);dark=mat('vent black',(.005,.009,.011),.65,.06);light=mat('green detail',accent,.27,.15,1.8)
 box('console tower',(-1.32,.42,1.29),(1.28,1.17,2.58),c,.095)
 box('front plate',(-1.32,-.18,1.28),(1.21,.055,2.43),metal,.042)
 box('vent cap',(-1.32,.42,2.61),(1.13,1.02,.08),dark,.04)
 for i in range(6):
  for j in range(5):cyl('vent',(-1.74+i*.167,.06+j*.165,2.66),.052,.035,mat('vent light',(.016,.11,.058),.56,.04))
 box('disc slot',(-1.62,-.22,.84),(.04,.035,.94),dark,.013)
 o=cyl('console power',(-.95,-.22,.40),.06,.023,light);o.rotation_euler[0]=math.pi/2
 box('console front lower edge',(-1.32,-.22,.18),(1.05,.035,.015),light,.008)
 return list(set(bpy.data.objects)-b)

def body_cloud(accent):
 b=set(bpy.data.objects);cloud=mat('sapphire glass-like cloud',(.065,.30,.095),.28,.18);cloud_edge=mat('cyan halo',accent,.24,.13,.8)
 objs=[]
 for loc,sc in (((-.88,.64,1.40),(.76,.44,.69)),((-.14,.68,1.95),(.98,.48,.96)),((.88,.64,1.46),(.80,.44,.72)),((0,.63,1.11),(1.38,.40,.49))):objs.append(sphere('cloud volume',loc,sc,cloud))
 # Join the volumes into a seamless cloud, not stacked cartoon shapes.
 bpy.ops.object.select_all(action='DESELECT')
 for o in objs:o.select_set(True)
 bpy.context.view_layer.objects.active=objs[0];bpy.ops.object.join();o=bpy.context.object
 bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);r=o.modifiers.new('Cloud union','REMESH');r.mode='VOXEL';r.voxel_size=.035;r.use_smooth_shade=True
 bpy.ops.object.modifier_apply(modifier=r.name);s=o.modifiers.new('Soft cloud surface','SMOOTH');s.factor=.8;s.iterations=4;bpy.ops.object.modifier_apply(modifier=s.name)
 return list(set(bpy.data.objects)-b)

def area(name,loc,energy,color,size,aim=(0,0,1.2)):
 data=bpy.data.lights.new(name,'AREA');data.energy=energy;data.color=color;data.shape='DISK';data.size=size;o=bpy.data.objects.new(name,data);bpy.context.collection.objects.link(o);o.location=loc;o.rotation_euler=(Vector(aim)-o.location).to_track_quat('-Z','Y').to_euler()

def render(edition):
 bpy.ops.wm.read_factory_settings(use_empty=True);scene=bpy.context.scene
 remote=edition=='remote';accent=(.055,.60,.10) if remote else (.20,.78,.13)
 bodies=body_remote(accent) if remote else body_cloud(accent);keys=controller((.76,-.83,.64) if remote else (0,-.77,.57),not remote,accent)
 camdata=bpy.data.cameras.new('camera');cam=bpy.data.objects.new('camera',camdata);bpy.context.collection.objects.link(cam);cam.location=(3.0,-8.6,6.0) if remote else (0,-8.9,5.1);cam.rotation_euler=(Vector((0,.05,1.25))-cam.location).to_track_quat('-Z','Y').to_euler();camdata.type='ORTHO';camdata.ortho_scale=6.9;scene.camera=cam
 area('large white key',(-4.2,-4.6,6.6),1050,(.90,.96,1),4.6);area('warm fill',(4.3,-4.0,4.0),720,(.78,.90,1),3.3);area('edition rim',(0,4.8,4.7),1500,accent,3.8);area('top strip',(0,1,7),660,(.85,.94,1),2.7)
 scene.world=bpy.data.worlds.new('studio world');scene.world.use_nodes=True;scene.world.node_tree.nodes.get('Background').inputs[0].default_value=(.16,.19,.24,1);scene.world.node_tree.nodes.get('Background').inputs[1].default_value=.27
 scene.render.engine='CYCLES';scene.cycles.samples=64;scene.cycles.use_denoising=False;scene.cycles.adaptive_threshold=.04;scene.render.threads_mode='FIXED';scene.render.threads=3;scene.render.resolution_x=1280;scene.render.resolution_y=768;scene.render.resolution_percentage=RES;scene.render.film_transparent=True;scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA';scene.view_settings.view_transform='AgX'
 for name,show,hide in [('Body',bodies,keys),('Keys',keys,bodies)]:
  for o in show:o.hide_render=False
  for o in hide:o.hide_render=True
  scene.render.filepath=str(OUT/f'{edition}-{name}.png');bpy.ops.render.render(write_still=True)

for edition in ('remote','cloud'):render(edition)
