from __future__ import annotations
import hashlib, json, shutil, zipfile
from datetime import datetime
from pathlib import Path

class StudioAPI:
    API_VERSION = 1
    def __init__(self, root: Path, log_callback):
        self.root = root
        self.log_callback = log_callback
        self.input_dir = root / 'input'
        self.output_dir = root / 'output'
        self.backup_original_dir = root / 'backups' / 'original'
        self.backup_previous_dir = root / 'backups' / 'previous-output'
        self.logs_dir = root / 'logs'
        for p in (self.input_dir,self.output_dir,self.backup_original_dir,self.backup_previous_dir,self.logs_dir): p.mkdir(parents=True, exist_ok=True)
    def log(self, text): self.log_callback(str(text))
    @staticmethod
    def sha256(path: Path) -> str:
        h=hashlib.sha256()
        with path.open('rb') as f:
            for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
        return h.hexdigest()
    def unique_backup(self, path: Path, stem: str) -> Path:
        stamp=datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
        target=self.backup_previous_dir/f'{stem}-{stamp}{path.suffix}'
        n=2
        while target.exists(): target=self.backup_previous_dir/f'{stem}-{stamp}-{n}{path.suffix}'; n+=1
        shutil.copy2(path,target); return target
    def backup_output(self, path: Path):
        if path.exists():
            old=self.unique_backup(path,path.stem); self.log(f'Previous output backed up: {old.name}')
    def inspect_soulbound(self, path: Path) -> dict:
        with zipfile.ZipFile(path) as z:
            if 'fabric.mod.json' not in z.namelist(): raise ValueError('This JAR has no fabric.mod.json.')
            meta=json.loads(z.read('fabric.mod.json').decode('utf-8'))
            if meta.get('id')!='turnbattle': raise ValueError("This is not Soulbound (expected mod id 'turnbattle').")
            return {'name':str(meta.get('name','Soulbound')),'version':str(meta.get('version','unknown'))}
    def import_soulbound(self, source: Path) -> dict:
        meta=self.inspect_soulbound(source)
        target=self.input_dir/'soulbound-original.jar'
        if target.exists():
            try:
                old_meta=self.inspect_soulbound(target); digest=self.sha256(target)[:12]
                old=self.backup_original_dir/f"soulbound-{old_meta['version']}-{digest}.jar"
            except Exception:
                old=self.backup_original_dir/f'previous-input-{datetime.now().strftime("%Y-%m-%d_%H-%M-%S")}.jar'
            if not old.exists(): shutil.copy2(target,old)
        temp=target.with_suffix('.importing.jar'); shutil.copy2(source,temp); self.inspect_soulbound(temp); temp.replace(target)
        digest=self.sha256(target)[:12]; pristine=self.backup_original_dir/f"soulbound-{meta['version']}-{digest}.jar"
        if not pristine.exists(): shutil.copy2(target,pristine)
        self.log(f"Imported {source.name} as input/soulbound-original.jar")
        return meta
