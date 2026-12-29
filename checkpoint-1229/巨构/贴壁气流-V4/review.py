import sys,json,os,time,subprocess
from pathlib import Path
P=Path(__file__).resolve().parent
sys.path.insert(0,str(P/'deps'))
import numpy as np,moderngl as gl,OpenEXR
from PIL import Image
S=P/'samples'
W,H=1600,900
ctx=gl.create_standalone_context()
N=2
vs="""#version 330
in vec3 v;in float alpha;in float edge;
uniform mat4 view;uniform vec2 focal;
out float q;out float f;out vec3 eyeP;
void main(){
 vec3 p=(view*vec4(v,1)).xyz;
 eyeP=p;
 gl_Position=vec4(p.xy*focal,-p.z*.99993-0.2,-p.z);
 q=alpha;f=edge;
}
"""
fs="""#version 330
in float q;in float f;in vec3 eyeP;uniform sampler2D depthTex;uniform float density;
out float color;
void main(){
 float z=texelFetch(depthTex,ivec2(gl_FragCoord.xy*0.5),0).r;
 float d=length(eyeP);
 if(d>z) discard;
 float a=density*q*pow(max(0.,1.-f*f),3.7);
 color=-log(max(.00001,1.-a));
}"""
pv="""#version 330
out vec2 uv;
void main(){uv=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(uv*2.-1.,0.,1.);}
"""
pf="""#version 330
uniform sampler2D optical;uniform sampler2D base;uniform sampler2D depthTex;uniform sampler3D agx;
uniform float air;uniform float mist;
uniform int mode;
in vec2 uv;out vec4 result;
void main(){
 vec3 col=texelFetch(base,ivec2(gl_FragCoord.xy),0).rgb;
 float z=texelFetch(depthTex,ivec2(gl_FragCoord.xy),0).r;
 float tr=0.;
 ivec2 p=ivec2(gl_FragCoord.xy)*2;
 for(int i=0;i<2;i++)for(int j=0;j<2;j++)
 tr+=.25*exp(-texelFetch(optical,p+ivec2(i,j),0).r);
 vec3 ice=vec3(.68,.855,1.)*1.15;
 vec3 haze=vec3(.225,.327,.452);
 float ext=mist*max(0.,z-air*.8)/max(200.,air);
 col=mix(col,haze,.65*(1.-exp(-ext)));
 vec3 radiance=mix(ice,col,tr);
 vec3 mapped=texture(agx,(pow(clamp(radiance/6.,0.,1.),vec3(1./3.))*63.+.5)/64.).rgb;
 if(mode==1)mapped=vec3(1.-tr);
 result=vec4(mapped,1.);
}"""
g=ctx.program(vertex_shader=vs,fragment_shader=fs)
post=ctx.program(vertex_shader=pv,fragment_shader=pf)
elements=ctx.buffer((S/'elements.bin').read_bytes());edge=ctx.buffer((S/'edge.bin').read_bytes())
verts=ctx.buffer(reserve=edge.size*3);alpha=ctx.buffer(reserve=edge.size)
vao=ctx.vertex_array(g,[(verts,'3f','v'),(alpha,'1f','alpha'),(edge,'1f','edge')],index_buffer=elements)
flat=ctx.vertex_array(post,[])
lut=ctx.texture3d((64,64,64),3,Image.open(P/'lut.png').convert('RGB').transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes());lut.filter=(gl.LINEAR,gl.LINEAR)
lut.use(3);post['agx'].value=3
ztex=ctx.texture((W,H),1,dtype='f4');ztex.use(2);
g['depthTex'].value=2;post['depthTex'].value=2
plate=ctx.texture((W,H),4,dtype='f4');plate.use(1);post['base'].value=1
acc=ctx.texture((W*N,H*N),1,dtype='f4');acc.use(0);post['optical'].value=0
mask=ctx.framebuffer(color_attachments=[acc])
final=ctx.simple_framebuffer((W,H),components=4)
def camera(k):
 data=json.loads((P/(k+'.json')).read_text())
 view=np.linalg.inv(np.array(data['matrix'])).astype('f');g['view'].write(view.T.copy().tobytes())
 sx=data['lens']*2/36.;g['focal'].value=(sx,sx*W/H)
 file=OpenEXR.File(str(P/(k+'.exr')))
 arr=file.parts[0].channels['ViewLayer.Combined'].pixels
 z=file.parts[1].channels['ViewLayer.Depth.Z'].pixels
 plate.write(arr[::-1].copy().tobytes());ztex.write(z[::-1].copy().tobytes())
 post['air'].value=np.linalg.norm(np.array(data['eye'])-data['aim'])
 post['mist'].value=.57
def draw(f,d):
 buf=(S/('%04d.bin'%f)).read_bytes()
 verts.write(buf[:verts.size]);alpha.write(buf[verts.size:])
 mask.use();mask.clear()
 g['density'].value=d
 ctx.enable(gl.BLEND);ctx.blend_func=(gl.ONE,gl.ONE);vao.render(gl.TRIANGLES)
 ctx.disable(gl.BLEND);final.use()
def get(mode):
 post['mode'].value=mode
 flat.render(gl.TRIANGLES,vertices=3)
 return final.read(components=3,alignment=1)
def still(k,f,d):
 draw(f,d)
 for j in (0,1):
  a=Image.frombytes('RGB',(W,H),get(j)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
  fn=('mask-' if j else 'look-')+k+'-%04d'%f
  a.save(P/(fn+'.jpg'),quality=95)
  q=np.asarray(a)[:,:,1]
  if j:print(k,f,'coverage 5/30/60/90%',np.round([(q>l).mean()*100 for l in [13,77,153,230]],2),'mean/max',q.mean().round(1),q.max(),flush=True)
def movie(k,f0,len0,d):
 dst=P/('V4_'+k+'.mp4')
 proc=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r','30','-i','-','-an','-vf','vflip,scale=out_color_matrix=bt709,format=yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:v','libx264','-preset','veryfast','-threads','4','-crf','15','-movflags','+faststart',str(dst)],stdin=subprocess.PIPE)
 t=time.time()
 for f in range(f0,f0+len0):
  draw(f,d)
  proc.stdin.write(get(0))
  if (f-f0)%30==0:print(k,f,round(time.time()-t,1),flush=True)
 proc.stdin.close();assert proc.wait()==0
if __name__=='__main__':
 d=float(sys.argv[2])
 for k,f0,frames in [('arch',691,150),('waist',715,165),('crown',697,150),('table',741,120),('wide',707,150),('flank',698,150),('cross',714,150)]:
  if len(sys.argv)>3 and k not in sys.argv[3:]:continue
  camera(k)
  if sys.argv[1]=='stills':
   for f in (713,752,800):still(k,f,d)
  else:movie(k,f0,frames,d)

