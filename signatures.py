"""Local reusable visual signatures. Images never leave the machine automatically."""
import json,uuid,os
from pathlib import Path
from PIL import Image
from library import DATA_DIR

class SignatureStore:
    def __init__(self,directory=None):
        self.directory=Path(directory or DATA_DIR/'signatures');self.directory.mkdir(parents=True,exist_ok=True)
        self.path=self.directory/'index.json'
        try:self.items=json.loads(self.path.read_text('utf-8'))
        except (OSError,ValueError):self.items=[]
        if not isinstance(self.items,list):self.items=[]
        self.items=[v for v in self.items if isinstance(v,dict) and len(str(v.get('id','')))==32 and all(c in '0123456789abcdef' for c in v['id']) and (self.directory/(v['id']+'.png')).is_file()]
    def write(self):
        temporary=self.path.with_suffix('.tmp');temporary.write_text(json.dumps(self.items,ensure_ascii=False,indent=2),'utf-8');os.replace(temporary,self.path)
    def save(self,name,image):
        image=image.convert('RGBA');box=image.getbbox()
        if not box:raise ValueError('Draw a signature first')
        token=uuid.uuid4().hex;image.crop(box).save(self.directory/(token+'.png'))
        self.items.append({'id':token,'name':name.strip()[:80] or 'Signature'});self.write();return token
    def load(self,token):
        if not any(v['id']==token for v in self.items):raise ValueError('Signature not found')
        with Image.open(self.directory/(token+'.png')) as image:return image.convert('RGBA').copy()
    def remove(self,token):
        if not any(v['id']==token for v in self.items):return
        self.items=[v for v in self.items if v['id']!=token];self.write();(self.directory/(token+'.png')).unlink(missing_ok=True)
