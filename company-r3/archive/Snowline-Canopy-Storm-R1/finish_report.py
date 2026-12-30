"""Complete the interrupted serialization from measured fields alone, preserving the original."""
from pathlib import Path
import json
raw=Path('metrics_03.json').read_text('utf8')
assert raw.rstrip().endswith('"merge":')
r=json.loads(raw+'null}}')
assert r['frames']==360 and r['shot']=='03'
r['tests']['merge']=r['merges']>0 and r['volume_relative_error']<1e-12
v=r['directions'][0]
r['tests']['near_diagonal']=v[2]>.90*v[0]
with Path('results_03.json').open('x',encoding='utf8') as fp:json.dump(r,fp,indent=2,allow_nan=False)
print(r['shot'],r['tests'])
