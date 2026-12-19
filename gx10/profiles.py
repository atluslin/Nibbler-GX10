"""Single source of truth for GX10 checkpoint manifests and verified file stamps."""
import hashlib,json,os,tempfile
from pathlib import Path
MANIFEST=Path(__file__).resolve().parents[1]/'installer/models.json'
IDS=('nvidia','lelabs')
def profile():
    v=os.getenv('GX10_CHECKPOINT','nvidia')
    if v not in IDS: raise ValueError('GX10_CHECKPOINT 必须是 nvidia 或 lelabs')
    return v
def entries(tokenizer_only=False,which=None):
    which=which or profile()
    if which not in IDS: raise ValueError('未知模型版本')
    m=json.loads(MANIFEST.read_bytes())
    chosen=next(c['files'] for c in m['checkpoints']['choices'] if c['id']==which)
    chosen+=[f for f in m['files'] if f['dir'] in ('dflash2','w4')]
    return {Path(f['dir'])/f['name']:f for f in chosen if not tokenizer_only or f['name'] in ('tiktoken.model','tokenizer_config.json')}
def stamp(root,which):
    h=hashlib.sha256()
    for rel,m in entries(which=which).items():
        st=(root/rel).stat()
        if st.st_size!=m['size']: raise ValueError('文件大小不符 '+str(rel))
        h.update(repr((str(rel),m['sha256'],st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)).encode())
    return h.hexdigest()
def marker(root,which):
    state=Path(os.environ.get('XDG_STATE_HOME') or Path.home()/'.local/state')/'nibbler-gx10'
    return state/('verified-'+which+'-'+hashlib.sha256(str(root.resolve()).encode()).hexdigest()[:16])
def verified(root,which):
    try: return marker(root,which).read_text()==stamp(root,which)
    except (OSError,ValueError): return False
def record(root,which):
    path=marker(root,which)
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,mode='w',delete=False) as f:f.write(stamp(root,which))
    os.replace(f.name,path)
