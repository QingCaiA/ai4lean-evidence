"""Only fixed keys from the public plan may enter runner arguments."""
import json,os,re
from pathlib import Path
plan=json.loads(Path(__file__).with_name('plan.json').read_bytes())
keys=set(os.environ.get('ONLY','').split())
matrix=[]
seen=set()
for name,group in plan['groups'].items():
    if not name.startswith(os.environ['PRIORITY']):
        continue
    cases=[k for k in group['projects'] if not keys or k in keys]
    if not cases: continue
    for k in cases:
        if not re.fullmatch('[a-zA-Z0-9-]+',k) or k in seen or plan['projects'][k]['tier']!=name[0]:
            raise ValueError(k)
        seen.add(k)
    matrix.append(dict(group=name,version=group['version'],cases=' '.join(cases)))
if not matrix or (keys and keys!=seen):
    raise ValueError('invalid batch')
print('matrix='+json.dumps(dict(include=matrix),separators=(',',':')))
