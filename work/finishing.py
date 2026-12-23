"""Last tonal and mount adjustments within the second pass."""
from pathlib import Path
from assembly import *
from pathlight import Graph
from terrain import grid,noise
from frost_finish import ridge
def create():
 tree=M['Aircraft ice crystals'].node_tree
 tree.nodes['Math.008'].inputs[0].default_value=.419
 tree.nodes['Math.003'].inputs[1].default_value=1.64
 # A plume over the left cornice should part to expose the deck change of section.
 ob=S.objects.get('Snow rotor · summit.009')
 ob.location.z-=11.;ob.location.y+=6.;ob.scale.z*=.921
 mat=M['Blowing snow / summit.001']
 n=next(n for n in mat.node_tree.nodes if n.type=='PRINCIPLED_VOLUME')
 n.inputs['Density'].default_value=.00847
 # Keep the red navigation light small amid clouds; preserve its hot core.
 for item in S.objects:
  if item.type=='LIGHT' and item.name.startswith('Hub /'):item.data.energy=93.
 group('42  /  Avalanche rock and snow lips')
 # A naturally broken shoulder rises over the outer end of the oblique avalanche canopy.
 x=np.linspace(-1456,-857,222,dtype='f')[None,:];y=np.linspace(-493,350,241,dtype='f')[:,None]
 xw=x+noise(x,y,61,12)*12.;yw=y+noise(x,y,57,13)*14.
 u=xw+1013;v=yw+122
 w=0
 for j,(l,h) in enumerate([(77,22),(43,14),(21,8),(9,3.8),(5,1.74)]):
  w+=h*((1-np.abs(noise(xw+.35*yw,yw-.39*xw,l,714+j)))**1.79-.425)
 z=242.-np.maximum.reduce([.97*u-.34*v,-1.06*u+.43*v,-.87*v-.14*u,.89*v+.2*u])+w
 z=np.maximum(z,204.-np.abs(xw+1066)*.54-np.abs(yw-11)*1.18+w*.73)
 z-=1.74*np.maximum(0,x+949)+np.maximum(0,-x-1173)*1.64
 # Terminate the roof on the outside of the bore.
 vabs=np.abs(y)
 u0=-x
 cap=np.minimum(z,74+np.maximum(0,vabs-51)*1.42)
 cap-=np.maximum(0,x+919)*1.41
 grid('Shelf · protected approach',x,y,cap,'rock',True)
 # A real chipped edge sits atop the lining. Fall back into the slope outside the haunch.
 t=np.linspace(0.,1,158,dtype='f')[None,:]
 y=np.linspace(-277,145,174,dtype='f')[:,None]
 leading=943+np.maximum(0,72.-np.abs(y))*.42+noise(y,y,60,177)*16
 x=-1283+t*(1283-leading)
 h=0.
 for i,(l,a) in enumerate([(58.,18.),(31,10.7),(16,6.2),(7,3.92)]):
  h+=a*noise(x,y,l,131+i)
 z=np.maximum(166+.23*h,224.-.76*np.abs(x+1028)-.9*np.abs(y+42)+h)
 z-=np.maximum(0,np.abs(y)-62)*1.13+np.maximum(0.,-x-1134)*.079
 grid('Overcut cornice',x,y,z,'rock',True)
 # Armoured gallery edge. A few long, distinct load members remain visible across the valley.
 for i in (-1,1):
  for k in (-1,1):
   for j in range(3):
    u=871.82+8.85*j
    z=186.9-j*1.57
    tube((i*u,k*58.3,z-12),(i*u,k*58.3,z+14.8),.738,'Ti satin',10)
   if i>0:
    bar((i*870,k*53,172.7),(i*908,k*64,129.9),6.8,7.94,'Bushing',.144,Y)
    bar((i*870,k*55,173.1),(i*908,k*66.97,129.9),1.46,5.71,'Pewter',.144,Y)
   else:
    bar((-837,k*53,196.),(-871,k*59,165.2),5.45,6.91,'Bushing',.144,Y)
    bar((-837,k*55.81,196.),(-871,k*61.25,165.2),1.54,4.07,'Pewter',.144,Y)
 for sig in (-1,1):
  for j in range(3):
   for s in (-1,1):
    x=sig*(882+13.1*j)
    a=V((x,s*56.4,199.1-2.11*j))
    box(a,(12.83,1.7,1.06),'ash',Quaternion(Y,sig*.194),.154)
 build_parts()
 for key,col in links.items():
  if key.startswith('42 '):
   for o in col.objects:o.cycles.use_motion_blur=False
 # Keep a patch of clear sky at left. The key is a low sun outside the right edge.
 nd=S.world.node_tree.nodes
 nd['Mix (Legacy)'].inputs[1].default_value=(.019,.054,.144,1)
 nd['Mix (Legacy)'].inputs[2].default_value=(.543,.61,.731,1)
 nd['Background.001'].inputs['Strength'].default_value=.934
 # Sparse silver highlights reveal separate layers, not a uniform sheen.
 for k in ['steel','ash','skin']:
  m=M[k];g=Graph.__new__(Graph);g.t=m.node_tree;g.count=0
  bs=next(t for t in g.t.nodes if t.type=='BSDF_PRINCIPLED')
  out=next(t for t in g.t.nodes if t.type=='OUTPUT_MATERIAL')
  old=bs.inputs['Roughness'].links[0].from_socket
  g.put(bs,'Roughness',g.mul(old,.971))
  g.arrange(out)
