from pathlib import Path
import hashlib, json, os, shutil, struct, subprocess, sys, tempfile
PREVIEW_VERSION=4

def blender_path():
 p=shutil.which('blender')
 if p:return p
 for root in [Path(os.environ.get('ProgramFiles','C:/Program Files'))/'Blender Foundation',Path('E:/Blender'),Path('F:/Blender')]:
  if root.exists():
   hits=list(root.glob('*/blender.exe'))+list(root.glob('blender.exe'))
   if hits:return str(sorted(hits)[-1])
 return None

def _has_texture_dependencies(p):
 ext=p.suffix.lower()
 if ext=='.blend':return True
 doc=None
 try:
  if ext=='.gltf':doc=json.loads(p.read_text(encoding='utf-8'))
  elif ext=='.glb':
   with p.open('rb') as f:
    header=f.read(12)
    if len(header)==12 and header[:4]==b'glTF':
     chunk=f.read(8)
     if len(chunk)==8:
      length,kind=struct.unpack('<II',chunk)
      if kind==0x4E4F534A:doc=json.loads(f.read(length).rstrip(b'\x00').decode('utf-8'))
  if doc is not None:return bool(doc.get('images'))
 except Exception:pass
 image_ext={'.png','.jpg','.jpeg','.webp','.tga','.dds','.exr','.bmp','.tif','.tiff'}
 if ext=='.obj' and any(p.parent.glob('*.mtl')):return True
 candidates=[p.parent/'Textures',p.parent/(p.stem+'.fbm'),p.parent/(p.stem+'_Textures'),p.with_suffix('')/'Textures']
 for folder in candidates:
  if folder.is_dir():
   try:
    if any(item.is_file() and item.suffix.lower() in image_ext for item in folder.iterdir()):return True
   except OSError:pass
 try:
  if any(item.is_file() and item.suffix.lower() in image_ext for item in p.parent.iterdir()):return ext in {'.fbx','.obj','.usd','.usda','.usdc','.usdz'}
 except OSError:pass
 return False

def _blender_render(p,out,blender):
 from PIL import Image
 script=Path(__file__).with_name('render_thumbnail.py')
 with tempfile.TemporaryDirectory(prefix='assetvault-render-') as tmp:
  rendered=Path(tmp)/'preview.png'
  subprocess.run([blender,'-b','--factory-startup','--disable-autoexec','--python-exit-code','1','--python',str(script),'--',str(p),str(rendered)],timeout=120,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True)
  if not rendered.is_file() or rendered.stat().st_size<256:return None
  im=Image.open(rendered).convert('RGB'); im.thumbnail((240,210)); im.save(out)
 return out

def thumbnail(path, cache):
 from PIL import Image, ImageDraw
 import numpy as np
 p=Path(path); st=p.stat(); key=hashlib.sha256(f'{p}|{st.st_mtime_ns}|{st.st_size}|v{PREVIEW_VERSION}-materials'.encode()).hexdigest(); out=cache/(key+'.png')
 if out.exists():return out
 blender=blender_path(); tried_render=False
 if blender and _has_texture_dependencies(p):
  try:
   result=_blender_render(p,out,blender); tried_render=True
   if result:return result
  except Exception:tried_render=True
 try:
  import trimesh
  try:
   scene=trimesh.load(str(p),force='scene',process=False)
   mesh=scene.to_geometry()
  except Exception:
   if not blender:return None
   if not tried_render:
    try:
     result=_blender_render(p,out,blender); tried_render=True
     if result:return result
    except Exception:tried_render=True
   with tempfile.TemporaryDirectory() as tmp:
    target=Path(tmp)/'mesh.glb'
    subprocess.run([blender,'-b','--factory-startup','--disable-autoexec','--python',str(Path(__file__).with_name('convert.py')),'--',str(p),str(target)],timeout=90,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True)
    mesh=trimesh.load(str(target),force='scene',process=False).to_geometry()
  v=np.asarray(mesh.vertices); f=np.asarray(mesh.faces)
  if not len(v) or not len(f):
   if blender and not tried_render:
    try:return _blender_render(p,out,blender)
    except Exception:pass
   return None
  if len(f)>100000: f=f[::int(np.ceil(len(f)/100000))]
  v=v-(v.max(0)+v.min(0))/2
  basis=np.array([[.707,-.707,0],[.408,.408,-.816],[.577,.577,.577]])
  q=v@basis.T; span=max(np.ptp(q[:,0]),np.ptp(q[:,1]),1e-9); xy=q[:,:2]*190/span+np.array([120,105]); tri=xy[f]; depth=q[f,2].mean(1)
  normals=np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]); normals/=np.maximum(np.linalg.norm(normals,axis=1)[:,None],1e-12); light=np.abs(normals@np.array([.35,.45,.82])); im=Image.new('RGB',(240,210),'#222b38'); d=ImageDraw.Draw(im)
  for i in np.argsort(depth):
   shade=float(.38+.62*light[i]); d.polygon([tuple(x) for x in tri[i]],fill=tuple(int(x*shade) for x in (165,190,208)))
  im.save(out); return out
 except Exception:return None
