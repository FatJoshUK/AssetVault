import os, ctypes, stat, ntpath, re
from pathlib import Path
SKIP={x.casefold() for x in ('Windows','Program Files','Program Files (x86)','ProgramData','Users','Documents and Settings','$Recycle.Bin','System Volume Information','Recovery','Downloads','Pictures','Documents','Desktop','Music','Videos','OneDrive','AppData','node_modules','.git','__pycache__','venv','.venv','SteamLibrary','steamapps','WindowsApps','WpSystem','XboxGames','Intermediate','DerivedDataCache','Temp','Obj','Logs','PackageCache','Saved','Cache','Caches','Temp','tmp','CurseForge','Curseforge MC','Modrinth','ModrinthApp','PrismLauncher','MultiMC','ATLauncher','Technic','Minecraft','minecraft','Instances','Modpacks','.minecraft','GDLauncher','FTB','FTBApp','Feed the Beast','BakaXL','HMCL','Legacy Launcher','Epic Games','Riot Games','GAMES','Battle.net','GOG Galaxy','Ubisoft Game Launcher','EA Games','Origin Games','Overwolf','BsgLauncher','DZSALauncher')}
# Unreal Content folders and ordinary custom asset folders remain eligible.
ALLOWED = {"D:", "E:", "F:"}
GAME_INSTALL_ROOTS={name.casefold() for name in ('Dirt Town','Dragonwilds','Unharvest',"Conqueror's Blade",'Call of Duty - Black Ops [FitGirl Repack]','CloverPit','COD WAW','COD4','Fortnite','Global Rescue','Horsey Game','JackboxPartyPack4','Mall Simulator','Monster Lab Simulator','NFS MOST WANTED','plagueinc','Subnautica2','SupercarCollectionSimulator','TCG SIM','The_Lord_of_the_Rings_The_Return_of_the_King_Win_Files_EN','TOWN TO CITY','xbox360')}
ENGINE_INSTALL_ROOTS={name.casefold() for name in ('UE_5.8','UE_5.9','Unreal Engine','UnrealEngine')}
USER_EXCLUDED_ROOTS={
 ('F:',('models',)),
 ('E:',('modelling ai','workspace','images')),
 ('F:',('driver booster',)),
 ('F:',('fl studio',)),
 ('F:',('forgemtg',)),
 ('E:',('framepack_cu126_torch26',)),
 ('E:',('comfyui',)),
 ('E:',('blender',)),
}
TEXTURE_DIRS = {"texture", "textures", "material", "materials", "maps", "tex"}
FORMAT_EXPORT_DIRS={"fbx format","glb format","obj format"}
TEXTURE_SUFFIXES={".png",".jpg",".jpeg",".webp",".tga",".dds",".exr",".bmp",".tif",".tiff"}
MAP_TERMS = {"albedo", "basecolor", "diffuse", "normal", "roughness", "metallic", "metalness", "opacity", "emissive", "emission", "height", "displacement", "ao", "occlusion", "orm", "arm", "specular", "bump", "mask"}
MEDIA_PERSONAL_DIRS={"downloads","pictures","documents","desktop","music","videos","onedrive"}
def in_scope(path):
 return ntpath.splitdrive(str(path))[0].upper() in ALLOWED
def drives():
 if os.name!='nt': return []
 k=ctypes.windll.kernel32
 mask=k.GetLogicalDrives()
 return [f'{chr(65+i)}:\\' for i in range(3,6) if mask & (1<<i) and k.GetDriveTypeW(ctypes.c_wchar_p(f'{chr(65+i)}:\\'))==3]
def excluded(path):
 parts=ntpath.normpath(str(path)).split("\\")
 folded=[p.casefold() for p in parts]
 staging_import=any(folded[i:i+2]==["staging","assetacquisition"] for i in range(len(folded)-1))
 drive=parts[0].upper() if parts else ''
 path_parts=tuple(part.casefold() for part in parts[1:])
 user_excluded=any(drive==root_drive and path_parts[:len(root_parts)]==root_parts for root_drive,root_parts in USER_EXCLUDED_ROOTS)
 return not in_scope(path) or (len(parts)>1 and parts[1].casefold() in GAME_INSTALL_ROOTS|ENGINE_INSTALL_ROOTS) or user_excluded or staging_import or any(p.casefold() in SKIP for p in parts)
def safe_dir(path):
 if excluded(path): return False
 if Path(path).name.casefold()=="library" and (Path(path).parent/"ProjectSettings").is_dir(): return False
 try:
  s=os.lstat(path)
  return not os.path.islink(path) and not (getattr(s,'st_file_attributes',0)&1024)
 except OSError:return False

def safe_media_dir(path,root):
 p=ntpath.normcase(ntpath.abspath(str(path))); r=ntpath.normcase(ntpath.abspath(str(root)))
 if p!=r and not p.startswith(r.rstrip("\\")+"\\"): return False
 if not in_scope(path): return False
 parts=ntpath.normpath(str(path)).split("\\")
 if len(parts)>1 and parts[1].casefold() in GAME_INSTALL_ROOTS|ENGINE_INSTALL_ROOTS:return False
 drive=parts[0].upper() if parts else ''
 path_parts=tuple(part.casefold() for part in parts[1:])
 if any(drive==root_drive and path_parts[:len(root_parts)]==root_parts for root_drive,root_parts in USER_EXCLUDED_ROOTS):return False
 if any(part.casefold() in SKIP-MEDIA_PERSONAL_DIRS for part in parts):return False
 try:
  s=os.lstat(path)
  return not os.path.islink(path) and not (getattr(s,'st_file_attributes',0)&1024)
 except OSError:return False

def texture_candidate(path):
 """Recognize likely texture maps without indexing ordinary image collections."""
 parts=ntpath.normpath(str(path)).split("\\")
 if any(part.casefold() in TEXTURE_DIRS for part in parts[:-1]): return True
 tokens=set(re.findall(r"[a-z0-9]+",Path(path).stem.casefold()))
 return bool(tokens & MAP_TERMS)

def is_export_format_texture_group(paths):
 """True when identical texture copies sit beside format variants of one model pack."""
 signatures=[]
 for path in paths:
  parts=ntpath.normpath(str(path)).split("\\")
  if ntpath.splitext(parts[-1])[1].casefold() not in TEXTURE_SUFFIXES:return False
  found=None
  for i,part in enumerate(parts):
   if part.casefold() in FORMAT_EXPORT_DIRS and i>0 and i+2<len(parts) and parts[i-1].casefold()=="models" and parts[i+1].casefold() in TEXTURE_DIRS:
    found=(tuple(x.casefold() for x in parts[:i-1]),part.casefold(),parts[-1].casefold()); break
  if found is None:return False
  signatures.append(found)
 return len({prefix for prefix,_,_ in signatures})==1 and len({name for _,_,name in signatures})==1 and len({fmt for _,fmt,_ in signatures})>1
