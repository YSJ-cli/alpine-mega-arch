import bpy, json,math,hashlib
from pathlib import Path
r=Path(__file__).parent

def art(mat,kind):
 t=mat.node_tree;ns=t.nodes;ls=t.links
 def node(k,x,y,label=''):
  n=ns.new('ShaderNode'+k);n.location=x,y;n.label=label;return n
 def put(sock,x):
  if hasattr(x,'is_output'):ls.new(x,sock)
  else:sock.default_value=x
 def mix(f,a,b,x,y,label='',mode='MIX'):
  m=node('MixRGB',x,y,label);m.blend_type=mode
  for j,v in enumerate((f,a,b)):put(m.inputs[j],v)
  return m.outputs[0]
 def scale(v,f,x,y):
  n=node('VectorMath',x,y);n.operation='MULTIPLY';put(n.inputs[0],v);n.inputs[1].default_value=f;return n.outputs[0]
 def photo(name,v,x,y,title):
  p=r/f'artist_{name}.webp';img=bpy.data.images.get(p.name) or bpy.data.images.load(str(p),check_existing=True)
  if not img.packed_file:img.pack()
  assert img.packed_file.size==p.stat().st_size and tuple(img.size)==(1024,1024)
  n=node('TexImage',x,y,title);n.image=img;n.projection='BOX';n.projection_blend=.56;n.extension='MIRROR';put(n.inputs[0],v);return n.outputs[0]
 def insert(sock,val,f,x,y,label,mode='MIX'):
  prev=sock.links[0].from_socket;put(sock,mix(f,prev,val,x,y,label,mode))
 def labeled(txt):return next(n for n in ns if n.label.startswith(txt))
 geo=node('NewGeometry',-3500,-3100,'08 / 原图定位');pos=geo.outputs['Position'];noise=node('TexNoise',-3280,-3100,'破除平铺规律');put(noise.inputs['Vector'],pos);noise.inputs['Scale'].default_value=.025;noise.inputs['Detail'].default_value=2.5;noise.inputs['Roughness'].default_value=.48
 if kind!='camp':
  rock=labeled('08 / 远景岩层');v=rock.inputs['Vector'].links[0].from_socket
  x=scale(v,(2.34,1.90,1.55),-2720,-2460);pr=photo('rock',x,-2460,-2390,'来图 01 · 片麻岩大节理');x2=scale(v,(-1.16,1.05,-.81),-2720,-2860);p2=photo('rock',x2,-2460,-2790,'来图 01 · 大尺度岩组');clr=mix(noise.outputs['Fac'],pr,p2,-2040,-2480,'错开岩脉');clr=mix(1.,clr,(.62,.664,.71,1.),-1810,-2480,'适配高山明度','MULTIPLY')
  targets=[l.to_socket for l in rock.outputs[0].links];assert len(targets)>0
  for j,q in enumerate(targets):insert(q,clr,.82,-1540,-2450-j*230,'岩壁原图与实拍细节')
  disp=next(n for n in ns if n.type=='TEX_IMAGE' and 'rock_face_03_disp' in n.image.name and ('岩阶' in n.label or kind=='tower'))
  dest=[l.to_socket for l in disp.outputs[0].links];shade=node('RGBToBW',-1820,-2860);put(shade.inputs[0],pr);ad=node('Math',-1610,-2890);ad.operation='ADD';put(ad.inputs[0],shade.outputs[0]);ad.inputs[1].default_value=.30
  for j,q in enumerate(dest):insert(q,ad.outputs[0],.48,-1390,-2900-j*220,'按原图裂隙增加局部起伏')
  if kind=='flight':
   distant=photo('snow',scale(v,(5.1,4.2,3.1),-2580,-3390),-2290,-3380,'来图 02 · 远坡风蚀雪');insert(labeled('雪线').inputs[2],distant,.45,-1900,-3380,'风蚀露冰','MULTIPLY')
  else:
   distant=photo('snow',scale(v,(4.4,3.85,3.1),-2580,-3390),-2290,-3380,'来图 02 · 远坡风蚀雪');insert(labeled('岩雪分界').inputs[2],distant,.58,-1900,-3380,'风蚀露冰','MULTIPLY')
 cap=labeled('08 / 近景风蚀硬雪');orig=cap.inputs[0].links[0].from_socket
 uv=scale(orig,(.87,.98,1.05) if kind=='camp' else (.85,1.12,1.),-2700,-3940);ice=photo('snow',uv,-2410,-3900,'来图 02 · 雪壳和露冰');alt=photo('snow',scale(orig,(-.37,.52,.48),-2690,-4350),-2410,-4330,'来图 02 · 错层积雪')
 paint=mix(.29,ice,alt,-2070,-3920,'雪唇双尺度');dest=[l.to_socket for l in cap.outputs[0].links];assert dest
 for j,q in enumerate(dest):insert(q,paint,.92,-1820,-3920-225*j,'硬雪底色')
 target=labeled('08 / 照片叠入积雪');target.inputs[0].default_value=.93 if kind=='camp' else .70
 bump=labeled('08 / 细雪粒法线');insert(bump.inputs['Height'],paint,.56,-1570,-4020,'破雪壳起伏');mat['用户来图']='artist_rock.webp + artist_snow.webp' if kind!='camp' else 'artist_snow.webp';assert all(l.is_valid for l in ls)

def verify(mat):
 todo=[n for n in mat.node_tree.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output];seen=set();files=set()
 while todo:
  n=todo.pop()
  if n in seen:continue
  seen.add(n)
  if n.type=='TEX_IMAGE':
   if n.image.name.startswith('artist_'):files.add(n.image.name);assert n.image.packed_file and hashlib.sha256(n.image.packed_file.data).digest()==hashlib.sha256((r/n.image.name).read_bytes()).digest()
  for p in n.inputs:todo.extend([l.from_node for l in p.links])
 assert 'artist_snow.webp' in files;print('LINKED',mat.name,files,flush=True);return len(files)
