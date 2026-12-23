"""Wind-borne exhaust: two tapered, turbulent deposits following the pylon fly-by."""
from pathlib import Path
import bpy,sys,math,importlib
from mathutils import Vector as V,Quaternion
ROOT=Path(__file__).resolve().parent;sys.path.insert(0,str(ROOT))
from assembly import S,X,M
camera=importlib.import_module('03_cameras_anim')
Graph=importlib.import_module('02_materials_clouds_sky').Graph
def pass_position(f):
 t=(f-120)/24;pos=camera.approach(f)
 if t>=0:return pos
 # The courier flies along the berth, its lateral clearance exceeds the half span.
 g=min(1.,max(0.,(t+4.63)/1.86));g=g*g*(3.-2*g)
 track=V((-228+60*t,-118+5*t+4.68*t*t,81-3*t-1.69*t*t))
 # Preserve clearance of the port wing near the berth as the courier approaches.
 track.y=min(track.y,-112.4)
 h=min(1.,-t/.54)
 track.z=pos.z+(track.z-pos.z)*h*h*(3.-2.*h)
 return pos.lerp(track,g)
def pose(f):
 u=(pass_position(f+.065)-pass_position(f-.065)).normalized()
 return pass_position(f),u.to_track_quat('X','Z')@Quaternion(X,camera.bank(f))
def ice_shader(j,secondary):
 name='Ice plume '+str(j)+(' · drift' if secondary else ' · core')
 m=bpy.data.materials.new(name);m.cycles.emission_sampling='NONE';g=Graph(m.node_tree);out=g.new('OutputMaterial')
 geo=g.new('NewGeometry');p=geo.outputs['Position']
 dot=g.new('VectorMath','Optical thickness');dot.operation='DOT_PRODUCT';g.put(dot,0,geo.outputs['Normal']);g.put(dot,1,geo.outputs['Incoming'])
 layer=g.op('POWER',g.op('ABSOLUTE',dot.outputs[1],.0),3.16 if secondary else 2.37)
 f=g.noise(g.vec(p,(.52,1,1.06)),.76,5,.662,'Vortices')
 air=g.noise(g.vec(p,(.55,1,1.16)),.189,3,.635,'Instability')
 w=g.ramp(g.add(g.mul(.61,f),g.mul(.39,air)),.342,.661)
 alpha=g.mul(layer,g.mul(g.add(.15,g.mul(w,1.34)),[.193,.159,.129,.092,.061,.04,.016][j]*(.34 if secondary else 1.)))
 g.put(out,0,g.shader(alpha,g.new('BsdfTransparent').outputs[0],g.em((.708,.819,.976),1.36)))
 g.arrange(out);return m
def update():
 col=next(c for c in bpy.data.collections if c.name.startswith('11   /'))
 # All other vehicles and flight paths retain their original animation.
 for ob in list(col.objects):
  if ob.name.startswith('Crystalline wake'):bpy.data.objects.remove(ob,do_unlink=True)
 ship=S.objects['Kestrel.0']
 for f in range(-20,125,4):
  p,q=pose(f);ship.location=p;ship.rotation_euler=q.to_euler()
  ship.keyframe_insert(data_path='location',frame=f);ship.keyframe_insert(data_path='rotation_euler',frame=f)
 for j in range(7):
  for scatter in (0,1):
   m=ice_shader(j,scatter)
   for side in (-1,1):
    d=bpy.data.curves.new('Deposition · ice','CURVE');d.dimensions='3D';d.bevel_depth=1.;d.bevel_resolution=3;d.use_fill_caps=False
    n=12;s=d.splines.new('POLY');s.points.add(n);d.materials.append(m)
    o=bpy.data.objects.new('Wake · '+str(j),d);col.objects.link(o)
    o.visible_shadow=False;o.visible_diffuse=False;o.visible_glossy=False
    for k,pt in enumerate(s.points):
     a=j+k/n;age=a**1.42*4.94
     pt.radius=(.49+a*.21)*(1+.13*math.sin(8.35*a+side))*(1.63 if scatter else 1.)
     for f in range(-4,493,4):
      p,q=pose(f-age);t=.11*f;bias=side*.73+scatter*1.6
      spread=(1-math.exp(-age/11))*(.109+.015*age)
      dy=(math.sin(3*a+t+bias)+.48*math.sin(7.68*a-t*1.73+side))*spread
      dz=math.sin(4.36*a+t*1.45+2*bias)*spread
      p+=q@V((-12,side*6.16,-.35))+V((0,dy+.033*age,dz+.014*age))
      pt.co=(*p,1);pt.keyframe_insert('co',frame=f)
 S.frame_set(120)
if __name__=='__main__':
 update();bpy.context.preferences.filepaths.save_version=0
 bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'work'/'daylight_ice.blend'),compress=True)
