from pathlib import Path
import json,threading,zipfile
import tkinter as tk
from tkinter import filedialog,messagebox,ttk

def entries(path):
 with zipfile.ZipFile(path) as z:
  bad=z.testzip()
  if bad:raise ValueError(f'{path.name} is damaged at {bad}')
  raw={n.replace('\\','/'):z.read(n) for n in z.namelist() if not n.endswith('/') and not n.startswith('__MACOSX/')}
 if 'pack.mcmeta' in raw:return raw
 candidates=[n for n in raw if n.endswith('/pack.mcmeta')]
 if len(candidates)==1:
  prefix=candidates[0][:-len('pack.mcmeta')];return {n[len(prefix):]:d for n,d in raw.items() if n.startswith(prefix)}
 raise ValueError(f'{path.name} has no usable pack.mcmeta.')
def sound_ref(path):
 p=path.split('/')
 if len(p)>=4 and p[0]=='assets' and p[2]=='sounds' and path.lower().endswith('.ogg'):return p[1],'/'.join(p[3:])[:-4]
def rewrite(value,mapping):
 if isinstance(value,dict):
  if isinstance(value.get('name'),str) and value['name'] in mapping:value['name']=mapping[value['name']]
  for v in value.values():rewrite(v,mapping)
 elif isinstance(value,list):
  for v in value:rewrite(v,mapping)
def merge_json(a,b):
 if not isinstance(a,dict) or not isinstance(b,dict):return b
 out=json.loads(json.dumps(a))
 for k,v in b.items():
  if k not in out:out[k]=v;continue
  x=out[k]
  if isinstance(x,dict) and isinstance(v,dict) and isinstance(x.get('sounds'),list) and isinstance(v.get('sounds'),list):
   seen={json.dumps(i,sort_keys=True) for i in x['sounds']}
   for i in v['sounds']:
    sig=json.dumps(i,sort_keys=True)
    if sig not in seen:x['sounds'].append(i);seen.add(sig)
   x['replace']=bool(x.get('replace',False) or v.get('replace',False))
  elif x!=v:out[k]=v
 return out
def merge_into(base,new,index,log):
 mapping={};renamed=0;conflicts=0
 for name,data in list(new.items()):
  if name not in base or base[name]==data or not name.lower().endswith('.ogg'):continue
  ref=sound_ref(name)
  if not ref:continue
  ns,rel=ref;basepath=name[:-4];n=2;cand=f'{basepath}_pack{index}_{n}.ogg'
  while cand in base or cand in new:n+=1;cand=f'{basepath}_pack{index}_{n}.ogg'
  mapping[f'{ns}:{rel}']=f'{ns}:{sound_ref(cand)[1]}';new[cand]=new.pop(name);renamed+=1;log(f'Renamed audio conflict: {name} -> {cand}')
 parsed={}
 for name,data in list(new.items()):
  if name.startswith('assets/') and name.endswith('/sounds.json'):
   obj=json.loads(data.decode('utf-8'));rewrite(obj,mapping);parsed[name]=obj;new[name]=json.dumps(obj,indent=2).encode()
 for name,data in new.items():
  if name=='pack.mcmeta':continue
  if name.startswith('assets/') and name.endswith('/sounds.json') and name in base:
   base[name]=json.dumps(merge_json(json.loads(base[name].decode()),parsed[name]),indent=2).encode()
  elif name not in base or base[name]==data:base[name]=data
  else:
   # Later packs have higher priority for non-audio files.
   base[name]=data;conflicts+=1;log(f'Priority override from pack {index}: {name}')
 return renamed,conflicts
class Plugin:
 def __init__(self,api,folder,meta):self.api=api;self.root=api.root;self.paths=[];self.name=tk.StringVar(value='Soulbound_Merged_Resource_Pack.zip');self.button=None
 def build_ui(self,parent):
  ttk.Label(parent,text='Resource Pack Merger',font=('Segoe UI',16,'bold')).pack(anchor='w');ttk.Label(parent,text='Add any number of ZIP packs. Packs lower in the list have higher priority.').pack(anchor='w',pady=(3,8))
  body=ttk.Frame(parent);body.pack(fill='both',expand=True);self.list=tk.Listbox(body,height=15);self.list.pack(side='left',fill='both',expand=True)
  controls=ttk.Frame(body);controls.pack(side='right',fill='y',padx=(8,0))
  ttk.Button(controls,text='Add ZIPs',command=self.add).pack(fill='x');ttk.Button(controls,text='Remove',command=self.remove).pack(fill='x',pady=3);ttk.Button(controls,text='Move Up',command=lambda:self.move(-1)).pack(fill='x');ttk.Button(controls,text='Move Down',command=lambda:self.move(1)).pack(fill='x',pady=3);ttk.Button(controls,text='Clear',command=self.clear).pack(fill='x')
  out=ttk.Frame(parent);out.pack(fill='x',pady=8);ttk.Label(out,text='Output name').pack(side='left');ttk.Entry(out,textvariable=self.name,width=42).pack(side='left',padx=8)
  self.button=ttk.Button(parent,text='Merge Resource Packs',command=self.start);self.button.pack(anchor='w')
 def refresh(self):self.list.delete(0,'end');[self.list.insert('end',p.name) for p in self.paths]
 def add(self):
  for raw in filedialog.askopenfilenames(filetypes=[('Resource pack ZIP','*.zip')]):
   p=Path(raw)
   if p not in self.paths:self.paths.append(p)
  self.refresh()
 def remove(self):
  for i in reversed(self.list.curselection()):self.paths.pop(i)
  self.refresh()
 def clear(self):self.paths.clear();self.refresh()
 def move(self,d):
  sel=self.list.curselection()
  if not sel:return
  i=sel[0];j=i+d
  if j<0 or j>=len(self.paths):return
  self.paths[i],self.paths[j]=self.paths[j],self.paths[i];self.refresh();self.list.selection_set(j)
 def start(self):
  if len(self.paths)<2:return messagebox.showerror('Not enough packs','Add at least two resource-pack ZIPs.')
  self.button.configure(state='disabled');threading.Thread(target=self.worker,args=(list(self.paths),),daemon=True).start()
 def worker(self,paths):
  try:
   merged=entries(paths[0]);renamed=conflicts=0
   for i,p in enumerate(paths[1:],2):
    r,c=merge_into(merged,entries(p),i,self.api.log);renamed+=r;conflicts+=c
   try:
    meta=json.loads(merged['pack.mcmeta'].decode());meta.setdefault('pack',{})['description']=f'Merged from {len(paths)} resource packs';merged['pack.mcmeta']=json.dumps(meta,indent=2).encode()
   except Exception:pass
   out=self.api.output_dir/Path(self.name.get()).name
   if out.suffix.lower()!='.zip':out=out.with_suffix('.zip')
   self.api.backup_output(out);temp=out.with_suffix('.building.zip')
   with zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED) as z:
    for n,d in sorted(merged.items()):z.writestr(n,d)
   with zipfile.ZipFile(temp) as z:
    bad=z.testzip()
    if bad:raise RuntimeError(f'Output damaged at {bad}')
   temp.replace(out);self.api.log(f'Created {out.relative_to(self.root)} from {len(paths)} packs; renamed {renamed} audio collision(s); applied {conflicts} priority override(s).');self.button.after(0,lambda:messagebox.showinfo('Complete',f'Merged {len(paths)} packs into {out.name}'))
  except Exception as e:self.button.after(0,lambda e=e:messagebox.showerror('Merge failed',str(e)))
  finally:self.button.after(0,lambda:self.button.configure(state='normal'))
