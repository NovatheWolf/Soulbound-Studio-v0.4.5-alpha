from __future__ import annotations
import importlib.util, json, sys, traceback
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk
from .api import StudioAPI

APP='Soulbound Studio'; VERSION='0.4.3-alpha'

class ScrollablePage(ttk.Frame):
    """Notebook page with a vertically scrollable content frame."""
    def __init__(self, master, padding=0):
        super().__init__(master)
        self.canvas = tk.Canvas(self, highlightthickness=0, borderwidth=0)
        self.scrollbar = ttk.Scrollbar(self, orient='vertical', command=self.canvas.yview)
        self.content = ttk.Frame(self.canvas, padding=padding)
        self._window = self.canvas.create_window((0, 0), window=self.content, anchor='nw')
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side='left', fill='both', expand=True)
        self.scrollbar.pack(side='right', fill='y')

        self.content.bind('<Configure>', self._sync_scrollregion)
        self.canvas.bind('<Configure>', self._sync_width)

    def _sync_scrollregion(self, _event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox('all'))

    def _sync_width(self, event):
        self.canvas.itemconfigure(self._window, width=event.width)

    def scroll_event(self, event):
        if getattr(event, 'num', None) == 4:
            delta = -1
        elif getattr(event, 'num', None) == 5:
            delta = 1
        else:
            delta = -int(event.delta / 120) if event.delta else 0
        if delta:
            self.canvas.yview_scroll(delta, 'units')


class App(tk.Tk):
    def __init__(self, root_dir: Path):
        super().__init__(); self.root_dir=root_dir
        self.title(f'{APP} v{VERSION}'); self.geometry('940x760'); self.minsize(820,650)
        self.status=tk.StringVar(value='Loading plugins…'); self.plugins=[]
        self._build_shell()
        self.bind_all('<MouseWheel>', self._route_mousewheel, add='+')
        self.bind_all('<Button-4>', self._route_mousewheel, add='+')
        self.bind_all('<Button-5>', self._route_mousewheel, add='+')
        self.api=StudioAPI(root_dir,self.append_log); self._load_plugins(); self.refresh_home()
    def _build_shell(self):
        outer=ttk.Frame(self,padding=12); outer.pack(fill='both',expand=True)
        ttk.Label(outer,text=APP,font=('Segoe UI',22,'bold')).pack(anchor='w')
        ttk.Label(outer,text='An open-source, plugin-based toolkit for your own copy of Soulbound.').pack(anchor='w',pady=(0,10))
        self.tabs=ttk.Notebook(outer); self.tabs.pack(fill='both',expand=True)
        self.home_page=ScrollablePage(self.tabs,padding=16); self.home=self.home_page.content; self.tabs.add(self.home_page,text='Home')
        self.plugins_page=ScrollablePage(self.tabs,padding=16); self.plugins_tab=self.plugins_page.content; self.tabs.add(self.plugins_page,text='Installed Plugins')
        self.news_page=ScrollablePage(self.tabs,padding=16); self.news=self.news_page.content; self.tabs.add(self.news_page,text="What's New")
        self.about_page=ScrollablePage(self.tabs,padding=16); self.about=self.about_page.content; self.tabs.add(self.about_page,text='About')
        ttk.Label(self.home,text='Studio status',font=('Segoe UI',16,'bold')).pack(anchor='w')
        ttk.Label(self.home,textvariable=self.status,wraplength=820).pack(anchor='w',pady=(8,16))
        self.home_plugins=ttk.LabelFrame(self.home,text='Loaded features',padding=12); self.home_plugins.pack(fill='x')
        ttk.Button(self.home,text='Refresh',command=self.refresh_home).pack(anchor='w',pady=14)
        self.plugin_list=tk.Text(self.plugins_tab,state='disabled',wrap='word'); self.plugin_list.pack(fill='both',expand=True)
        self.news_text=tk.Text(self.news,state='disabled',wrap='word'); self.news_text.pack(fill='both',expand=True)
        self.about_text=tk.Text(self.about,state='disabled',wrap='word'); self.about_text.pack(fill='both',expand=True)
        log_frame=ttk.LabelFrame(outer,text='Activity log',padding=6); log_frame.pack(fill='x',pady=(10,0))
        self.logbox=tk.Text(log_frame,height=8,state='disabled',font=('Consolas',9),wrap='word'); self.logbox.pack(fill='x')
    def _route_mousewheel(self, event):
        widget = self.winfo_containing(event.x_root, event.y_root)
        if widget is None or isinstance(widget, (tk.Text, tk.Listbox, ttk.Treeview)):
            return
        current = widget
        while current is not None:
            if isinstance(current, ScrollablePage):
                current.scroll_event(event)
                return 'break'
            current = getattr(current, 'master', None)

    def append_log(self,text):
        def apply():
            self.logbox.configure(state='normal'); self.logbox.insert('end',str(text)+'\n'); self.logbox.see('end'); self.logbox.configure(state='disabled')
        if self._threaded(): self.after(0,apply)
        else: apply()
    def _threaded(self):
        import threading; return threading.current_thread() is not threading.main_thread()
    def _load_plugins(self):
        pdir=self.root_dir/'plugins'
        manifests=[]
        for manifest in sorted(pdir.glob('*/plugin.json')):
            try:
                data=json.loads(manifest.read_text(encoding='utf-8'))
                if int(data.get('studio_api',0))!=StudioAPI.API_VERSION: raise RuntimeError(f"requires Studio API {data.get('studio_api')}")
                module_path=manifest.parent/data.get('entry','plugin.py')
                spec=importlib.util.spec_from_file_location(f"sbstudio_{data['id']}",module_path)
                module=importlib.util.module_from_spec(spec); sys.modules[spec.name]=module; spec.loader.exec_module(module)
                instance=module.Plugin(self.api,manifest.parent,data)
                page=ScrollablePage(self.tabs,padding=14)
                self.tabs.insert(len(self.tabs.tabs())-3,page,text=data['name'])
                instance.build_ui(page.content); self.plugins.append((data,instance,manifest.parent)); manifests.append(data)
                self.append_log(f"Loaded plugin: {data['name']} {data['version']}")
            except Exception as e:
                self.append_log(f'PLUGIN ERROR {manifest.parent.name}: {e}')
                (self.root_dir/'logs'/'latest-plugin-error.txt').write_text(traceback.format_exc(),encoding='utf-8')
        self._render_plugin_docs()
    def _set_text(self,widget,text):
        widget.configure(state='normal'); widget.delete('1.0','end'); widget.insert('1.0',text); widget.configure(state='disabled')
    def _render_plugin_docs(self):
        lines=[]; changes=[f'{APP} v{VERSION}\n\nCore changes\n• Added the versioned Studio Plugin API.\n• Features now load from the plugins folder.\n• Plugin documentation is kept inside each plugin.\n']
        for data,_,folder in self.plugins:
            lines.append(f"{data['name']} {data['version']}\n{data.get('description','')}\nFolder: plugins/{folder.name}\n")
            ch=folder/'CHANGELOG.md'
            if ch.exists(): changes.append(ch.read_text(encoding='utf-8'))
        self._set_text(self.plugin_list,'\n'.join(lines) or 'No plugins loaded.')
        self._set_text(self.news_text,'\n\n'.join(changes))
        self._set_text(self.about_text,
            f"{APP} v{VERSION}\n\nCreated by Nova.\n\nSoulbound is created by Pixel. Studio does not include Soulbound; users provide their own official JAR.\n\n"
            "The core documents the platform. Every plugin contains its own README and CHANGELOG. Official bundled plugins remain in the same repository and release download.\n\nLicensed under the MIT License.")
    def refresh_home(self):
        for w in self.home_plugins.winfo_children(): w.destroy()
        for data,_,_ in self.plugins: ttk.Label(self.home_plugins,text=f"✓ {data['name']} {data['version']}").pack(anchor='w',pady=2)
        jar=self.root_dir/'input'/'soulbound-original.jar'
        try:
            if jar.exists():
                m=self.api.inspect_soulbound(jar); self.status.set(f"Soulbound detected: {m['name']} {m['version']}. {len(self.plugins)} plugin(s) loaded.")
            else: self.status.set(f"No Soulbound JAR imported. Resource-pack plugins remain usable. {len(self.plugins)} plugin(s) loaded.")
        except Exception as e: self.status.set(f'Soulbound input problem: {e}')

def run(root_dir: Path):
    app=App(root_dir); app.mainloop()
