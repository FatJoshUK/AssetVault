import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import os, sqlite3, threading, queue, subprocess, sys, datetime
from pathlib import Path
import hashlib
from thumbnails import thumbnail, PREVIEW_VERSION
from discovery import drives, excluded, safe_dir, safe_media_dir, texture_candidate, in_scope, is_export_format_texture_group
CACHE= None
BASE=Path(os.getenv('LOCALAPPDATA',str(Path.home())))/'AssetVault'; BASE.mkdir(parents=True,exist_ok=True)
CACHE=BASE/"thumbnails"; CACHE.mkdir(exist_ok=True)
DB=BASE/'vault.db'
TYPES={'Models':'.fbx .obj .glb .gltf .stl .blend .dae .ply .usd .usda .usdc .usdz .abc .3ds .3mf .off .x .x3d .wrl .vrm .mesh .lwo .lws .dxf .step .stp .iges .igs .skp .max .ma .mb .c4d .smd .md5mesh .gltf .gltf2','Textures':'.png .jpg .jpeg .webp .tga .dds .exr .bmp .tif .tiff','Unreal':'.uasset .umap .upack .uproject .uplugin','Unity':'.unity .unitypackage .prefab .asset .mat .controller .overridecontroller .playable .shader .shadergraph .vfx .spriteatlas .terrainlayer .asmdef','Audio':'.wav .mp3 .ogg .flac','Animations':'.bvh .anim','Video':'.mp4 .mov .webm'}
EXT={e:k for k,v in TYPES.items() for e in v.split()}
def connect():
 c=sqlite3.connect(DB,timeout=30); c.execute('PRAGMA journal_mode=WAL'); c.execute('CREATE TABLE IF NOT EXISTS assets(path TEXT PRIMARY KEY, category TEXT, size INTEGER, modified REAL, favorite INTEGER DEFAULT 0, tags TEXT DEFAULT "", notes TEXT DEFAULT "", digest TEXT DEFAULT "")'); c.execute('CREATE TABLE IF NOT EXISTS roots(path TEXT PRIMARY KEY)'); c.execute('CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT)'); c.execute('CREATE TABLE IF NOT EXISTS metadata_backup(path TEXT PRIMARY KEY, favorite INTEGER, tags TEXT, notes TEXT)'); c.execute('CREATE TABLE IF NOT EXISTS previews(path TEXT PRIMARY KEY, modified REAL, size INTEGER, image TEXT, renderer_version INTEGER DEFAULT 0)');
 if 'renderer_version' not in {row[1] for row in c.execute('PRAGMA table_info(previews)')}: c.execute('ALTER TABLE previews ADD COLUMN renderer_version INTEGER DEFAULT 0')
 if not c.execute("SELECT 1 FROM settings WHERE key='library_reset_v06'").fetchone():
  c.execute("INSERT OR REPLACE INTO metadata_backup SELECT path,favorite,tags,notes FROM assets WHERE favorite!=0 OR tags!='' OR notes!=''")
  c.execute('DELETE FROM assets'); c.execute("INSERT INTO settings(key,value) VALUES('library_reset_v06','done')")
 c.execute("DELETE FROM assets WHERE category='Archives'"); c.commit(); return c
class App:
 def __init__(self,r):
  self.r=r; r.title('Asset Vault 0.6'); r.geometry('1586x992'); r.minsize(1240,775); r.configure(bg='#b8b4c9'); self.db=connect(); self.q=queue.Queue(); self.busy=False; self.rescan_requested=False; self.selected=None; self.photos=[]; self.page=0; row=self.db.execute("SELECT value FROM settings WHERE key='media_root'").fetchone(); self.media_root=row[0] if row else None
  s=ttk.Style(); s.theme_use('clam'); s.configure('.',background='#ddd9e8',foreground='#28283b',fieldbackground='#f5f2fa',bordercolor='#77718e',font=('Segoe UI',9)); s.configure('TButton',padding=(8,5),background='#e4e0ed',foreground='#302c45',borderwidth=1,relief='raised'); s.map('TButton',background=[('active','#c6c1d8')],foreground=[('active','#26233a')]); s.configure('Accent.TButton',padding=(8,5),background='#716795',foreground='#ffffff',borderwidth=2,relief='raised'); s.map('Accent.TButton',background=[('active','#8d81ae')]); s.configure('TEntry',padding=8,fieldbackground='#faf8fc',foreground='#2d2940',insertcolor='#2d2940'); s.configure('TCombobox',padding=5)
  music_enabled_row=self.db.execute("SELECT value FROM settings WHERE key='background_music_enabled'").fetchone(); self.bg_music_enabled=music_enabled_row[0]!='0' if music_enabled_row else True
  music_volume_row=self.db.execute("SELECT value FROM settings WHERE key='background_music_volume'").fetchone()
  try: initial_music_volume=max(0.0,min(0.5,float(music_volume_row[0]))) if music_volume_row else 0.18
  except (TypeError,ValueError): initial_music_volume=0.18
  self.search=tk.StringVar(); self.cat=tk.StringVar(value='All assets'); self.status=tk.StringVar(value='Ready'); self.sort=tk.StringVar(value='Name')
  from PIL import Image,ImageTk
  self.device_base=Image.open(Path(__file__).parent/'UIAssets'/'gameboy_shell.png').convert('RGB'); self.device_canvas=tk.Canvas(r,bg='#aaa6bc',highlightthickness=0); self.device_canvas.pack(fill='both',expand=True); self.device_photo=ImageTk.PhotoImage(self.device_base); self.device_canvas.create_image(0,0,image=self.device_photo,anchor='nw'); self.device_records=[]
  def place_device(widget,x,y,w,h):
   self.device_records.append((widget,x,y,w,h)); widget.place(x=x,y=y,width=w,height=h)
  def resize_device(event):
   if event.widget is not r:return
   sx=event.width/1586; sy=event.height/992; art=self.device_base.resize((max(1,event.width),max(1,event.height)),Image.Resampling.LANCZOS); self.device_photo=ImageTk.PhotoImage(art); self.device_canvas.itemconfigure(1,image=self.device_photo); self.device_canvas.coords(1,0,0); self.device_canvas.configure(width=event.width,height=event.height)
   self.device_sx=sx; self.device_sy=sy
   for attr,xy in [('brand_title',(70,34)),('brand_subtitle',(71,64)),('rescan_button',(1358,38,1510,73)),('rescan_label',(1434,55)),('status_text',(1434,83))]:
    if hasattr(self,attr): self.device_canvas.coords(getattr(self,attr),*[int(v*(sx if i%2==0 else sy)) for i,v in enumerate(xy)])
   if hasattr(self,'side_back'):
    crop=self.device_base.crop((20,120,182,655)).resize((max(1,int(162*sx)),max(1,int(535*sy))),Image.Resampling.LANCZOS); self.side_photo=ImageTk.PhotoImage(crop); self.side_back.config(image=self.side_photo)
   if hasattr(self,'ab_canvas'):
    ab_size=(max(1,int(104*sx)),max(1,int(50*sy))); self.ab_photo=ImageTk.PhotoImage(self.ab_base.resize(ab_size,Image.Resampling.LANCZOS)); self.ab_canvas.itemconfigure(self.ab_bg,image=self.ab_photo)
   for widget,x,y,w,h in self.device_records: widget.place_configure(x=int(x*sx),y=int(y*sy),width=max(1,int(w*sx)),height=max(1,int(h*sy)))
   if hasattr(self,'bg_music_volume'):self.draw_music_controls()
  r.bind('<Configure>',resize_device)
  self.brand_title=self.device_canvas.create_text(70,34,text='ASSET VAULT',anchor='nw',font=('Segoe UI',18,'bold'),fill='#443b5a'); self.brand_subtitle=self.device_canvas.create_text(71,64,text='GAME BOY COLOR  /  PERSONAL LIBRARY',anchor='nw',font=('Segoe UI',8,'bold'),fill='#615973')
  self.rescan_button=self.device_canvas.create_rectangle(1358,38,1510,73,fill='#e0d9ed',outline='#837b99',width=2,tags=('rescan',)); self.rescan_label=self.device_canvas.create_text(1434,55,text='↻  RESCAN',font=('Segoe UI',10,'bold'),fill='#413a56',tags=('rescan',)); self.device_canvas.tag_bind('rescan','<Button-1>',lambda e:self.scan()); self.device_canvas.tag_bind('rescan','<Enter>',lambda e:self.device_canvas.config(cursor='hand2')); self.device_canvas.tag_bind('rescan','<Leave>',lambda e:self.device_canvas.config(cursor=''))
  self.status_text=self.device_canvas.create_text(1434,83,text=self.status.get(),width=225,font=('Segoe UI',8,'bold'),fill='#514a65',anchor='w'); self.status.trace_add('write',lambda *a:self.device_canvas.itemconfigure(self.status_text,text=self.status.get()))
  searchbox=tk.Frame(r,bg='#101321',highlightbackground='#aaa2c0',highlightthickness=2,relief='sunken',bd=2); place_device(searchbox,636,30,369,46); ttk.Entry(searchbox,textvariable=self.search).pack(fill='both',expand=True,padx=5,pady=3); self.search.trace_add('write',lambda *a:self.reset())
  side=tk.Frame(r,bg='#28504d',width=160,highlightbackground='#cbbfe0',highlightthickness=1); place_device(side,20,120,162,535); side.pack_propagate(False); self.side_photo=ImageTk.PhotoImage(self.device_base.crop((20,120,182,655))); self.side_back=tk.Label(side,image=self.side_photo,borderwidth=0); self.side_back.place(relwidth=1,relheight=1); self.side_back.lower()
  def sidehead(label): tk.Label(side,text=label.upper(),bg='#254b48',fg='#d2c9e4',font=('Segoe UI',7,'bold'),anchor='w').pack(fill='x',padx=7,pady=(5,2))
  self.nav_buttons={}
  nav_palette={'All assets':'#12bed0','Favourites':'#f2b33b','Duplicates':'#a46ae0','Models':'#24a9d2','Textures':'#ae62da','Audio':'#38b96b','Animations':'#df6b9a','Video':'#ec744f','Unreal':'#5178da','Unity':'#53a879'}
  def navitem(name,label):
   color=nav_palette.get(name,'#d6d2e0'); b=tk.Button(side,text=label,command=lambda n=name:self.category(n),bg=color,fg='#28263a',activebackground='#f8f5fc',activeforeground='#28263a',relief='raised',bd=2,anchor='w',font=('Segoe UI',7,'bold'),padx=5,pady=2); b.pack(fill='x',padx=5,pady=1); self.nav_buttons[name]=(b,label); return b
  sidehead('Explore'); navitem('All assets','◇  All Assets'); navitem('Favourites','♥  Favourites'); navitem('Duplicates','▣  Duplicates')
  sidehead('Categories')
  for name,label in [('Models','⬡  3D Models'),('Textures','▧  Textures & Materials'),('Audio','◖  Audio'),('Animations','♧  Animations'),('Video','▣  Video'),('Unreal','◈  Unreal Engine'),('Unity','◉  Unity')]: navitem(name,label)
  sidehead('Tools')
  for label,command in [('FIND DUPLICATES',self.duplicates),('DETECTED DRIVES',self.roots),('MEDIA FOLDERS',self.choose_media_folder),('CLEAR MEDIA FOLDER',self.clear_media_folder)]: tk.Button(side,text=label,command=command,bg='#d3cce0',fg='#413a56',activebackground='#ece7f5',relief='raised',bd=2,font=('Segoe UI',7,'bold'),padx=4,pady=2).pack(fill='x',padx=5,pady=1)
  self.media_label=tk.Label(side,text=self.media_folder_label(),bg='#254b48',fg='#d2c9e4',wraplength=150,justify='left',font=('Segoe UI',7)); self.media_label.pack(fill='x',padx=7,pady=2)
  main=tk.Frame(r,bg='#6a647f',highlightbackground='#eeeaf5',highlightthickness=2,relief='raised',bd=3); place_device(main,195,119,1116,778); screen=tk.Frame(main,bg='#171827',highlightbackground='#8f86aa',highlightthickness=4,relief='sunken',bd=4); screen.pack(fill='both',expand=True,padx=9,pady=9); filterbar=tk.Frame(screen,bg='#222239'); filterbar.pack(fill='x',padx=7,pady=(7,2)); self.filter_buttons={}
  pill_colors={'All assets':'#13bfd0','Models':'#249ed6','Textures':'#ad64dc','Favourites':'#f1b534'}
  for name,label in [('All assets','ALL'),('Models','3D MODELS'),('Textures','TEXTURES'),('Favourites','★ FAVOURITES')]:
   b=tk.Button(filterbar,text=label,command=lambda n=name:self.category(n),bg=pill_colors[name],fg='#302b43',activebackground='#f7f4fb',relief='raised',bd=2,font=('Segoe UI',8,'bold'),padx=8,pady=3); b.pack(side='left',padx=2); self.filter_buttons[name]=b
  ttk.Button(filterbar,text='DUPLICATES',command=self.duplicates).pack(side='right',padx=2); tk.Label(filterbar,text='SORT',bg='#222239',fg='#a9a5bd',font=('Segoe UI',8,'bold')).pack(side='right',padx=(4,2)); cb=ttk.Combobox(filterbar,textvariable=self.sort,values=['Name','Newest','Largest'],state='readonly',width=9); cb.pack(side='right'); cb.bind('<<ComboboxSelected>>',lambda e:self.reset())
  bar=tk.Frame(screen,bg='#171827'); bar.pack(fill='x',padx=10); self.heading=tk.Label(bar,bg='#171827',fg='#f2efff',font=('Segoe UI',12,'bold'),anchor='w'); self.heading.pack(side='left',pady=4)
  self.canvas=tk.Canvas(screen,bg='#171827',highlightthickness=0); self.canvas.pack(fill='both',expand=True,padx=5); self.grid=tk.Frame(self.canvas,bg='#171827'); self.win=self.canvas.create_window((0,0),window=self.grid,anchor='nw'); self.canvas.bind('<Configure>',lambda e:self.canvas.itemconfigure(self.win,width=e.width)); self.grid.bind('<Configure>',lambda e:self.canvas.configure(scrollregion=self.canvas.bbox('all'))); self.canvas.bind_all('<MouseWheel>',lambda e:self.canvas.yview_scroll(-int(e.delta/120),'units'))
  nav=tk.Frame(screen,bg='#25243a',highlightbackground='#77718d',highlightthickness=1); nav.pack(fill='x',pady=(3,0)); ttk.Button(nav,text='◀  PREV',command=lambda:self.move(-1)).pack(side='left',padx=4,pady=3); self.pages=tk.Label(nav,bg='#25243a',fg='#e9e4f8',font=('Segoe UI',9,'bold')); self.pages.pack(side='left',padx=(10,4),pady=3); tk.Label(nav,text='Go to page',bg='#25243a',fg='#cfc9e3',font=('Segoe UI',8,'bold')).pack(side='left',padx=(8,3)); self.page_choice=tk.StringVar(value='1'); self.page_picker=ttk.Combobox(nav,textvariable=self.page_choice,state='readonly',width=6); self.page_picker.pack(side='left',pady=3); self.page_picker.bind('<<ComboboxSelected>>',self.choose_page); ttk.Button(nav,text='NEXT  ▶',command=lambda:self.move(1)).pack(side='right',padx=4,pady=3)
  self.detail=tk.Frame(r,bg='#c8c0d9',width=252,highlightbackground='#f5f1fa',highlightthickness=2,relief='raised',bd=3); place_device(self.detail,1315,112,250,693); self.detail.pack_propagate(False); self.inspect_well=tk.Frame(self.detail,bg='#e8e4ee',highlightbackground='#8d86a1',highlightthickness=3,relief='ridge',bd=3); self.inspect_well.pack(fill='both',expand=True,padx=6,pady=6); self.inspector_preview=tk.Label(self.inspect_well,text='Select an asset',bg='#d2cede',fg='#514b66',font=('Segoe UI',14,'bold'),height=7,relief='sunken',bd=3); self.inspector_preview.pack(fill='x',padx=6,pady=(6,4)); self.info=tk.Label(self.inspect_well,text='Select an asset',wraplength=215,justify='left',bg='#e8e4ee',fg='#312d43',font=('Segoe UI',10,'bold')); self.info.pack(fill='x',padx=7,pady=3); self.meta=tk.Label(self.inspect_well,text='',wraplength=215,justify='left',bg='#e8e4ee',fg='#514c63',font=('Segoe UI',8),anchor='w'); self.meta.pack(fill='x',padx=7,pady=(0,4)); self.tags=tk.StringVar(); tk.Label(self.inspect_well,text='TAGS',bg='#e8e4ee',fg='#514c63',font=('Segoe UI',8,'bold')).pack(anchor='w',padx=7); self.tag_chips=tk.Frame(self.inspect_well,bg='#e8e4ee'); self.tag_chips.pack(fill='x',padx=6,pady=(1,2)); ttk.Entry(self.inspect_well,textvariable=self.tags).pack(fill='x',padx=6); tk.Label(self.inspect_well,text='NOTES / SOURCE',bg='#e8e4ee',fg='#514c63',font=('Segoe UI',8,'bold')).pack(anchor='w',padx=7,pady=4); self.notes=tk.Text(self.inspect_well,height=5,bg='#f7f5fa',fg='#373348',insertbackground='#373348',wrap='word',relief='sunken',bd=2,highlightthickness=1,highlightbackground='#a19bb0'); self.notes.pack(fill='x',padx=6); self.inspector_photo=None
  for label,fn in [('SAVE METADATA',self.save),('TOGGLE FAVOURITE',self.favorite),('OPEN ASSET',lambda:self.open(False)),('OPEN FOLDER',lambda:self.open(True))]: ttk.Button(self.inspect_well,text=label,command=fn,style='Accent.TButton' if label=='OPEN ASSET' else 'TButton').pack(fill='x',padx=7,pady=2)
  self.audio=tk.Frame(self.inspect_well,bg='#e8e4ee')
  tk.Label(self.audio,text='AUDIO PLAYBACK',bg='#e8e4ee',fg='#514b66',font=('Segoe UI',9,'bold')).pack(anchor='w',pady=(8,4))
  self.audio_name=tk.Label(self.audio,text='',bg='#e8e4ee',fg='#363147',wraplength=230,justify='left'); self.audio_name.pack(fill='x',pady=3)
  controls=tk.Frame(self.audio,bg='#e8e4ee'); controls.pack(fill='x',pady=4)
  self.play_btn=ttk.Button(controls,text='▶ Play',command=self.play_audio); self.play_btn.pack(side='left',expand=True,fill='x',padx=(0,3))
  ttk.Button(controls,text='■ Stop',command=self.stop_audio).pack(side='left',expand=True,fill='x',padx=(3,0))
  tk.Label(self.audio,text='Volume',bg='#e8e4ee',fg='#625b77').pack(anchor='w')
  self.volume=tk.DoubleVar(value=0.8); ttk.Scale(self.audio,from_=0,to=1,variable=self.volume,command=self.set_volume).pack(fill='x')
  self.audio.pack_forget(); self.audio_path=None; self.audio_paused=False; self.audio_backend=None
  self.video=tk.Frame(self.inspect_well,bg='#e8e4ee'); tk.Label(self.video,text='VIDEO PLAYBACK',bg='#e8e4ee',fg='#514b66',font=('Segoe UI',9,'bold')).pack(anchor='w',pady=(8,4))
  self.video_frame=tk.Label(self.video,text='Opens in the large player window',bg='#d2cede',fg='#514b66',wraplength=220,width=28,height=2); self.video_frame.pack(fill='x')
  vcontrols=tk.Frame(self.video,bg='#e8e4ee'); vcontrols.pack(fill='x',pady=4)
  self.video_play_btn=ttk.Button(vcontrols,text='▶ Play',command=self.play_video); self.video_play_btn.pack(side='left',expand=True,fill='x',padx=(0,3))
  ttk.Button(vcontrols,text='■ Stop',command=self.stop_video).pack(side='left',expand=True,fill='x',padx=(3,0))
  tk.Label(self.video,text='Volume',bg='#e8e4ee',fg='#625b77').pack(anchor='w')
  self.video_volume=tk.DoubleVar(value=0.8); ttk.Scale(self.video,from_=0,to=1,variable=self.video_volume,command=self.set_video_volume).pack(fill='x')
  self.video.pack_forget(); self.video_player=None; self.video_paused=False; self.video_path=None; self.video_window=None; self.video_display=None; self.video_photo=None; self.video_popup_play=None
  r.protocol('WM_DELETE_WINDOW',self.close_app)
  ab=tk.Canvas(r,width=104,height=50,bg='#c7bfd8',highlightthickness=0); place_device(ab,1374,931,104,50); self.ab_base=self.device_base.crop((1374,931,1478,981)); self.ab_photo=ImageTk.PhotoImage(self.ab_base); self.ab_bg=ab.create_image(0,0,image=self.ab_photo,anchor='nw'); ab.create_oval(2,8,44,50,fill='#b54672',outline='#5c3155',width=3); ab.create_oval(57,2,99,44,fill='#76609f',outline='#4c4268',width=3); ab.create_text(23,29,text='B',fill='#fff7ff',font=('Segoe UI',11,'bold')); ab.create_text(78,23,text='A',fill='#fff7ff',font=('Segoe UI',11,'bold')); self.ab_canvas=ab
  self.bg_music_path=Path(__file__).parent/'UIAssets'/'vault_background.mp3'; self.bg_music_playing=False; self.bg_music_suspended=False; self.bg_music_start_error=False; self.bg_music_player=None; self.bg_music_duration=0.0; self.bg_music_position=0.0; self.bg_drag_mode=None
  self.bg_music_volume=tk.DoubleVar(value=initial_music_volume); self.draw_music_controls()
  self.device_canvas.bind('<Button-1>',self.music_control_press,add='+'); self.device_canvas.bind('<B1-Motion>',self.music_control_drag,add='+'); self.device_canvas.bind('<ButtonRelease-1>',lambda e:setattr(self,'bg_drag_mode',None),add='+')
  self.refresh(); r.after(150,self.poll); r.after(500,self.scan); r.after(850,self.start_background_music); r.after(120000,self.auto_scan)
 def auto_scan(self):
  if not self.busy: self.scan()
  self.r.after(120000,self.auto_scan)
 def media_folder_label(self):
  return 'Media scan: '+(self.media_root if self.media_root else 'off (choose a folder)')
 def choose_media_folder(self):
  folder=filedialog.askdirectory(title='Choose the folder to scan for audio and video',initialdir=self.media_root or None)
  if not folder:return
  drive,tail=os.path.splitdrive(os.path.abspath(folder))
  if not in_scope(folder) or not tail.strip('\\/') or not safe_media_dir(folder,folder):
   messagebox.showwarning('Folder not available','Choose a subfolder on D:, E:, or F: that is not in an excluded cache, system, or launcher folder.')
   return
  self.media_root=os.path.normpath(folder); self.db.execute("INSERT OR REPLACE INTO settings(key,value) VALUES('media_root',?)",(self.media_root,)); self.db.commit(); self.media_label.config(text=self.media_folder_label()); self.status.set('Media folder saved; scanning audio and video there.'); self.scan()
 def clear_media_folder(self):
  self.media_root=None; self.db.execute("DELETE FROM settings WHERE key='media_root'"); self.db.commit(); self.media_label.config(text=self.media_folder_label()); self.status.set('Media folder cleared.'); self.scan()
 def category(self,n): self.cat.set(n); self.reset()
 def reset(self): self.page=0; self.refresh()
 def move(self,n): self.page=max(0,min(self.maxpage,self.page+n)); self.refresh()
 def choose_page(self,event=None):
  try:self.page=max(0,min(self.maxpage,int(self.page_choice.get())-1))
  except (TypeError,ValueError):self.page=0
  self.refresh()
 def refresh(self):
  for w in self.grid.winfo_children(): w.destroy()
  self.photos=[]; cat=self.cat.get(); where=['(path LIKE ? OR tags LIKE ? OR notes LIKE ?)']; q='%'+self.search.get()+'%'; args=[q,q,q]
  if cat=='Favourites': where.append('favorite=1')
  elif cat=='Duplicates': where.append('digest != "" AND digest IN (SELECT digest FROM assets WHERE digest != "" GROUP BY digest HAVING COUNT(*)>1)')
  elif cat!='All assets': where.append('category=?'); args.append(cat)
  clause=' WHERE '+' AND '.join(where); count=self.db.execute('SELECT COUNT(*) FROM assets'+clause,args).fetchone()[0]; self.maxpage=max(0,(count-1)//24); self.page=min(self.page,self.maxpage); order='digest, path COLLATE NOCASE' if cat=='Duplicates' else {'Name':'path COLLATE NOCASE','Newest':'modified DESC','Largest':'size DESC'}[self.sort.get()]; rows=self.db.execute('SELECT path,category,size,favorite FROM assets'+clause+' ORDER BY '+order+' LIMIT 24 OFFSET ?',args+[self.page*24]).fetchall()
  if cat=='Duplicates':
   group_count=self.db.execute('SELECT COUNT(DISTINCT digest) FROM assets'+clause,args).fetchone()[0]; self.heading.config(text=f'{group_count:,} EXACT MATCH GROUPS  ·  {count:,} FILES')
  else:self.heading.config(text=f'{cat.upper()}  /  {count:,} ASSETS')
  self.pages.config(text=f'{self.page+1}  /  {self.maxpage+1}'); self.page_picker.configure(values=[str(i) for i in range(1,self.maxpage+2)]); self.page_choice.set(str(self.page+1))
  total=self.db.execute('SELECT COUNT(*) FROM assets').fetchone()[0]
  favourites=self.db.execute('SELECT COUNT(*) FROM assets WHERE favorite=1').fetchone()[0]
  duplicates=self.db.execute("SELECT COUNT(*) FROM (SELECT digest FROM assets WHERE digest != '' GROUP BY digest HAVING COUNT(*)>1)").fetchone()[0]
  self.nav_buttons['All assets'][0].config(text=f'◇  All Assets  ·  {total:,}')
  self.nav_buttons['Favourites'][0].config(text=f'♥  Favourites  ·  {favourites:,}')
  self.nav_buttons['Duplicates'][0].config(text=f'▣  Duplicates  ·  {duplicates:,}')
  for key in TYPES:
   if key in self.nav_buttons:self.nav_buttons[key][0].config(text=f'{self.nav_buttons[key][1]}  ·  {self.db.execute("SELECT COUNT(*) FROM assets WHERE category=?",(key,)).fetchone()[0]:,}')
  if rows and (self.selected is None or not any(row[0]==self.selected for row in rows)): self.selected=rows[0][0]
  frame_colors=['#25b5c9','#7560c8','#d65a9b','#58b879','#df8a3c','#498ad4']
  for i,(p,c,z,f) in enumerate(rows):
   selected=(p==self.selected); edge='#32d7b5' if selected else frame_colors[i%len(frame_colors)]; surface='#24243d'; card=tk.Frame(self.grid,bg=edge,height=205,width=145,highlightbackground='#26243c' if not selected else '#147b72',highlightthickness=4 if selected else 3,relief='raised',bd=3); card.grid(row=i//6,column=i%6,sticky='nsew',padx=3,pady=3); card.pack_propagate(False); self.grid.columnconfigure(i%6,weight=1); inner=tk.Frame(card,bg=surface); inner.pack(fill='both',expand=True,padx=3,pady=3); previewbox=tk.Frame(inner,bg='#111522',height=132,relief='sunken',bd=3); previewbox.pack(fill='both',expand=True,padx=3,pady=(3,2)); previewbox.pack_propagate(False); icon=tk.Label(previewbox,text=Path(p).suffix.upper().strip('.'),font=('Segoe UI',16,'bold'),bg='#111522',fg='#e9e2ff'); icon.pack(fill='both',expand=True); tk.Label(previewbox,text='■',bg='#111522',fg=edge,font=('Segoe UI',8,'bold')).place(x=3,y=2); tk.Label(previewbox,text='■',bg='#111522',fg=edge,font=('Segoe UI',8,'bold')).place(relx=1.0,rely=1.0,anchor='se')
   if c in ('Textures','Models'):
    try:
     from PIL import Image,ImageTk
     preview=self.db.execute("SELECT image FROM previews WHERE path=?",(p,)).fetchone() if c=="Models" else (p,);
     if not preview or not preview[0]: raise ValueError("No preview")
     im=Image.open(preview[0]); im.thumbnail((220,135)); ph=ImageTk.PhotoImage(im); self.photos.append(ph); icon.config(image=ph,text='',bg='#111522')
    except Exception:
     if c=='Models': icon.config(text=Path(p).suffix.upper().strip('.')+'\nPreview unavailable',font=('Segoe UI',12,'bold'))
   name=tk.Label(inner,text=Path(p).name,bg=surface,fg='#f5f0ff',wraplength=130,anchor='w',font=('Segoe UI',8,'bold')); name.pack(fill='x',padx=5,pady=(1,0)); sub=tk.Label(inner,text=f'{c} · {z/1048576:.1f}MB · {Path(p).suffix.upper().strip(".")}'+(' ★' if f else ''),bg=surface,fg='#c2bad8',anchor='w',font=('Segoe UI',7)); sub.pack(fill='x',padx=5,pady=(0,3))
   if c in ('Audio','Video'):
    ttk.Button(inner,text='▶ PLAY',command=lambda p=p,c=c:self.play_from_card(p,c)).pack(fill='x',padx=5,pady=(0,3))
   for w in (card,inner,previewbox,icon,name,sub): w.bind('<Button-1>',lambda e,p=p:(self.select(p),self.refresh()))
  if not rows: tk.Label(self.grid,text='NO ASSETS FOUND  /  SCANNING MAY STILL BE IN PROGRESS',bg='#171827',fg='#ded8ed',font=('Segoe UI',11,'bold')).pack(pady=35)
  elif self.selected: self.select(self.selected)
  self.canvas.yview_moveto(0)
 def select(self,p):
  row=self.db.execute('SELECT path,category,size,modified,favorite,tags,notes,digest FROM assets WHERE path=?',(p,)).fetchone(); self.selected=p; self.info.config(text=Path(p).name); modified=datetime.datetime.fromtimestamp(row[3]).strftime('%Y-%m-%d %H:%M') if row[3] else 'Unknown'; self.meta.config(text=f"TYPE     {row[1]} ({Path(p).suffix.upper().strip('.')})\nSIZE     {row[2]/1048576:.2f} MB\nMODIFIED {modified}\nPATH     {p}"); self.tags.set(row[5]); [w.destroy() for w in self.tag_chips.winfo_children()]; [tk.Label(self.tag_chips,text=tag.strip(),bg='#c8c3d5',fg='#403a56',font=('Segoe UI',8,'bold'),relief='raised',bd=1,padx=5,pady=2).pack(side='left',padx=2,pady=1) for tag in row[5].replace(';',',').split(',') if tag.strip()]; self.notes.delete('1.0','end'); self.notes.insert('1.0',row[6]); self.inspector_photo=None
  try:
   preview=self.db.execute('SELECT image FROM previews WHERE path=?',(p,)).fetchone() if row[1]=='Models' else (p,) if row[1]=='Textures' else None
   if preview and preview[0]:
    from PIL import Image,ImageTk
    im=Image.open(preview[0]); im.thumbnail((240,160)); self.inspector_photo=ImageTk.PhotoImage(im); self.inspector_preview.config(image=self.inspector_photo,text='',height=0,bg='#c5c1d2')
   else:self.inspector_preview.config(image='',text=(Path(p).suffix.upper().strip('.') or row[1].upper()),height=8,bg='#d2cede')
  except Exception:self.inspector_preview.config(image='',text=(Path(p).suffix.upper().strip('.') or row[1].upper()),height=8,bg='#d2cede')
  if row[1]=='Audio': self.audio_name.config(text=Path(p).name); self.audio.pack(fill='x',padx=9,pady=4); self.play_btn.config(text='▶ Resume' if self.audio_path==p and self.audio_paused else ('Ⅱ Pause' if self.audio_path==p and self.audio_backend and self.audio_backend.get_busy() else '▶ Play'))
  else: self.audio.pack_forget()
  if self.video_player and (row[1]!='Video' or self.video_path!=p):self.stop_video(close_window=row[1]!='Video')
  if row[1]=='Video': self.video.pack(fill='x',padx=9,pady=4)
  else: self.video.pack_forget()
 def play_from_card(self,p,category):
  self.select(p)
  if category=='Audio': self.play_audio()
  else: self.play_video()
 def draw_music_controls(self):
  if not hasattr(self,'device_canvas'):return
  sx=getattr(self,'device_sx',1.0); sy=getattr(self,'device_sy',1.0); scale=min(sx,sy); c=self.device_canvas; c.delete('music_ui')
  def xy(x,y):return int(x*sx),int(y*sy)
  def box(x1,y1,x2,y2):return int(x1*sx),int(y1*sy),int(x2*sx),int(y2*sy)
  c.create_text(*xy(940,946),text='♫ MUSIC',anchor='w',font=('Segoe UI',max(8,int(9*scale)),'bold'),fill='#51476b',tags=('music_ui',))
  c.create_rectangle(*box(1005,927,1048,962),fill='#786b91',outline='#5a506d',width=max(1,int(2*scale)),tags=('music_ui','music_toggle'))
  c.create_rectangle(*box(1008,930,1045,959),fill='#cbbfdc',outline='#eee8f4',width=max(1,int(scale)),tags=('music_ui','music_toggle'))
  icon='Ⅱ' if self.bg_music_playing else '▶'; c.create_text(*xy(1026,945),text=icon,font=('Segoe UI',max(9,int(11*scale)),'bold'),fill='#4b425f',tags=('music_ui','music_toggle'))
  c.create_text(*xy(1056,930),text=self.format_music_time(self.bg_music_position),anchor='w',font=('Segoe UI',max(7,int(8*scale)),'bold'),fill='#51476b',tags=('music_ui',))
  c.create_text(*xy(1290,930),text=self.format_music_time(self.bg_music_duration) if self.bg_music_duration else '--:--',anchor='w',font=('Segoe UI',max(7,int(8*scale)),'bold'),fill='#51476b',tags=('music_ui',))
  c.create_rectangle(*box(1110,925,1278,942),fill='#625873',outline='#4c435f',width=max(1,int(scale)),tags=('music_ui','music_seek'))
  c.create_rectangle(*box(1114,928,1274,939),fill='#b9accd',outline='#e5dff0',width=max(1,int(scale)),tags=('music_ui','music_seek'))
  seek_fraction=max(0.0,min(1.0,self.bg_music_position/self.bg_music_duration)) if self.bg_music_duration else 0.0; seek_x=1114+int(160*seek_fraction)
  if seek_x>1114:c.create_rectangle(*box(1115,929,seek_x,938),fill='#38bda9',outline='',tags=('music_ui','music_seek'))
  c.create_oval(*box(seek_x-5,923,seek_x+5,944),fill='#ece7f3',outline='#675d7a',width=max(1,int(2*scale)),tags=('music_ui','music_seek'))
  c.create_text(*xy(1056,957),text='VOL',anchor='w',font=('Segoe UI',max(6,int(7*scale)),'bold'),fill='#655a7b',tags=('music_ui',))
  c.create_rectangle(*box(1110,949,1278,966),fill='#625873',outline='#4c435f',width=max(1,int(scale)),tags=('music_ui','music_volume'))
  c.create_rectangle(*box(1114,952,1274,963),fill='#b9accd',outline='#e5dff0',width=max(1,int(scale)),tags=('music_ui','music_volume'))
  volume_fraction=max(0.0,min(1.0,self.bg_music_volume.get()/0.5)); volume_x=1114+int(160*volume_fraction)
  if volume_x>1114:c.create_rectangle(*box(1115,953,volume_x,962),fill='#38bda9',outline='',tags=('music_ui','music_volume'))
  c.create_oval(*box(volume_x-5,947,volume_x+5,968),fill='#ece7f3',outline='#675d7a',width=max(1,int(2*scale)),tags=('music_ui','music_volume'))
  c.tag_bind('music_toggle','<Enter>',lambda e:c.config(cursor='hand2')); c.tag_bind('music_toggle','<Leave>',lambda e:c.config(cursor='')); c.tag_bind('music_toggle','<Button-1>',lambda e:self.toggle_background_music())
 def format_music_time(self,seconds):
  total=max(0,int(seconds or 0)); hours,remain=divmod(total,3600); minutes,secs=divmod(remain,60)
  return f'{hours}:{minutes:02d}:{secs:02d}' if hours else f'{minutes}:{secs:02d}'
 def music_control_press(self,event):
  sx=max(.01,getattr(self,'device_sx',1.0)); x=event.x/sx; y=event.y/max(.01,getattr(self,'device_sy',1.0))
  if 1107<=x<=1281 and 922<=y<=945:self.bg_drag_mode='seek'; self.adjust_music_seek(x)
  elif 1107<=x<=1281 and 946<=y<=969:self.bg_drag_mode='volume'; self.adjust_background_music_volume(x)
 def music_control_drag(self,event):
  if not self.bg_drag_mode:return
  sx=max(.01,getattr(self,'device_sx',1.0)); x=event.x/sx
  if self.bg_drag_mode=='seek':self.adjust_music_seek(x)
  else:self.adjust_background_music_volume(x)
 def adjust_background_music_volume(self,x):
  value=max(0.0,min(0.5,(x-1114)/160*.5)); self.set_background_music_volume(value); self.draw_music_controls()
 def adjust_music_seek(self,x):
  if not self.bg_music_player or not self.bg_music_duration:return
  target=max(0.0,min(self.bg_music_duration,(x-1114)/160*self.bg_music_duration))
  try:
   self.bg_music_player.seek(target,relative=False,accurate=True); self.bg_music_position=target; self.draw_music_controls()
  except Exception as e:self.status.set(f'Could not seek background music: {e}')
 def start_background_music(self):
  if not self.bg_music_enabled or self.bg_music_playing:return
  if self.audio_path or self.video_player:
   self.bg_music_suspended=True; return
  if not self.bg_music_path.is_file():
   self.bg_music_start_error=True; self.status.set('Background music file is missing'); return
  try:
   from ffpyplayer.player import MediaPlayer
   if self.bg_music_player is None:
    self.bg_music_player=MediaPlayer(str(self.bg_music_path),ff_opts={'vn':'1','volume':self.bg_music_volume.get()})
    metadata=self.bg_music_player.get_metadata() or {}; self.bg_music_duration=float(metadata.get('duration') or 0.0)
   self.bg_music_player.set_volume(self.bg_music_volume.get())
   self.bg_music_player.set_pause(False)
   self.bg_music_playing=True; self.bg_music_suspended=False; self.draw_music_controls()
   self.r.after(150,self.background_music_tick)
  except Exception as e:
   self.bg_music_start_error=True; self.draw_music_controls(); self.status.set(f'Background music unavailable: {e}')
 def background_music_tick(self):
  if not self.bg_music_player or not self.bg_music_playing:return
  try:
   frame,delay=self.bg_music_player.get_frame(); metadata=self.bg_music_player.get_metadata() or {}
   if not self.bg_music_duration:self.bg_music_duration=float(metadata.get('duration') or 0.0)
   position=self.bg_music_player.get_pts()
   if isinstance(position,(int,float)) and position>=0:self.bg_music_position=min(float(position),self.bg_music_duration or float(position))
   if delay=='eof':self.bg_music_player.seek(0,relative=False,accurate=True); self.bg_music_position=0.0
   self.draw_music_controls(); self.r.after(250,self.background_music_tick)
  except Exception as e:
   self.bg_music_playing=False; self.draw_music_controls(); self.status.set(f'Background music stopped: {e}')
 def pause_background_music(self):
  if self.bg_music_playing and self.bg_music_player:
   self.bg_music_position=max(0.0,float(self.bg_music_player.get_pts())); self.bg_music_player.set_pause(True); self.bg_music_playing=False; self.bg_music_suspended=self.bg_music_enabled; self.draw_music_controls()
 def resume_background_music(self):
  if self.bg_music_enabled and not self.audio_path and not self.video_player:self.start_background_music()
 def toggle_background_music(self):
  self.bg_music_enabled=not self.bg_music_enabled
  if self.bg_music_enabled:self.start_background_music()
  elif self.bg_music_player:
   self.bg_music_player.set_pause(True); self.bg_music_position=max(0.0,float(self.bg_music_player.get_pts())); self.bg_music_playing=False; self.bg_music_suspended=False
  self.db.execute("INSERT OR REPLACE INTO settings(key,value) VALUES('background_music_enabled',?)",('1' if self.bg_music_enabled else '0')); self.db.commit()
  self.draw_music_controls()
 def set_background_music_volume(self,value):
  try:
   volume=max(0.0,min(0.5,float(value))); self.bg_music_volume.set(volume)
   self.db.execute("INSERT OR REPLACE INTO settings(key,value) VALUES('background_music_volume',?)",(str(volume),)); self.db.commit()
   if self.bg_music_player:self.bg_music_player.set_volume(volume)
  except (ValueError,sqlite3.Error):pass
 def play_audio(self):
  if not self.selected:return
  if self.audio_path==self.selected and self.audio_backend:
   if self.audio_paused: self.audio_backend.unpause(); self.audio_paused=False; self.play_btn.config(text='Ⅱ Pause')
   elif self.audio_backend.get_busy(): self.audio_backend.pause(); self.audio_paused=True; self.play_btn.config(text='▶ Resume')
   return
  self.pause_background_music()
  try:
   import pygame
   if self.audio_backend is None or not pygame.mixer.get_init():
    pygame.mixer.init(); self.audio_backend=pygame.mixer.music
   self.audio_backend.load(self.selected); self.audio_backend.set_volume(self.volume.get()); self.audio_backend.play(); self.audio_path=self.selected; self.audio_paused=False; self.play_btn.config(text='Ⅱ Pause'); self.status.set('Playing '+Path(self.selected).name)
  except Exception as e:
   self.resume_background_music()
   messagebox.showerror('Audio playback unavailable',f'Could not play this audio file. Check that pygame is installed and the file uses a supported codec.\n\n{e}')
 def stop_audio(self):
  if self.audio_backend:self.audio_backend.stop()
  self.audio_path=None; self.audio_paused=False; self.play_btn.config(text='▶ Play')
  self.resume_background_music()
 def set_volume(self,value):
  if self.audio_path and self.audio_backend:self.audio_backend.set_volume(float(value))
 def play_video(self):
  if not self.selected:return
  if self.video_path==self.selected and self.video_player:
   self.video_player.set_pause(not self.video_paused); self.video_paused=not self.video_paused
   self.update_video_buttons(); self.r.after(15,self.video_tick); return
  self.stop_video(close_window=True,resume_music=False); self.pause_background_music()
  try:
   from ffpyplayer.player import MediaPlayer
   if self.audio_backend:
    self.audio_backend.stop()
    self.audio_path=None; self.audio_paused=False
   self.video_player=MediaPlayer(self.selected,ff_opts={'out_fmt':'rgb24','x':960,'y':540},volume=self.video_volume.get())
   self.video_path=self.selected; self.video_paused=False; self.open_video_window(); self.update_video_buttons(); self.video_frame.config(text='Playing in the video window'); self.r.after(15,self.video_tick)
  except Exception as e:
   self.stop_video(); messagebox.showerror('Video playback unavailable',f'Could not play this video in Asset Vault. Check that FFpyPlayer is installed and the file uses a supported codec.\n\n{e}')
 def open_video_window(self):
  if self.video_window and self.video_window.winfo_exists():
   self.video_window.lift(); return
  win=tk.Toplevel(self.r); win.title('Asset Vault — Video Preview'); win.geometry('1100x720'); win.minsize(720,480); win.configure(bg='#b8b4c9')
  self.video_window=win
  self.video_display=tk.Label(win,text='Loading video…',bg='#080b10',fg='#9aafc5'); self.video_display.pack(fill='both',expand=True,padx=14,pady=(14,8))
  controls=tk.Frame(win,bg='#c7c3d5',highlightbackground='#847d9e',highlightthickness=2); controls.pack(fill='x',padx=14,pady=(0,12))
  self.video_popup_play=ttk.Button(controls,text='Ⅱ Pause',command=self.play_video); self.video_popup_play.pack(side='left',padx=(0,8))
  ttk.Button(controls,text='■ Stop',command=self.stop_video).pack(side='left',padx=(0,14))
  tk.Label(controls,text='Volume',bg='#c7c3d5',fg='#514b66').pack(side='left',padx=(4,8))
  ttk.Scale(controls,from_=0,to=1,variable=self.video_volume,command=self.set_video_volume).pack(side='left',fill='x',expand=True)
  win.protocol('WM_DELETE_WINDOW',lambda:self.stop_video(close_window=True))
 def update_video_buttons(self):
  label='▶ Resume' if self.video_paused else 'Ⅱ Pause'
  if hasattr(self,'video_play_btn'):self.video_play_btn.config(text=label)
  if self.video_popup_play:self.video_popup_play.config(text=label)
 def video_tick(self):
  if not self.video_player or self.video_paused:return
  try:
   frame,delay=self.video_player.get_frame()
   if delay=='eof': self.stop_video(); self.video_frame.config(text='Playback finished'); return
   if frame:
    image,_pts=frame; w,h=image.get_size(); raw=image.to_bytearray()[0]
    from PIL import Image,ImageTk
    pic=Image.frombytes('RGB',(w,h),bytes(raw)); pic.thumbnail((1040,590)); self.video_photo=ImageTk.PhotoImage(pic)
    if self.video_display and self.video_window and self.video_window.winfo_exists():self.video_display.config(image=self.video_photo,text='')
   ms=int(max(12,min(60,(delay if isinstance(delay,(int,float)) and delay>0 else .033)*1000)))
   self.r.after(ms,self.video_tick)
  except Exception as e:
   self.stop_video(); self.video_frame.config(text='Video preview failed'); self.status.set(f'Video playback failed: {e}')
 def stop_video(self,close_window=False,resume_music=True):
  player=self.video_player; self.video_player=None; self.video_path=None; self.video_paused=False; self.video_photo=None
  if player:
   try: player.close_player()
   except Exception: pass
  if hasattr(self,'video_play_btn'):self.video_play_btn.config(text='▶ Play')
  if self.video_popup_play:self.video_popup_play.config(text='▶ Play')
  if self.video_display and self.video_window and self.video_window.winfo_exists():self.video_display.config(image='',text='Playback stopped')
  if close_window and self.video_window:
   win=self.video_window; self.video_window=None; self.video_display=None; self.video_popup_play=None
   try:
    if win.winfo_exists():win.destroy()
   except tk.TclError:pass
  if hasattr(self,'video_frame'):self.video_frame.config(text='Playback opens in a larger player window')
  if resume_music:self.resume_background_music()
 def set_video_volume(self,value):
  if self.video_player:self.video_player.set_volume(float(value))
 def close_app(self):
  self.stop_video(close_window=True,resume_music=False)
  if self.bg_music_player:
   try:self.bg_music_player.close_player()
   except Exception:pass
  try:
   import pygame
   pygame.mixer.music.stop(); pygame.mixer.quit()
  except Exception:pass
  self.db.close(); self.r.destroy()
 def sync_metadata_backup(self,p):
  row=self.db.execute('SELECT favorite,tags,notes FROM assets WHERE path=?',(p,)).fetchone()
  if row and (row[0] or row[1] or row[2]):self.db.execute('INSERT OR REPLACE INTO metadata_backup(path,favorite,tags,notes) VALUES(?,?,?,?)',(p,*row))
  else:self.db.execute('DELETE FROM metadata_backup WHERE path=?',(p,))
 def save(self):
  if self.selected: self.db.execute('UPDATE assets SET tags=?,notes=? WHERE path=?',(self.tags.get(),self.notes.get('1.0','end-1c'),self.selected)); self.sync_metadata_backup(self.selected); self.db.commit(); self.status.set('Metadata saved'); self.refresh()
 def favorite(self):
  if self.selected: self.db.execute('UPDATE assets SET favorite=1-favorite WHERE path=?',(self.selected,)); self.sync_metadata_backup(self.selected); self.db.commit(); self.refresh()
 def open(self,folder):
  if not self.selected:return
  p=str(Path(self.selected).parent) if folder else self.selected
  try:
   if sys.platform=='win32': os.startfile(p)
   else: subprocess.Popen(['xdg-open',p])
  except OSError as e: messagebox.showerror('Cannot open',str(e))
 def roots(self): messagebox.showinfo('Detected drives','\n'.join(drives()) or 'No fixed drives detected.')
 def scan(self):
  if self.busy:self.rescan_requested=True; return
  roots=drives(); self.busy=True; self.status.set('Discovering assets on D:, E: and F:…'); threading.Thread(target=self.worker,args=(roots,False,self.media_root),daemon=True).start()
 def duplicates(self):
  if self.busy:return
  self.busy=True; self.status.set('Checking file contents…'); threading.Thread(target=self.worker,args=([],True),daemon=True).start()
 def worker(self,roots,dup,media_root=None):
  c=connect(); n=0; errors=0
  try:
   if dup:
    project_roots={os.path.normcase(os.path.abspath(os.path.dirname(p))) for (p,) in c.execute("SELECT path FROM assets WHERE lower(path) LIKE '%.uproject'").fetchall()}
    for (old,) in c.execute('SELECT path FROM assets').fetchall():
     old_abs=os.path.normcase(os.path.abspath(old))
     in_unreal_project=any(old_abs.startswith(project_root.rstrip(os.sep)+os.sep) for project_root in project_roots)
     if excluded(old) or in_unreal_project:
      c.execute('DELETE FROM assets WHERE path=?',(old,)); c.execute('DELETE FROM previews WHERE path=?',(old,))
    c.commit(); c.execute('UPDATE assets SET digest=""'); rows=c.execute('SELECT path FROM assets WHERE size IN (SELECT size FROM assets GROUP BY size HAVING COUNT(*)>1)').fetchall()
    for (p,) in rows:
     try:
      h=hashlib.sha256()
      with open(p,'rb') as f:
       for b in iter(lambda:f.read(1048576),b''): h.update(b)
      c.execute('UPDATE assets SET digest=? WHERE path=?',(h.hexdigest(),p)); n+=1
     except OSError: errors+=1
    for (digest,) in c.execute("SELECT digest FROM assets WHERE digest!='' GROUP BY digest HAVING COUNT(*)>1").fetchall():
     matches=c.execute('SELECT path,category FROM assets WHERE digest=?',(digest,)).fetchall()
     if matches and all(category=='Textures' for _,category in matches) and is_export_format_texture_group([path for path,_ in matches]):
      c.executemany('UPDATE assets SET digest="" WHERE path=?',((path,) for path,_ in matches))
   else:
    # Remove previously indexed excluded locations from the catalogue only.
    for (old,) in c.execute('SELECT path FROM assets').fetchall():
     if excluded(old):
      c.execute('DELETE FROM assets WHERE path=?',(old,)); c.execute('DELETE FROM previews WHERE path=?',(old,))
    c.commit()
    for root in roots:
     if not os.path.isdir(root): continue
     seen=set(); walk_errors=[]; root_errors=0; project_roots=set()
     for d,ds,fs in os.walk(root,followlinks=False,onerror=walk_errors.append):
      if any(Path(name).suffix.lower()=='.uproject' for name in fs):
       project_roots.add(os.path.normcase(os.path.abspath(d))); ds[:]=[]; continue
      ds[:]=[name for name in ds if safe_dir(os.path.join(d,name))]
      model_dir=any(Path(name).suffix.lower() in EXT and EXT[Path(name).suffix.lower()]=='Models' for name in fs)
      for f in fs:
       p=os.path.join(d,f); cat=EXT.get(Path(f).suffix.lower())
       if not cat or cat in ('Audio','Video') or excluded(p) or os.path.islink(p):continue
       if cat=='Textures' and not (model_dir or texture_candidate(p)): continue
       try:
        if getattr(os.lstat(p), "st_file_attributes", 0)&1024: continue
        st=os.stat(p); seen.add(p); c.execute('INSERT INTO assets(path,category,size,modified) VALUES(?,?,?,?) ON CONFLICT(path) DO UPDATE SET category=excluded.category,size=excluded.size,modified=excluded.modified,digest=CASE WHEN assets.modified=excluded.modified AND assets.size=excluded.size THEN assets.digest ELSE "" END',(p,cat,st.st_size,st.st_mtime)); n+=1
       except OSError: errors+=1; root_errors+=1
       if n and n%500==0:c.commit(); self.q.put(('progress',f'Indexed {n:,} files…'))
     errors+=len(walk_errors); root_errors+=len(walk_errors)
     if not root_errors:
      for (old,) in c.execute('SELECT path FROM assets').fetchall():
       in_root=os.path.normcase(os.path.abspath(old)).startswith(os.path.normcase(os.path.abspath(root)).rstrip(os.sep)+os.sep)
       old_abs=os.path.normcase(os.path.abspath(old))
       in_unreal_project=any(old_abs.startswith(project_root.rstrip(os.sep)+os.sep) for project_root in project_roots)
       if in_unreal_project or (in_root and os.path.isdir(os.path.dirname(old)) and ((old not in seen and not os.path.exists(old)) or (c.execute('SELECT category FROM assets WHERE path=?',(old,)).fetchone() or (None,))[0]=='Textures' and os.path.exists(old) and old not in seen)):
        c.execute('DELETE FROM assets WHERE path=?',(old,)); c.execute('DELETE FROM previews WHERE path=?',(old,))
    media_seen=set(); media_errors=[]
    if media_root and os.path.isdir(media_root) and safe_media_dir(media_root,media_root):
     for d,ds,fs in os.walk(media_root,followlinks=False,onerror=media_errors.append):
      ds[:]=[name for name in ds if safe_media_dir(os.path.join(d,name),media_root)]
      for f in fs:
       p=os.path.join(d,f); cat=EXT.get(Path(f).suffix.lower())
       if cat not in ('Audio','Video') or not safe_media_dir(p,media_root):continue
       try:
        if getattr(os.lstat(p),'st_file_attributes',0)&1024:continue
        st=os.stat(p); media_seen.add(p); c.execute('INSERT INTO assets(path,category,size,modified) VALUES(?,?,?,?) ON CONFLICT(path) DO UPDATE SET category=excluded.category,size=excluded.size,modified=excluded.modified',(p,cat,st.st_size,st.st_mtime)); n+=1
       except OSError:errors+=1; media_errors.append(p)
     if not media_errors:
      for (old,) in c.execute("SELECT path FROM assets WHERE category IN ('Audio','Video')").fetchall():
       if old not in media_seen:c.execute('DELETE FROM assets WHERE path=?',(old,)); c.execute('DELETE FROM previews WHERE path=?',(old,))
     else:self.q.put(('progress','Selected media folder had access errors; existing media entries were kept.'))
    elif not media_root:
     for (old,) in c.execute("SELECT path FROM assets WHERE category IN ('Audio','Video')").fetchall():
      c.execute('DELETE FROM assets WHERE path=?',(old,)); c.execute('DELETE FROM previews WHERE path=?',(old,))
    else:self.q.put(('progress','Selected media folder is unavailable; existing media entries were kept.'))
    c.execute('UPDATE assets SET favorite=COALESCE((SELECT favorite FROM metadata_backup WHERE metadata_backup.path=assets.path),favorite), tags=COALESCE((SELECT tags FROM metadata_backup WHERE metadata_backup.path=assets.path),tags), notes=COALESCE((SELECT notes FROM metadata_backup WHERE metadata_backup.path=assets.path),notes)')
    c.commit()
    self.q.put(('indexed',f'{n:,} assets indexed · preparing thumbnails…'))
    for p,z,m in c.execute("SELECT path,size,modified FROM assets WHERE category='Models'").fetchall():
     prev=c.execute('SELECT modified,size,renderer_version FROM previews WHERE path=?',(p,)).fetchone()
     if prev==(m,z,PREVIEW_VERSION):continue
     try: result=thumbnail(p,CACHE)
     except Exception: result=None
     c.execute('INSERT OR REPLACE INTO previews(path,modified,size,image,renderer_version) VALUES(?,?,?,?,?)',(p,m,z,str(result) if result else '',PREVIEW_VERSION)); c.commit()
     self.q.put(('progress',f'Generating previews: {Path(p).name}'))
   c.commit(); self.q.put(('done',f'{n:,} files processed · {errors} errors',dup))
  except Exception as e: self.q.put(('done',str(e),False))
  finally:c.close()
 def poll(self):
  try:
   while True:
    x=self.q.get_nowait(); self.status.set(x[1]);
    if x[0]=='indexed': self.refresh()
    if x[0]=='done':
     self.busy=False; self.category('Duplicates') if x[2] else self.refresh()
     if self.rescan_requested:self.rescan_requested=False; self.r.after(250,self.scan)
  except queue.Empty:pass
  self.r.after(150,self.poll)
if __name__=='__main__':
 r=tk.Tk(); App(r); r.mainloop()
