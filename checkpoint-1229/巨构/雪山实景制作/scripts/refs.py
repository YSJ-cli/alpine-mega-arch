from pathlib import Path
import subprocess,concurrent.futures,io
from bs4 import BeautifulSoup
from PIL import Image,ImageOps
out=Path(__file__).resolve().parents[1]/'参考'
urls=["https://commons.wikimedia.org/wiki/File:Eiger_Nordwand.jpg","https://commons.wikimedia.org/wiki/File:Eiger_-_Northface.jpg","https://commons.wikimedia.org/wiki/File:Himalayas,_Ama_Dablam,_Nepal.jpg","https://commons.wikimedia.org/wiki/File:McKinelyWestbuttress.jpg","https://commons.wikimedia.org/wiki/File:Mtcook1600x1200.jpg","https://commons.wikimedia.org/wiki/File:Los_Glaciares_-_Fitz_Roy_006.jpg"]+['https://www.slf.ch/en/snow/snowpack/distribution-of-precipitation/','https://avysavvy.avalanche.ca/en-ca/slope-aspect','https://avysavvy.avalanche.ca/en-ca/cornices']
def fetch(url):
 return subprocess.check_output(['curl.exe','-x','http://127.0.0.1:7897','--max-time','35','--retry','1','-sSfL',url])
def get(i):
 try:
  b=fetch(urls[i]);s=BeautifulSoup(b,'html.parser')
  print(i+1,s.title.get_text(),flush=True)
  if i>=6:
   print(' '.join(p.get_text(strip=True)for p in s.select('p'))[:1300],flush=True);return
  a=s.select_one('.fullImageLink a'); img=s.select_one('.fullImageLink img')
  u=a['href'];print(i+1,u,flush=True)
  try:data=fetch(u)
  except:data=fetch(img['src'])
  pic=ImageOps.exif_transpose(Image.open(io.BytesIO(data)));print(i+1,pic.size,flush=True)
  pic.thumbnail((1080,850));pic.convert('RGB').save(out/f'{i+1}.jpg',quality=93)
  (out/f'{i+1}.txt').write_text(urls[i]+'\n'+u+'\n'+s.get_text(' ',strip=True)[:3800],encoding='utf8')
 except Exception as e:print(i+1,e,flush=True)
with concurrent.futures.ThreadPoolExecutor(5)as pool:list(pool.map(get,range(9)))
