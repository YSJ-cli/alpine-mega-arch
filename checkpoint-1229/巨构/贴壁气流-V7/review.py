"""Optically integrate the same density function and packed 3D texture as Cycles."""
from model import *
import os,sys,subprocess,time
import numpy as np,moderngl as gl,OpenEXR
from PIL import Image
W,H=1600,900
scale=int(os.environ.get('STEPPIX',1))
w,h=W//scale,H//scale
vs="""#version 330
in vec4 rect;in vec4 eye_len;in vec4 rot_rad;in vec4 bounds;in vec4 look;in vec4 seed_size;in vec4 tuning;
flat out vec4 origin,axes,box,style,randoms,tune;
void main() {
 vec2 q=vec2(gl_VertexID&1,(gl_VertexID>>1)&1);
 gl_Position=vec4(mix(rect.xy,rect.zw,q),0.,1.);
 origin=eye_len; axes=rot_rad; box=bounds; style=look; randoms=seed_size;tune=tuning;
}"""
fs="""#version 330
flat in vec4 origin,axes,box,style,randoms,tune;
uniform sampler3D eddies;
uniform sampler2D path;
uniform sampler2D depthTex;
uniform mat3 rayBasis;
uniform vec2 res;
uniform float t,advect,ds,spacing;
out float optical;
vec3 field(vec3 uv){return textureLod(eddies,uv,0.).rgb*2.-1.;}
void main(){
 vec2 screen=gl_FragCoord.xy/res;
 vec3 eyeDir=rayBasis*vec3(screen*2.-1.,1.);
 vec3 ray=normalize(eyeDir);
 vec3 r=vec3(dot(ray.xy,axes.xy),dot(ray.xy,vec2(-axes.y,axes.x)),ray.z);
 vec3 a=(vec3(0.,box.xy)-origin.xyz)/r;
 vec3 b=(vec3(origin.w,box.zw)-origin.xyz)/r;
 vec3 front=min(a,b),back=max(a,b);
 float lo=max(max(front.x,front.y),max(front.z,0.));
 float z=textureLod(depthTex,screen,0.).r*length(eyeDir);
 float hi=min(min(back.x,back.y),min(back.z,z));
 if(hi<=lo)discard;
 float rand=fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));
 float val=0.;
 int count=int(ceil((hi-lo)/min(spacing,style.w*1.55)));
 float stepLen=(hi-lo)/float(count);
 vec3 dir=r*stepLen;
 vec3 start=origin.xyz+r*(lo+stepLen*rand);
 for(int j=0;j<count;j++){
  vec3 p=start+float(j)*dir;
  float x=p.x/origin.w;
  vec3 track=textureLod(path,vec2((x*511.+.5)/512.,style.x),0.).rgb;
  vec2 yz=p.yz-track.yz;
  vec2 rad=axes.zw*(vec2(6.4,4.5)+smoothstep(0.,100.*style.w,p.x)*vec2(11.2,8.7));
  vec2 plane=yz/rad;
  if(dot(plane,plane)>5.5225) continue;
  vec3 u=vec3((track.x-advect*style.y)*randoms.w/508.,
             yz.x/(149.*style.w*tune.w)+t*.019,yz.y/(118.*style.w*tune.w)-t*.023)+randoms.xyz;
  vec3 n=field(u);
  vec3 m=field(u*vec3(2.0731,1.82,1.89)+n.gbr*.038+vec3(t*.017,0.,t*.008));
  vec3 h=field(u*vec3(5.157,4.25,4.67)+m.brg*.024+vec3(0.,-t*.047,t*.026));
  vec2 offset=n.gb*1.02+m.gb*.53+h.gb*.14;
  float edgelimit=1.-smoothstep(1.68,2.35,length(plane));
  float body=smoothstep(0.,1.20,1.15-length(plane-offset)+.18*n.r+.16*m.g+.102*h.g);
  float grain=.075+1.32*smoothstep(-.24,.72,n.r*.84+m.r*.58+h.r*.345);
  float tail=smoothstep(0.,11.*style.w,p.x-tune.z)*(1.-smoothstep(.39,1.,x));
  val+=edgelimit*body*grain*tail*mix(tune.x,tune.y,smoothstep(.04,.74,x));
 }
 optical=val*stepLen*ds*style.z;
}"""
postvs="""#version 330
out vec2 uv;
void main(){uv=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(uv*2.-1.,0.,1.);}
"""
postfs="""#version 330
uniform sampler2D optical;uniform sampler2D base;uniform sampler2D depthTex;uniform sampler3D agx;
uniform float air;uniform vec3 ice;uniform float exposure;
in vec2 uv;out vec4 result;
void main(){
 vec3 col=texture(base,uv).rgb;
 float z=texture(depthTex,uv).r;
 float tr=exp(-texture(optical,uv).r*exposure);
 vec3 haze=vec3(.225,.327,.452);
 float ext=.57*max(0.,z-air*.8)/max(200.,air);
 col=mix(col,haze,.65*(1.-exp(-ext)));
 vec3 radiance=mix(ice,col,tr);
 vec3 mapped=texture(agx,(pow(clamp(radiance/6.,0.,1.),vec3(1./3.))*63.+.5)/64.).rgb;
 result=vec4(mapped,1.);
}"""
ctx=gl.create_standalone_context()
program=ctx.program(vertex_shader=vs,fragment_shader=fs)
post=ctx.program(vertex_shader=postvs,fragment_shader=postfs)
buf=ctx.buffer(reserve=112*len(items))
vao=ctx.vertex_array(program,[(buf,'4f 4f 4f 4f 4f 4f 4f /i','rect','eye_len','rot_rad','bounds','look','seed_size','tuning')])
flat=ctx.vertex_array(post,[])
def tex(img,i,nm,who,linear=True):
 img.filter=(gl.LINEAR,gl.LINEAR) if linear else (gl.NEAREST,gl.NEAREST)
 img.use(i)
 for sh in who:sh[nm].value=i
 return img
lut=tex(ctx.texture3d((64,64,64),3,Image.open(V/'lut.png').convert('RGB').transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes()),3,'agx',[post])
ztex=tex(ctx.texture((W,H),1,dtype='f4'),2,'depthTex',[program,post],False)
plate=tex(ctx.texture((W,H),4,dtype='f4'),1,'base',[post],False)
look=tex(ctx.texture((512,len(items)),3,np.load(P/'routes.npy').tobytes(),dtype='f4'),4,'path',[program])
noise=tex(ctx.texture3d((128,128,128),3,np.load(P/'noise.npy').tobytes()),5,'eddies',[program])
acc=tex(ctx.texture((w,h),1,dtype='f4'),0,'optical',[post])
acc.repeat_x=False;acc.repeat_y=False
mask=ctx.framebuffer(color_attachments=[acc])
final=ctx.simple_framebuffer((W,H),components=4)
post['ice'].value=ice;post['exposure'].value=1.
program['res'].value=(w,h)
program['spacing'].value=float(os.environ.get('STEP','1.45'))
def camera(k,choose=lambda e:True):
 global count
 data=shot(k)
 program['spacing'].value=float(os.environ.get('STEP','1.45' if k in ('water','valley') else '1.27'))
 mat=np.array(data['matrix']);eye=mat[:3,3]
 sx=data['lens']*2/36.
 basis=mat[:3,:3]@np.diag([1/sx,H/W/sx,-1])
 program['rayBasis'].write(basis.T.copy().astype('f').tobytes())
 proj=np.linalg.inv(basis)
 f=OpenEXR.File(str(platepath(k)/(k+'.exr')))
 arr=f.parts[0].channels['ViewLayer.Combined'].pixels
 z=f.parts[1].channels['ViewLayer.Depth.Z'].pixels
 plate.write(arr[::-1].copy().tobytes());ztex.write(z[::-1].copy().tobytes())
 post['air'].value=np.linalg.norm(eye-data['aim'])
 instances=[]
 for e in items:
  if not choose(e):continue
  D=np.array(e['axis']);L=e['L'];O=np.array(e['origin'])
  loc=np.stack([D,[-D[1],D[0],0],[0,0,1]])
  r=loc@(eye-O)
  corners=np.array([[x,y,z]for x in (0,L)for y in (e['lo'][0],e['hi'][0]) for z in (e['lo'][1],e['hi'][1])])
  v=(corners-r)@loc@proj.T
  if v[:,2].max()<=0:continue
  p=v[:,:2]/v[:,2:3]
  lo=np.maximum(-1.,p.min(0));hi=np.minimum(1.,p.max(0))
  if v[:,2].min()<=0:lo,hi=[-1,-1],[1,1]
  elif (lo>=hi).any():continue
  lock=protected(eye)
  adj=1.-lock
  if 11<=e['group']<=13 and adj==0:continue
  if e['group']==14 and adj==1:continue
  seed=e['seed'].copy()
  seed[0]+=e.get('shift',0)*adj
  tune=[lock+adj*e.get(a,1.) if e['group'] not in (11,12,13) else adj*e.get(a,1.) for a in ('head','tail')]
  wy=e['wy']*(1.+adj*(e.get('width',1.)-1.))
  wz=e['wz']*(1.+adj*(e.get('height',1.)-1.))
  grain=1.+adj*(e.get('texture',1.)-1.)
  instances.append([*lo,*hi,*r,L,*D[:2],wy,wz,*e['lo'],*e['hi'],(e['idx']+.5)/len(items),e['v3'],factor(e),e["unit"],*seed,e['scale'],*tune,adj*e.get('lag',0),grain])
 count=len(instances)
 if count:buf.write(np.array(instances,'f').tobytes())
def draw(f,d=fog):
 t,c=clock(f)
 program['t'].value=t;program['advect'].value=c
 program['ds'].value=d;mask.use();mask.clear()
 ctx.enable(gl.BLEND);ctx.blend_func=gl.ONE,gl.ONE
 if count:vao.render(gl.TRIANGLE_STRIP,vertices=4,instances=count)
 ctx.disable(gl.BLEND)
def get():
 final.use();flat.render(gl.TRIANGLES,vertices=3)
 return final.read(components=3,alignment=1)
def alpha():
 return np.frombuffer(acc.read(),dtype='f').reshape(h,w)[::-1]
def still(k,f):
 draw(f)
 raw=alpha()
 a=1.-np.exp(-raw)
 name=k+'-%04d'%f
 pic=Image.frombytes('RGB',(W,H),get()).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
 pic.save(P/('look-'+name+'.jpg'),quality=96,subsampling=0)
 Image.fromarray(np.round(a*255).astype('uint8')).save(P/('mask-'+name+'.png'))
 np.save(P/('tau-'+name),raw.astype('f2'))
 ref=np.asarray(Image.open(V/('mask-'+name+'.jpg')).convert('L'))/255. if platepath(k)==V else np.ones(1)
 print(k,f,'mean ratio >5/30/60% P99.85 max',np.round([a.mean(),a.mean()/ref.mean(),(a>.05).mean(),(a>.30).mean(),(a>.60).mean(),np.percentile(a,99.85),a.max()],4),flush=True)
def movie(k,start,n):
 path=P/('V7_'+k+'.mp4')
 proc=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s','1600x900','-r','30','-i','-','-an','-vf','vflip,scale=out_color_matrix=bt709,format=yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:v','libx264','-preset','veryfast','-threads','4','-crf','14','-movflags','+faststart',str(path)],stdin=subprocess.PIPE)
 t=time.monotonic();stats=[]
 for f in range(start,start+n):
  draw(f);proc.stdin.write(get())
  if (f-start)%5==0:
   a=1.-np.exp(-alpha())
   stats.append([f,float(a.mean()),float((a>.30).mean()),float(a.max())])
  if (f-start)%30==0:print(k,f,round(time.monotonic()-t,1),flush=True)
 proc.stdin.close();assert proc.wait()==0
 (P/('trace-'+k+'.json')).write_text(json.dumps(stats))
if __name__=='__main__':
 tm=time.monotonic()
 for k,st,num,name in shots:
  if len(sys.argv)>2 and k not in sys.argv[2:]:continue
  camera(k)
  if sys.argv[1]=='stills':
   for f in ((713,752,800) if platepath(k)==V else (st+12,st+61,st+103)):still(k,f)
  elif sys.argv[1]=='movie':movie(k,st,num)
  else:still(k,752)
 print('elapsed',time.monotonic()-tm,flush=True)
