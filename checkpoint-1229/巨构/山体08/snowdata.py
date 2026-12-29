import concurrent.futures,subprocess as sp,json,hashlib,sys
from pathlib import Path
r=Path(__file__).parent
url='https://api.polyhaven.com/'
def fetch(f,u):
 d=r/f
 if not d.exists():sp.run(['curl.exe','-f','-sS','-L','--max-time','26','--retry','1',u,'-o',str(d)],check=True)
 return d
if len(sys.argv)<2:
 js=json.loads(fetch('list.json',url+'assets?t=textures').read_text('utf8'))
 for n,k in js.items():
  if 'snow' in n:print(n,k['dimensions'],k.get('description','')[:135],k['authors'])
else:
 n=sys.argv[1];j=json.loads(fetch(n+'.json',url+'files/'+n).read_text('utf8'));print(n,list(j))
 def f(key):
  if key not in j:return
  a=j[key]['2k']['jpg'];d=fetch(a['url'].split('/')[-1],a['url']);assert hashlib.md5(d.read_bytes()).hexdigest()==a['md5'];print(key,d.name,d.stat().st_size,flush=True)
 with concurrent.futures.ThreadPoolExecutor(4) as ex:list(ex.map(f,('Diffuse','Displacement','Rough','AO')))
