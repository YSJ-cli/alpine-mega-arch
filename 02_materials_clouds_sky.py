"""Alpine daylight, precipitation and surface library for Cycles 5.3."""
from assembly import *
pal={'skin':(.332,.347,.369),'steel':(.179,.195,.214),'iron':(.087,.106,.129),'dark':(.028,.036,.047),'pipe':(.105,.121,.155),'ash':(.296,.319,.343),'bright':(.46,.478,.494),'rust':(.33,.077,.032),'stone':(.277,.273,.264),'porcelain':(.74,.764,.791),'snow':(.83,.873,.934),'rock':(.26,.246,.224),'coat':(.03,.035,.047),'pack':(.1,.111,.141),'glass':(.017,.057,.092),'cloud':(.88,.891,.92),'fog':(1,1,1),'veil':(1,1,1),'red':(1,.0014,.0021),'amber':(1,.206,.024),'blue':(.027,.325,1)}
for i in range(7):pal['trail'+str(i)]=(.8,.94,1)
def setup(white=False):
 for k,color in pal.items():
  m=bpy.data.materials.new(k);M[k]=m
  gray=.78 if k in ('rock','snow','cloud','porcelain') else (.17 if k in ('glass','coat','dark','pipe') else .52)
  m.diffuse_color=(*(3*[gray] if white else color),1)
  m.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=m.diffuse_color
 if not white:finish()
def sun(energy):
 group('13   /   Daylight')
 d=bpy.data.lights.new('Late morning','SUN');d.energy=energy;d.angle=radians(.8);d.color=(1,.829,.63)
 o=obj('Solar limb 24°',d);o.rotation_euler=V((-.633,.786,-.445)).to_track_quat('-Z','Y').to_euler()

class Graph:
 def __init__(self,tree):
  self.t=tree;tree.nodes.clear();self.count=0
 def new(self,kind,label=None):
  n=self.t.nodes.new('ShaderNode'+kind);self.count+=1
  if label:n.label=label
  return n
 def put(self,n,key,value):
  if isinstance(value,bpy.types.NodeSocket):self.t.links.new(value,n.inputs[key])
  else:n.inputs[key].default_value=value
 def op(self,op,a,b,clamp=False):
  n=self.new('Math');n.operation=op;n.use_clamp=clamp;self.put(n,0,a);self.put(n,1,b);return n.outputs[0]
 def add(self,a,b):return self.op('ADD',a,b)
 def mul(self,a,b):return self.op('MULTIPLY',a,b)
 def sub(self,a,b):return self.op('SUBTRACT',a,b)
 def vec(self,a,b,op='MULTIPLY'):
  n=self.new('VectorMath');n.operation=op;self.put(n,0,a);self.put(n,1,b);return n.outputs[0]
 def noise(self,vec,scale,detail,rough=.57,label='fBm'):
  n=self.new('TexNoise',label);self.put(n,'Vector',vec);self.put(n,'Scale',scale);self.put(n,'Detail',detail);self.put(n,'Roughness',rough)
  return n.outputs[0]
 def z(self,x):
  n=self.new('SeparateXYZ');self.put(n,0,x);return n.outputs[2]
 def ramp(self,x,lo,hi):
  return self.op('MULTIPLY',self.sub(x,lo),1/(hi-lo),True)
 def mix(self,f,a,b,op='MIX'):
  n=self.new('MixRGB');n.blend_type=op
  for i,j in enumerate([f,a,b]):
   if isinstance(j,tuple) and len(j)==3:j=(*j,1)
   self.put(n,i,j)
  return n.outputs[0]
 def bump(self,bs,ht,dist,strength):
  n=self.new('Bump');self.put(n,'Strength',strength);self.put(n,'Distance',dist);self.put(n,'Height',ht);self.put(bs,'Normal',n.outputs[0])
 def shader(self,f,a,b):
  n=self.new('MixShader');self.put(n,0,f);self.put(n,1,a);self.put(n,2,b);return n.outputs[0]
 def em(self,rgb,e):
  n=self.new('Emission');self.put(n,0,(*rgb,1));self.put(n,1,e);return n.outputs[0]
 def haze(self,bs,strength=.000061):
  r=self.new('LightPath').outputs['Ray Length']
  w=self.op('MULTIPLY',self.sub(r,108),strength,True)
  w=self.mul(w,.84)
  return self.shader(w,bs,self.em((.34,.465,.621),.864))
 def arrange(self,out):
  levels={out:0}
  for i in range(48):
   changed=False
   for l in self.t.links:
    if l.to_node in levels:
     x=levels[l.to_node]+1
     if x>levels.get(l.from_node,-1):levels[l.from_node]=x;changed=True
   if not changed:break
  rows={}
  for n,v in levels.items():
   n.location=300-235*v,rows.get(v,350);rows[v]=n.location.y-(655 if n.type in ('BSDF_PRINCIPLED','VOLUME_PRINCIPLED') else 350)
def skylight():
 g=Graph(S.world.node_tree);out=g.new('OutputWorld');s=g.new('TexSky','Nishita · multiple scattering  /  4250 m')
 s.sky_type='MULTIPLE_SCATTERING';s.sun_disc=False;s.sun_elevation=radians(24);s.sun_rotation=radians(74);s.altitude=4250;s.air_density=.89;s.aerosol_density=.56;s.ozone_density=1.05
 bg=g.new('Background');g.put(bg,0,g.mix(.57,s.outputs[0],(1,.852,.683),'MULTIPLY'));g.put(bg,1,.108)
 # Keep the high zenith visibly blue while allowing the horizon to scatter light.
 d=g.z(g.new('TexCoord').outputs['Generated'])
 grad=g.op('POWER',g.ramp(d,-.016,.96),.245)
 fall=g.op('POWER',g.ramp(d,.94,-.035),8.23)
 tint=g.mix(fall,(.03,.07,.15),(.53,.677,.848))
 # High cirrus in angular coordinates and brighter eastern limb.
 v=g.new('TexCoord').outputs['Generated']
 axis=g.new('VectorMath');axis.operation='DOT_PRODUCT';g.put(axis,0,v);g.put(axis,1,(.785,-.612,.082))
 side=g.op('POWER',g.ramp(axis.outputs[1],-.6,1.17),2.51)
 w=g.vec(v,(.74,1.51,11.5))
 ice=g.noise(w,2.9,5,.62,'Cirrus / shear')
 cirrus=g.mul(.14,g.mul(g.ramp(ice,.528,.725),g.ramp(d,.83,.17)))
 tint=g.mix(g.add(g.mul(.48,side),cirrus),tint,(.389,.478,.617))
 view=g.new('Background');g.put(view,0,g.mix(.23,tint,g.mix(1.,s.outputs[0],(.11,.108,.086),'MULTIPLY'),'MULTIPLY'));g.put(view,1,.705)
 g.put(out,'Surface',g.shader(g.new('LightPath').outputs['Is Camera Ray'],bg.outputs[0],view.outputs[0]));g.arrange(out)
 sun(7.1)
def alloy(g,bs,k,col,geo):
 p=geo.outputs['Position'];nz=g.z(geo.outputs['Normal'])
 pat=g.noise(g.vec(p,(2.7,2.7,.26)),.84,4,.61,'Oxide drainage')
 chips=g.noise(p,3.35,3,.58,'Pitting')
 patch=g.noise(p,.29,3,.53,'Galvanization')
 blend=g.add(g.mul(.56,pat),g.mul(.44,patch));shade=g.ramp(blend,.29,.693)
 c=g.mix(shade,tuple(.47*x for x in col),tuple(x*1.25 for x in col))
 wear=g.ramp(g.add(g.mul(chips,.37),g.mul(pat,.63)),.592,.67)
 c=g.mix(g.mul(wear,.65),c,(.153,.068,.032))
 ao=g.new('AmbientOcclusion','Short-range joint grime');ao.samples=1;g.put(ao,'Distance',1.1)
 c=g.mix(g.mul(g.sub(1,ao.outputs['AO']),.64),c,(.045,.039,.032))
 snow=g.ramp(g.add(nz,g.mul(g.sub(patch,.50),1.51)),.958,1.26)
 c=g.mix(g.mul(snow,.41),c,(.788,.842,.905))
 g.put(bs,'Base Color',c)
 glint=g.mul(.235,g.ramp(chips,.45,.65))
 g.put(bs,'Metallic',g.mul(g.add(.49,glint),g.sub(1,g.mul(snow,.78))) if k!='stone' else .04)
 g.put(bs,'Roughness',g.add(.365,g.mul(.255,shade)) if k!='stone' else .79)
 g.bump(bs,g.add(g.mul(chips,.7),g.mul(pat,.3)),.052,.31)
def mountain(g,bs,geo):
 p=geo.outputs['Position'];n=g.z(geo.outputs['Normal']);z=g.z(p)
 rough=g.noise(g.vec(p,(1,1,2.1)),.115,6,.66,'Glacial scars')
 ridges=g.noise(g.vec(p,(1.25,.86,.39)),.029,5,.64,'Fractures')
 micro=g.noise(p,1.4,3,.61,'Snow crystals')
 lines=g.noise(g.vec(p,(.34,.53,2.6)),.37,4,.67,'Lichen and strata')
 tone=g.ramp(g.add(g.mul(lines,.62),g.mul(rough,.38)),.32,.68)
 slate=g.mix(tone,(.018,.021,.027),(.143,.127,.119))
 grade=g.add(g.mul(g.sub(ridges,.51),.86),g.mul(g.sub(rough,.5),1.33))
 elev=g.mul(.105,g.ramp(z,-50,600))
 snow=g.ramp(g.add(g.add(n,grade),elev),.647,.769)
 cache=g.mix(rough,(.589,.678,.834),(.936,.967,.99))
 g.put(bs,'Base Color',g.mix(snow,slate,cache))
 g.put(bs,'Roughness',.78)
 g.bump(bs,g.add(g.mul(ridges,5),g.add(g.mul(rough,2.7),g.mul(micro,.12))),1.87,g.sub(.79,g.mul(.47,snow)))
def cloudcore(g,bs,geo):
 p=geo.outputs['Position']
 f=g.noise(p, .026,5,.58,'Boiling turrets')
 col=g.mix(g.ramp(f,.28,.72),(.425,.472,.533),(.795,.776,.71))
 lit=g.ramp(g.add(g.z(p),g.mul(g.sub(f,.5),128)),-264,-29)
 shade=g.mix(lit,(.105,.141,.195),col)
 g.put(bs,'Base Color',shade);g.put(bs,'Roughness',.95);g.put(bs,'Specular IOR Level',.08)
 g.put(bs,'Emission Color',(.333,.401,.501,1));g.put(bs,'Emission Strength',g.add(.08,g.mul(lit,.233)))
 g.bump(bs,f,14,.313)
def fog(g,k,geo):
 n=g.new('VolumePrincipled','Illuminated water droplets')
 p=geo.outputs['Position']
 offset=g.new('CombineXYZ','Wind drift / 1.6 m s⁻¹')
 for f,t in [(1,0),(480,-32)]:
  offset.inputs[0].default_value=t;offset.inputs[0].keyframe_insert('default_value',frame=f)
 p=g.vec(p,offset.outputs[0],'ADD')
 large=g.noise(g.vec(p,(1,1,1.47)),.0082,2,.58,'Rolling layer')
 fine=g.noise(p,.036,1,.56,'Wisps')
 total=g.add(g.mul(large,.71),g.mul(fine,.29))
 if k=='fog':
  density=g.mul(g.ramp(total,.482,.637),.0062)
  density=g.mul(density,g.ramp(g.z(p),145,-114))
 else:
  density=g.mul(g.ramp(total,.458,.635),.014)
  v=g.vec(g.new('TexCoord').outputs['Generated'],(.5,.5,.5),'SUBTRACT')
  l=g.new('VectorMath');l.operation='LENGTH';g.put(l,0,v)
  density=g.mul(density,g.ramp(l.outputs[1],.5,.24))
 g.put(n,'Density',density);g.put(n,'Color',(.929,.957,1,1));g.put(n,'Anisotropy',.28)
 g.put(n,'Emission Color',(.33,.416,.582,1));g.put(n,'Emission Strength',g.mul(density,.281))
 return n.outputs[0]
def effects():
 tree=bpy.data.node_groups.new('Optics  /  highlight scatter','CompositorNodeTree');S.compositing_node_group=tree
 tree.interface.new_socket(name='Image',in_out='OUTPUT',socket_type='NodeSocketColor')
 a=tree.nodes.new('CompositorNodeRLayers');a.location=(-430,0)
 n=tree.nodes.new('CompositorNodeGlare');n.location=(-135,0)
 for key,val in [('Type','Fog Glow'),('Quality','Medium'),('Size',.233),('Threshold',4.4),('Smoothness',.29),('Strength',1.22)]:n.inputs[key].default_value=val
 b=tree.nodes.new('NodeGroupOutput');b.location=(183,0);tree.links.new(a.outputs[0],n.inputs[0]);tree.links.new(n.outputs[0],b.inputs[0])
 S.render.compositor_device='GPU'
def finish():
 skylight()
 for k,col in pal.items():
  m=M[k];g=Graph(m.node_tree);out=g.new('OutputMaterial');geo=g.new('NewGeometry')
  if k in ('fog','veil'):
   g.put(out,'Volume',fog(g,k,geo));m.cycles.volume_step_rate=16 if k=='fog' else 11.5
  else:
   if k in ('red','blue','amber'):
    em=g.em(col,{'red':88,'amber':16,'blue':142}[k]);sh=em
    if k=='red':
     v=em.node.inputs[1]
     for f in range(-6,500,6):
      v.default_value=9+78*(.5+.5*cos((f-3)*pi/22))**2;v.keyframe_insert(data_path='default_value',frame=f)
    m.cycles.emission_sampling='NONE'
   elif k.startswith('trail'):
    opacity=[.268,.214,.18,.128,.082,.045,.019][int(k[-1])]
    sh=g.shader(opacity,g.new('BsdfTransparent').outputs[0],g.em((.62,.796,1),1.43))
    m.cycles.emission_sampling='NONE'
   else:
    bs=g.new('BsdfPrincipled');g.put(bs,'Base Color',(*col,1))
    if k in ('skin','ash','steel','iron','stone','bright','pipe'):alloy(g,bs,k,col,geo)
    elif k=='rock':mountain(g,bs,geo)
    elif k=='cloud':cloudcore(g,bs,geo);m.cycles.emission_sampling='NONE'
    elif k=='glass':g.put(bs,'Metallic',.46);g.put(bs,'Roughness',.204)
    else:g.put(bs,'Roughness',.72)
    sh=g.haze(bs.outputs[0],.000107 if k in ('cloud','rock') else .000027)
    m.cycles.emission_sampling='NONE'
   g.put(out,'Surface',sh)
  g.arrange(out)
 effects()
