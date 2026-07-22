from pathlib import Path
import json, random, re, shutil, subprocess, sys, threading, zipfile
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

EVENTS = {
    'lightner': ('Lightner Battles', 'mus_battle_lightner'),
    'mob': ('Mob Battles', 'mus_battle_mob'),
    'psi': ('PSI Battles', 'mus_battle_psi'),
}


def safe(name):
    stem = re.sub(r'__w\d+$', '', Path(name).stem.lower())
    stem = re.sub(r'[^a-z0-9_-]+', '_', stem)
    return re.sub(r'_+', '_', stem).strip('_') or 'song'


def filename_weight(name, normal, maximum):
    match = re.search(r'__w(\d+)$', Path(name).stem, re.I)
    return normal if not match else max(1, min(int(match.group(1)), maximum))


class Plugin:
    def __init__(self, api, folder, meta):
        self.api = api
        self.root = api.root
        self.music = self.root / 'music'
        self.weights_file = self.music / 'weights.json'
        self.vars = {}
        self.trees = {}
        self.name = tk.StringVar(value='Soulbound_Random_Battle_Music.zip')
        self.normal = tk.IntVar(value=10)
        self.maximum = tk.IntVar(value=99)
        self.edit_weight = tk.IntVar(value=10)
        self.button = None
        self.weights = self.load_weights()

    def load_weights(self):
        try:
            data = json.loads(self.weights_file.read_text(encoding='utf-8'))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def save_weights(self):
        self.music.mkdir(parents=True, exist_ok=True)
        self.weights_file.write_text(json.dumps(self.weights, indent=2), encoding='utf-8')

    def build_ui(self, parent):
        ttk.Label(parent, text='Battle Music Creator', font=('Segoe UI', 16, 'bold')).pack(anchor='w')
        ttk.Label(parent, text='Import OGG tracks, set each track’s likelihood, preview random selections, and build the pack.').pack(anchor='w', pady=(3, 8))

        preview = ttk.LabelFrame(parent, text='Random preview', padding=7)
        preview.pack(fill='x', pady=(0, 7))
        for key, (label, _) in EVENTS.items():
            ttk.Button(preview, text=f'Play random {label}', command=lambda k=key: self.play_random(k)).pack(side='left', padx=3)
        ttk.Button(preview, text='Play random from Any Section', command=lambda: self.play_random(None)).pack(side='left', padx=8)

        for key, (label, _) in EVENTS.items():
            frame = ttk.LabelFrame(parent, text=label, padding=7)
            frame.pack(fill='both', expand=True, pady=4)
            top = ttk.Frame(frame)
            top.pack(fill='x')
            self.vars[key] = tk.BooleanVar(value=True)
            ttk.Checkbutton(top, text='Include in built pack', variable=self.vars[key]).pack(side='left')
            ttk.Button(top, text='Add OGG Files', command=lambda k=key: self.add(k)).pack(side='right')
            ttk.Button(top, text='Remove Selected', command=lambda k=key: self.remove(k)).pack(side='right', padx=4)
            ttk.Button(top, text='Clear', command=lambda k=key: self.clear(k)).pack(side='right')

            tree = ttk.Treeview(frame, columns=('rank', 'track', 'weight', 'chance'), show='headings', height=5, selectmode='browse')
            tree.heading('rank', text='#')
            tree.heading('track', text='Track')
            tree.heading('weight', text='Weight')
            tree.heading('chance', text='Approx. Chance')
            tree.column('rank', width=45, anchor='center', stretch=False)
            tree.column('track', width=360, anchor='w')
            tree.column('weight', width=80, anchor='center', stretch=False)
            tree.column('chance', width=110, anchor='center', stretch=False)
            tree.pack(fill='both', expand=True, pady=5)
            tree.bind('<<TreeviewSelect>>', lambda _e, k=key: self.on_select(k))
            tree.bind('<Double-1>', lambda _e, k=key: self.play_selected(k))
            self.trees[key] = tree

            edit = ttk.Frame(frame)
            edit.pack(fill='x')
            ttk.Label(edit, text='Selected track weight:').pack(side='left')
            ttk.Spinbox(edit, from_=1, to=10000, textvariable=self.edit_weight, width=8).pack(side='left', padx=5)
            ttk.Button(edit, text='Apply Weight', command=lambda k=key: self.apply_weight(k)).pack(side='left')
            ttk.Button(edit, text='Play Selected', command=lambda k=key: self.play_selected(k)).pack(side='left', padx=5)
            ttk.Label(edit, text='Higher weight = more likely. Weight 20 is twice as likely as weight 10.').pack(side='left', padx=8)

        opts = ttk.LabelFrame(parent, text='Build settings', padding=8)
        opts.pack(fill='x', pady=8)
        ttk.Label(opts, text='Output name').grid(row=0, column=0, sticky='w')
        ttk.Entry(opts, textvariable=self.name, width=40).grid(row=0, column=1, sticky='w')
        ttk.Label(opts, text='Default weight for new files').grid(row=1, column=0, sticky='w')
        ttk.Spinbox(opts, from_=1, to=10000, textvariable=self.normal, width=8).grid(row=1, column=1, sticky='w')
        ttk.Label(opts, text='Maximum build weight').grid(row=2, column=0, sticky='w')
        ttk.Spinbox(opts, from_=1, to=10000, textvariable=self.maximum, width=8).grid(row=2, column=1, sticky='w')
        self.button = ttk.Button(parent, text='Build Resource Pack', command=self.start)
        self.button.pack(anchor='w')
        self.refresh()

    def folder(self, key):
        path = self.music / key
        path.mkdir(parents=True, exist_ok=True)
        return path

    def weight_key(self, key, filename):
        return f'{key}/{filename}'

    def get_weight(self, key, path):
        stored = self.weights.get(self.weight_key(key, path.name))
        if isinstance(stored, int) and stored > 0:
            return stored
        return filename_weight(path.name, self.normal.get(), self.maximum.get())

    def add(self, key):
        files = filedialog.askopenfilenames(filetypes=[('Ogg Vorbis', '*.ogg')])
        destination = self.folder(key)
        for raw in files:
            source = Path(raw)
            target = destination / source.name
            number = 2
            while target.exists() and target.resolve() != source.resolve():
                target = destination / f'{source.stem}_{number}{source.suffix}'
                number += 1
            if target.resolve() != source.resolve():
                shutil.copy2(source, target)
            self.weights[self.weight_key(key, target.name)] = max(1, int(self.normal.get()))
        self.save_weights()
        self.refresh()

    def selected_path(self, key):
        tree = self.trees[key]
        selection = tree.selection()
        if not selection:
            return None
        filename = tree.item(selection[0], 'values')[1]
        path = self.folder(key) / filename
        return path if path.exists() else None

    def on_select(self, key):
        path = self.selected_path(key)
        if path:
            self.edit_weight.set(self.get_weight(key, path))

    def apply_weight(self, key):
        path = self.selected_path(key)
        if not path:
            messagebox.showwarning('No track selected', 'Select a track first.')
            return
        try:
            value = max(1, min(int(self.edit_weight.get()), 10000))
        except Exception:
            messagebox.showerror('Invalid weight', 'Weight must be a whole number of at least 1.')
            return
        self.weights[self.weight_key(key, path.name)] = value
        self.save_weights()
        self.refresh(key)

    def remove(self, key):
        path = self.selected_path(key)
        if path:
            path.unlink(missing_ok=True)
            self.weights.pop(self.weight_key(key, path.name), None)
            self.save_weights()
            self.refresh(key)

    def clear(self, key):
        if messagebox.askyesno('Clear', f'Clear all {EVENTS[key][0]} files?'):
            for path in self.folder(key).glob('*.ogg'):
                path.unlink()
                self.weights.pop(self.weight_key(key, path.name), None)
            self.save_weights()
            self.refresh(key)

    def refresh(self, only=None):
        keys = [only] if only else list(EVENTS)
        for key in keys:
            tree = self.trees.get(key)
            if not tree:
                continue
            for item in tree.get_children():
                tree.delete(item)
            paths = sorted(self.folder(key).glob('*.ogg'))
            weighted = [(path, self.get_weight(key, path)) for path in paths]
            total = sum(value for _, value in weighted)
            ranked = sorted(weighted, key=lambda pair: (-pair[1], pair[0].name.lower()))
            for rank, (path, value) in enumerate(ranked, 1):
                chance = (value / total * 100) if total else 0
                tree.insert('', 'end', values=(rank, path.name, value, f'{chance:.1f}%'))

    def launch_audio(self, path):
        try:
            if sys.platform.startswith('win'):
                import os
                os.startfile(str(path))
            elif sys.platform == 'darwin':
                subprocess.Popen(['open', str(path)])
            else:
                subprocess.Popen(['xdg-open', str(path)])
            self.api.log(f'Previewing {path.name}')
        except Exception as exc:
            messagebox.showerror('Could not play audio', f'Could not open this OGG in your default audio player.\n\n{exc}')

    def play_selected(self, key):
        path = self.selected_path(key)
        if not path:
            messagebox.showwarning('No track selected', 'Select a track first.')
            return
        self.launch_audio(path)

    def play_random(self, key=None):
        choices = []
        keys = [key] if key else list(EVENTS)
        for category in keys:
            for path in self.folder(category).glob('*.ogg'):
                choices.append((path, self.get_weight(category, path)))
        if not choices:
            messagebox.showwarning('No music', 'There are no OGG tracks in that selection.')
            return
        path = random.choices([item[0] for item in choices], weights=[item[1] for item in choices], k=1)[0]
        self.launch_audio(path)

    def start(self):
        self.button.configure(state='disabled')
        threading.Thread(target=self.worker, daemon=True).start()

    def worker(self):
        try:
            output = self.api.output_dir / Path(self.name.get()).name
            if output.suffix.lower() != '.zip':
                output = output.with_suffix('.zip')
            self.api.backup_output(output)
            work = self.root / '_music_build'
            shutil.rmtree(work, ignore_errors=True)
            sounds_folder = work / 'assets/turnbattle/sounds/random_battle'
            sounds_folder.mkdir(parents=True)
            registry, used, count = {}, set(), 0
            maximum = max(1, int(self.maximum.get()))
            for key, (_, event) in EVENTS.items():
                if not self.vars[key].get():
                    continue
                entries = []
                for path in sorted(self.folder(key).glob('*.ogg')):
                    if path.read_bytes()[:4] != b'OggS':
                        self.api.log(f'Skipped invalid OGG: {path.name}')
                        continue
                    base = f'{key}_{safe(path.name)}'
                    candidate, number = base, 2
                    while candidate in used:
                        candidate = f'{base}_{number}'
                        number += 1
                    used.add(candidate)
                    shutil.copy2(path, sounds_folder / f'{candidate}.ogg')
                    value = max(1, min(self.get_weight(key, path), maximum))
                    entries.append({'name': f'turnbattle:random_battle/{candidate}', 'stream': True, 'weight': value})
                    count += 1
                if entries:
                    registry[event] = {'replace': True, 'sounds': entries}
            if not count:
                raise RuntimeError('No valid OGG files were found.')
            (work / 'pack.mcmeta').write_text(json.dumps({'pack': {'pack_format': 15, 'description': 'Random custom battle music for Soulbound'}}, indent=2), encoding='utf-8')
            (work / 'assets/turnbattle/sounds.json').write_text(json.dumps(registry, indent=2), encoding='utf-8')
            with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as archive:
                for path in work.rglob('*'):
                    if path.is_file():
                        archive.write(path, path.relative_to(work).as_posix())
            shutil.rmtree(work, ignore_errors=True)
            self.api.log(f'Created {output.relative_to(self.root)} with {count} song(s).')
            self.button.after(0, lambda: messagebox.showinfo('Complete', f'Created {output.name}'))
        except Exception as exc:
            self.button.after(0, lambda exc=exc: messagebox.showerror('Build failed', str(exc)))
        finally:
            self.button.after(0, lambda: self.button.configure(state='normal'))
