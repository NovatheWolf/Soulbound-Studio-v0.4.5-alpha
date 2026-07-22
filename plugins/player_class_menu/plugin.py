from pathlib import Path
import re
import shutil
import subprocess
import threading
import zipfile
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

PLAYER_CLASSES = [
    ('PSI_USER', 'PSI User', True),
    ('LIGHTNER', 'Lightner', True),
    ('SOUL_MAGE', 'Soul Mage', True),
]

RECRUIT_CLASSES = [
    ('PSI_USER', 'PSI User', True),
    ('LIGHTNER', 'Lightner', True),
    ('HUMAN_MAGE', 'Human Mage', True),
    ('SOUL_MAGE', 'Soul Mage', True),
    ('ORI', 'Ori', True),
    ('MONSTER', 'Monster / Monster Cluster', True),
]

PLAYER_TARGET = 'com/pixelcite/turnbattle/ClassSelectScreen.class'
CHARACTER_CREATION_TARGET = 'com/pixelcite/turnbattle/CharacterCreationScreen.class'
SERVER_TARGET = 'com/pixelcite/turnbattle/TurnBattleMod.class'
PLAYER_ENUM = 'com/pixelcite/turnbattle/PlayerClass.class'
RECRUIT_TARGET = 'com/pixelcite/turnbattle/VesselCreatorScreen.class'


class Plugin:
    def __init__(self, api, folder, meta):
        self.api = api
        self.root = api.root
        self.player_vars = {}
        self.recruit_vars = {}
        self.button = None

    def build_ui(self, parent):
        ttk.Label(parent, text='Player & Recruit Creation', font=('Segoe UI', 16, 'bold')).pack(anchor='w')
        ttk.Label(
            parent,
            text='Control the original player Attunement menu and the custom recruit creator. Ori remains available for recruits only. The custom class builder is not included.',
            wraplength=820,
        ).pack(anchor='w', pady=(3, 10))

        top = ttk.Frame(parent)
        top.pack(fill='x')
        ttk.Button(top, text='Import Soulbound JAR', command=self.import_jar).pack(side='left')
        ttk.Button(top, text='Open input folder', command=lambda: self.open_folder(self.api.input_dir)).pack(side='left', padx=6)
        ttk.Button(top, text='Open output folder', command=lambda: self.open_folder(self.api.output_dir)).pack(side='left')

        player_box = ttk.LabelFrame(parent, text='Player / Vessel creation menu', padding=12)
        player_box.pack(fill='x', pady=(12, 6))
        ttk.Label(player_box, text='Choose the original Attunements shown during player character creation. Ori is not available as a player class.').grid(
            row=0, column=0, columnspan=4, sticky='w', pady=(0, 8)
        )
        for index, (key, label, default) in enumerate(PLAYER_CLASSES):
            self.player_vars[key] = tk.BooleanVar(value=default)
            ttk.Checkbutton(player_box, text=label, variable=self.player_vars[key]).grid(
                row=1, column=index, sticky='w', padx=(0, 45), pady=4
            )
        player_actions = ttk.Frame(player_box)
        player_actions.grid(row=2, column=0, columnspan=4, sticky='w', pady=(8, 0))
        ttk.Button(player_actions, text='Enable all', command=lambda: self.set_group(self.player_vars, True)).pack(side='left')
        ttk.Button(player_actions, text='Restore original three', command=self.original_players).pack(side='left', padx=6)
        ttk.Button(player_actions, text='Clear', command=lambda: self.set_group(self.player_vars, False)).pack(side='left')

        recruit_box = ttk.LabelFrame(parent, text='Custom recruit creation menu', padding=12)
        recruit_box.pack(fill='x', pady=6)
        ttk.Label(
            recruit_box,
            text='Choose every built-in class available to custom recruits. Monster / Monster Cluster support is restored here.',
            wraplength=790,
        ).grid(row=0, column=0, columnspan=2, sticky='w', pady=(0, 8))
        for index, (key, label, default) in enumerate(RECRUIT_CLASSES):
            self.recruit_vars[key] = tk.BooleanVar(value=default)
            ttk.Checkbutton(recruit_box, text=label, variable=self.recruit_vars[key]).grid(
                row=1 + index // 2, column=index % 2, sticky='w', padx=(0, 100), pady=4
            )
        recruit_actions = ttk.Frame(recruit_box)
        recruit_actions.grid(row=4, column=0, columnspan=2, sticky='w', pady=(8, 0))
        ttk.Button(recruit_actions, text='Enable all recruit classes', command=lambda: self.set_group(self.recruit_vars, True)).pack(side='left')
        ttk.Button(recruit_actions, text='Original defaults', command=self.original_recruits).pack(side='left', padx=6)
        ttk.Button(recruit_actions, text='Clear', command=lambda: self.set_group(self.recruit_vars, False)).pack(side='left')

        info = ttk.LabelFrame(parent, text='Included patches', padding=12)
        info.pack(fill='x', pady=6)
        ttk.Label(
            info,
            text='The build patches CharacterCreationScreen, the server-side character mapping, ClassSelectScreen, and VesselCreatorScreen, then verifies every required class remains in the generated JAR.',
            wraplength=800,
        ).pack(anchor='w')

        self.button = ttk.Button(parent, text='Create patched Soulbound JAR', command=self.start)
        self.button.pack(anchor='w', pady=(12, 8))
        ttk.Label(
            parent,
            text='Install output/soulbound-patched.jar instead of the original JAR—never beside it. The imported original and previous output are backed up automatically.',
            wraplength=820,
        ).pack(anchor='w')

    def set_group(self, group, value):
        for var in group.values():
            var.set(value)

    def original_players(self):
        self.set_group(self.player_vars, True)

    def original_recruits(self):
        defaults = {'PSI_USER', 'LIGHTNER', 'SOUL_MAGE'}
        for key, _, _ in RECRUIT_CLASSES:
            self.recruit_vars[key].set(key in defaults)

    def open_folder(self, path):
        import os
        import sys
        path.mkdir(parents=True, exist_ok=True)
        if sys.platform.startswith('win'):
            os.startfile(path)
        elif sys.platform == 'darwin':
            subprocess.Popen(['open', str(path)])
        else:
            subprocess.Popen(['xdg-open', str(path)])

    def import_jar(self):
        raw = filedialog.askopenfilename(filetypes=[('Java archives', '*.jar')])
        if not raw:
            return
        try:
            meta = self.api.import_soulbound(Path(raw))
            messagebox.showinfo('Imported', f"Imported {meta['name']} {meta['version']} as soulbound-original.jar")
        except Exception as exc:
            messagebox.showerror('Import failed', str(exc))

    def java_command(self):
        java = shutil.which('java')
        if not java:
            raise RuntimeError('Java was not found. Install Java 21 and make sure java is available in PATH.')
        check = subprocess.run([java, '-version'], capture_output=True, text=True)
        version_text = (check.stderr or check.stdout).strip()
        first = version_text.splitlines()[0] if version_text else ''
        match = re.search(r'version "(\d+)', first)
        if not match or int(match.group(1)) < 21:
            raise RuntimeError(f'Java 21 or newer is required. Detected: {first or "unknown Java version"}')
        return java

    def start(self):
        players = [key for key, _, _ in PLAYER_CLASSES if self.player_vars[key].get()]
        recruits = [key for key, _, _ in RECRUIT_CLASSES if self.recruit_vars[key].get()]
        if not players:
            messagebox.showerror('No player classes', 'At least one player/vessel class must remain enabled.')
            return
        if not recruits:
            messagebox.showerror('No recruit classes', 'At least one recruit class must remain enabled.')
            return
        self.button.configure(state='disabled')
        threading.Thread(target=self.worker, args=(players, recruits), daemon=True).start()

    def run_engine(self, java, engine, input_jar, output_jar, selected, fallback):
        command = [
            java,
            '--add-exports', 'java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED',
            '--add-exports', 'java.base/jdk.internal.org.objectweb.asm.tree=ALL-UNNAMED',
            '-cp', str(self.root / 'engine'),
            engine, str(input_jar), str(output_jar), *selected,
        ]
        result = subprocess.run(command, capture_output=True, text=True)
        if result.returncode:
            raise RuntimeError(result.stderr.strip() or result.stdout.strip() or fallback)

    def worker(self, players, recruits):
        temp_player = None
        temp_final = None
        try:
            original = self.api.input_dir / 'soulbound-original.jar'
            if not original.exists():
                raise FileNotFoundError('Import your Soulbound JAR first.')
            meta = self.api.inspect_soulbound(original)
            with zipfile.ZipFile(original) as jar:
                names = set(jar.namelist())
                if any(target not in names for target in (PLAYER_TARGET, CHARACTER_CREATION_TARGET, SERVER_TARGET, PLAYER_ENUM)):
                    raise ValueError('This Soulbound version does not contain the expected player Attunement and class-selection code.')
                if RECRUIT_TARGET not in names:
                    raise ValueError('This Soulbound version does not contain the expected custom recruit creator screen.')

            output = self.api.output_dir / 'soulbound-patched.jar'
            self.api.backup_output(output)
            temp_player = self.api.output_dir / '.player-menu.building.jar'
            temp_final = self.api.output_dir / '.recruit-menu.building.jar'
            temp_player.unlink(missing_ok=True)
            temp_final.unlink(missing_ok=True)

            java = self.java_command()
            self.run_engine(java, 'PatchPlayerClasses', original, temp_player, players, 'Player class patch failed.')
            self.run_engine(java, 'PatchVesselClasses', temp_player, temp_final, recruits, 'Recruit class patch failed.')

            with zipfile.ZipFile(temp_final) as jar:
                bad = jar.testzip()
                if bad:
                    raise RuntimeError(f'Output verification failed at {bad}')
                names = set(jar.namelist())
                required = (PLAYER_TARGET, CHARACTER_CREATION_TARGET, SERVER_TARGET, RECRUIT_TARGET)
                if any(target not in names for target in required):
                    raise RuntimeError('Output verification failed: a required player, server, or recruit class is missing.')

            temp_final.replace(output)
            temp_player.unlink(missing_ok=True)
            self.api.log('Player Attunements enabled: ' + ', '.join(players))
            self.api.log('Recruit creator classes enabled: ' + ', '.join(recruits))
            self.button.after(0, lambda: messagebox.showinfo(
                'Complete',
                f"Patched Soulbound {meta['version']} created as output/soulbound-patched.jar. "
                f"Player Attunements: {', '.join(players)}. Recruit classes: {', '.join(recruits)}.",
            ))
        except Exception as exc:
            self.button.after(0, lambda exc=exc: messagebox.showerror('Patch failed', str(exc)))
        finally:
            if temp_player:
                temp_player.unlink(missing_ok=True)
            if temp_final:
                temp_final.unlink(missing_ok=True)
            self.button.after(0, lambda: self.button.configure(state='normal'))
