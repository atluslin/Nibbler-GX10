"""Verify the eleven safetensors headers against a locally supplied HF weight index."""
import json,struct,sys,hashlib
from pathlib import Path
manifest=json.loads((Path(__file__).resolve().parents[1]/'installer/models.json').read_bytes())
choice=next(c for c in manifest['checkpoints']['choices'] if c['id']=='lelabs')
index=Path(sys.argv[2]).read_bytes()
if hashlib.sha256(index).hexdigest()!='d9a3a102b669ec1be69fb9fd532e4f8dab63a6505240c677ae3a276ab215294c':
    raise ValueError('Wrong model.safetensors.index.json for this release')
mapping={}
for f in choice['files']:
    if not f['name'].endswith('.safetensors'):continue
    with (Path(sys.argv[1])/f['name']).open('rb') as fd:
        size=struct.unpack('<Q',fd.read(8))[0]
        if size>64<<20:raise ValueError('header too large')
        h=json.loads(fd.read(size))
    h.pop('__metadata__',None)
    if max(a['data_offsets'][1] for a in h.values())+8+size!=f['size']:raise ValueError(f['name'])
    if set(h).intersection(mapping):raise ValueError('duplicate tensor')
    mapping.update(dict.fromkeys(h,f['name']))
if mapping!=json.loads(index)['weight_map']:raise ValueError('mismatched mapping')
print('Matched',len(mapping),'tensor names. Payloads not verified by this test.')
