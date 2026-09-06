"""Local UI state and atomic text saves; no LinuxCNC integration."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time


def atomic_write(path, text):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix='.'+path.name+'-',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as stream:
            stream.write(text);stream.flush();os.fsync(stream.fileno())
        if path.exists():os.chmod(name,path.stat().st_mode & 0o777)
        os.replace(name,path)
    finally:
        if os.path.exists(name):os.unlink(name)


class UIStorage:
    def __init__(self,root=None):
        self.root=Path(root or os.environ.get('BROTHER_GUI_STATE_DIR',Path(__file__).parent/'.state'))

    def read(self,name,default=''):
        path=self.root/name
        return path.read_text(encoding='utf-8') if path.exists() else default

    def write(self,name,text):
        atomic_write(self.root/name,text)

    def json_read(self,name,default):
        raw=self.read(name)
        return json.loads(raw) if raw else default

    def json_write(self,name,value):
        self.write(name,json.dumps(value,indent=2)+'\n')

    def clear_recovery(self):
        (self.root/'recovery.json').unlink(missing_ok=True)

    def backup(self,path):
        path=Path(path)
        if not path.exists():return None
        key=hashlib.sha256(str(path.resolve()).encode()).hexdigest()[:12]
        dest=self.root/'backups'/f'{path.name}.{key}.{time.time_ns()}.bak'
        dest.parent.mkdir(parents=True,exist_ok=True)
        # Preserve exact original bytes, including line endings.
        with dest.open('xb') as stream:
            stream.write(path.read_bytes());stream.flush();os.fsync(stream.fileno())
        return dest
