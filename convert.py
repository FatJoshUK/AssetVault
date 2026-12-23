import bpy,sys
from pathlib import Path
src,dst=sys.argv[sys.argv.index('--')+1:]; ext=Path(src).suffix.lower()
bpy.ops.wm.read_factory_settings(use_empty=True)
if ext=='.blend': bpy.ops.wm.open_mainfile(filepath=src,load_ui=False,use_scripts=False)
elif ext=='.fbx': bpy.ops.import_scene.fbx(filepath=src)
elif ext in ('.usd','.usda','.usdc','.usdz'): bpy.ops.wm.usd_import(filepath=src)
elif ext=='.abc': bpy.ops.wm.alembic_import(filepath=src)
elif ext=='.dae': bpy.ops.wm.collada_import(filepath=src)
elif ext=='.obj': bpy.ops.wm.obj_import(filepath=src)
elif ext=='.ply': bpy.ops.wm.ply_import(filepath=src)
elif ext=='.stl': bpy.ops.wm.stl_import(filepath=src)
else: raise ValueError(ext)
bpy.ops.export_scene.gltf(filepath=dst,export_format='GLB')
