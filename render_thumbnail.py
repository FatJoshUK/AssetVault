import bpy, sys
from pathlib import Path
from mathutils import Vector

args=sys.argv[sys.argv.index('--')+1:]
src=Path(args[0]); dst=Path(args[1]); ext=src.suffix.lower()
bpy.ops.wm.read_factory_settings(use_empty=True)
if ext=='.blend': bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False)
elif ext=='.fbx': bpy.ops.import_scene.fbx(filepath=str(src))
elif ext=='.obj': bpy.ops.wm.obj_import(filepath=str(src))
elif ext in ('.glb','.gltf'): bpy.ops.import_scene.gltf(filepath=str(src))
elif ext in ('.usd','.usda','.usdc','.usdz'): bpy.ops.wm.usd_import(filepath=str(src))
elif ext=='.abc': bpy.ops.wm.alembic_import(filepath=str(src))
elif ext=='.dae': bpy.ops.wm.collada_import(filepath=str(src))
elif ext=='.ply': bpy.ops.wm.ply_import(filepath=str(src))
elif ext=='.stl': bpy.ops.wm.stl_import(filepath=str(src))
else: raise ValueError(f'Unsupported preview format: {ext}')
scene=bpy.context.scene
for obj in list(scene.objects):
 if obj.type in {'CAMERA','LIGHT'}: bpy.data.objects.remove(obj,do_unlink=True)
objects=[obj for obj in scene.objects if obj.type=='MESH' and not obj.hide_render]
if not objects: raise RuntimeError('No visible mesh geometry was imported')
for obj in objects:
 if not obj.data.uv_layers: continue
 uv_name=obj.data.uv_layers.active.name if obj.data.uv_layers.active else obj.data.uv_layers[0].name
 for slot in obj.material_slots:
  material=slot.material
  if not material or not material.use_nodes: continue
  for node in material.node_tree.nodes:
   vector=node.inputs.get('Vector') if node.type=='TEX_IMAGE' else None
   if vector is not None and not vector.is_linked:
    uv_node=material.node_tree.nodes.new('ShaderNodeUVMap'); uv_node.uv_map=uv_name
    material.node_tree.links.new(uv_node.outputs['UV'],vector)
depsgraph=bpy.context.evaluated_depsgraph_get(); points=[]
for obj in objects:
 evaluated=obj.evaluated_get(depsgraph)
 points.extend(evaluated.matrix_world @ Vector(corner) for corner in evaluated.bound_box)
if not points: raise RuntimeError('Imported geometry has no bounds')
minimum=Vector((min(p[i] for p in points) for i in range(3)))
maximum=Vector((max(p[i] for p in points) for i in range(3)))
center=(minimum+maximum)*0.5; span=max(maximum-minimum)
if span<=1e-8: raise RuntimeError('Imported geometry is empty')
try: scene.render.engine='BLENDER_EEVEE_NEXT'
except Exception: scene.render.engine='BLENDER_EEVEE'
scene.render.resolution_x=480; scene.render.resolution_y=420; scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'; scene.render.image_settings.color_mode='RGBA'; scene.render.film_transparent=False
scene.render.filepath=str(dst)
scene.view_settings.view_transform='Standard'
world=bpy.data.worlds.new('AssetVault Preview World'); world.use_nodes=True
world.node_tree.nodes['Background'].inputs['Color'].default_value=(0.022,0.03,0.047,1)
world.node_tree.nodes['Background'].inputs['Strength'].default_value=0.6; scene.world=world
direction=Vector((5,-7,5)).normalized(); camera_data=bpy.data.cameras.new('AssetVault Preview Camera'); camera=bpy.data.objects.new('AssetVault Preview Camera',camera_data); scene.collection.objects.link(camera)
camera.location=center+direction*(span*2.8); camera.rotation_euler=(center-camera.location).to_track_quat('-Z','Y').to_euler(); camera_data.type='ORTHO'; camera_data.ortho_scale=span*1.55; camera_data.lens=50; scene.camera=camera
for name,offset,energy,size in [('Key',Vector((4,-5,6)),850,5),('Fill',Vector((-5,-2,2)),500,4),('Rim',Vector((2,5,4)),700,3)]:
 light_data=bpy.data.lights.new(name,'AREA'); light_data.energy=energy; light_data.shape='DISK'; light_data.size=size
 light=bpy.data.objects.new(name,light_data); scene.collection.objects.link(light); light.location=center+offset*max(span*0.7,1); light.rotation_euler=(center-light.location).to_track_quat('-Z','Y').to_euler()
scene.render.image_settings.color_depth='8'; scene.render.resolution_percentage=100
bpy.ops.render.render(write_still=True)
