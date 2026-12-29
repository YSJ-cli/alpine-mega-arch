from test import *
import json,hashlib
info=json.loads((r/'rock.json').read_text())
def g(t):
 d=info[t]['2k']['jpg'];fname=d['url'].split('/')[-1];path=r/fname
 if t=='Diffuse' and (r/'rocktest.jpg').exists() and not path.exists():(r/'rocktest.jpg').rename(path)
 get((fname,d['url']));print(t,hashlib.md5(path.read_bytes()).hexdigest()==d['md5'],flush=True)
with fut.ThreadPoolExecutor(5) as ex:list(ex.map(g,['Diffuse','Displacement','Rough','AO']))
