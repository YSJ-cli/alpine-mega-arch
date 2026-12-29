import concurrent.futures as fut,subprocess as sp,math,pathlib
r=pathlib.Path(__file__).parent
def lv(lat,lon):
 a=(lat*3600-169028.66)/10000;b=(lon*3600-26782.5)/10000
 return (2600072.37+211455.93*b-10938.51*b*a-.36*b*a*a-44.54*b*b*b,1200147.07+308807.95*a+3745.25*b*b+76.63*a*a-194.56*b*b*a+119.79*a*a*a)
base='https://data.geo.admin.ch/'
def asset(yr,x=2642,y=1158,res='2',ty='swissalti3d',ff='_5728'):
 i=f'{ty}_{yr}_{x}-{y}';return base+f'ch.swisstopo.{ty}/{i}/{i}_{res}_2056{ff}.tif'
def get(kv):
 key,url=kv;dst=r/key
 if dst.exists() and dst.stat().st_size>2048:return
 res=sp.run(['curl.exe','-L','-sS','--connect-timeout','7','--max-time','22','-w','%{http_code} %{size_download}','-o',str(dst),url],capture_output=True);print(key,res.stdout,res.stderr[:100],flush=True)
 if res.stdout.startswith(b'200'): (r/(key+'.url')).write_text(url)
 elif dst.exists():dst.unlink()
if __name__=='__main__':
 print(lv(46.5775,8.0053),lv(46.5763,8.0042),lv(46.5856,7.996),flush=True)
 urls={'test1.json':base+'api/stac/v0.9/collections/ch.swisstopo.swissalti3d/items?bbox=7.99,46.575,8.02,46.59&limit=30','test2.json':base+'api/stac/v0.9/collections/ch.swisstopo.swissimage-dop10/items?bbox=7.99,46.575,8.02,46.59&limit=30','example.png':'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/12/2134/1465.png','test3.json':base+'api/stac/v0.9/collections/ch.swisstopo.swissalti3d/items/swissalti3d_2022_2642-1158','geo.xml':'https://wmts.geo.admin.ch/1.0.0/WMTSCapabilities.xml','photo.jpeg':'https://wmts.geo.admin.ch/1.0.0/ch.swisstopo.swissimage/default/current/2056/24/1231/1180.jpeg'}
 for y in (2024,2023,2022,2021,2020,2025):urls[str(y)+'.tif']=asset(y)
 with fut.ThreadPoolExecutor(8) as ex:list(ex.map(get,urls.items()))
