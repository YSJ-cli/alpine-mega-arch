"""Alpine Mega Arch · daylight pass for the existing locked scene. Blender 5.3.1."""
from pathlib import Path
import bpy,os,sys,math,time,json,importlib
HOME=Path(__file__).resolve().parent
sys.path.insert(0,str(HOME))
from assembly import *
shaders=importlib.import_module('02_materials_clouds_sky')
Graph=shaders.Graph
driver=importlib.import_module('04_render')
M.update({m.name:m for m in bpy.data.materials})
def set_quality(quality):
 d=driver.devices();c=S.cycles;r=S.render
 r.engine='CYCLES';r.resolution_percentage=100
 w,c.samples,c.adaptive_min_samples,c.adaptive_threshold={'test':(960,12,6,.068),'draft':(1280,28,10,.042),'still':(1920,256,28,.018),'hero':(2560,384,40,.012)}[quality]
 r.resolution_x=w;r.resolution_y=w*9//16
 c.use_adaptive_sampling=True;c.use_denoising=True;c.denoiser='OPTIX' if d=='OPTIX' else 'OPENIMAGEDENOISE'
 c.denoising_input_passes='RGB_ALBEDO_NORMAL';c.denoising_quality='HIGH'
 c.max_bounces=14;c.min_light_bounces=2;c.diffuse_bounces=6;c.glossy_bounces=6
 c.transmission_bounces=10;c.transparent_max_bounces=16;c.volume_bounces=6
 c.volume_biased=False;c.volume_step_rate=1.;c.volume_max_steps=1024
 c.sample_clamp_indirect=18.;c.sample_clamp_direct=0.;c.blur_glossy=.35
 c.ao_bounces=0;c.ao_bounces_render=0;c.use_light_tree=True;c.caustics_reflective=True;c.caustics_refractive=True
 c.use_auto_tile=True;c.tile_size=2048
 c.use_animated_seed=False
 r.use_motion_blur=False;r.use_persistent_data=True
 r.image_settings.file_format='PNG';r.image_settings.color_mode='RGB';r.image_settings.color_depth='16' if quality in ('still','hero') else '8';r.image_settings.compression=18
 S.view_settings.view_transform='AgX';S.view_settings.look='AgX - Medium High Contrast';S.view_settings.exposure=-.18
def getmesh(name):
 return next(o for o in S.objects if o.name.startswith(name))
def coords(o):
 v=o.data.vertices;a=np.empty(len(v)*3,'f');v.foreach_get('co',a);return a.reshape(-1,3)
def replace_clouds():
 for o in list(S.objects):
  if o.name.startswith(('Scud.','Valley mist')):bpy.data.objects.remove(o,do_unlink=True)
 o=getmesh('Stratocumulus')
 a=coords(o);x,y,z=a.T
 w=np.clip((1480-np.maximum(abs(x),abs(y)))/442.,0,1);w=w*w*(3.-2.*w)
 z[:]=z-(z+421)*w+11*w*np.sin(x*.013)*np.cos(y*.022)
 o.data.vertices.foreach_set('co',a.ravel());o.data.update()
 # Near cloud extinction, shadows, highlights and indirect energy are computed by Cycles.
 f=HOME/'work'/'Alpine_Convection.vdb'
 vol=bpy.data.volumes.new('Orographic cloud field · 4 m')
 vol.filepath=str(f);vol.grids.load();assert vol.grids.is_loaded and vol.grids.get('density')
 vol.render.clipping=.00001
 group('17   /   Cumulus · cloud convection')
 o=obj('Cloud field   /   3060 × 3060 × 755 m',vol,(-1530,-1530,-460))
 o.keyframe_insert(data_path='location',frame=1);o.location.x+=26;o.location.y+=6;o.keyframe_insert(data_path='location',frame=480)
 importlib.import_module('03_cameras_anim').linear(o)
 for x in ['camera','diffuse','glossy','shadow','transmission','volume_scatter']:setattr(o,'visible_'+x,True)
 m=bpy.data.materials.new('Mixed-phase droplets');vol.materials.append(m);g=Graph(m.node_tree);out=g.new('OutputMaterial')
 n=g.new('VolumePrincipled','Water droplets • multiple scattering')
 g.put(n,'Color',(.934,.968,1,1));g.put(n,'Anisotropy',.395)
 g.put(n,'Density Attribute','density');g.put(n,'Density',.036)
 g.put(n,'Emission Strength',0.);g.put(out,'Volume',n.outputs[0]);g.arrange(out)
 m.cycles.volume_sampling='MULTIPLE_IMPORTANCE';m.cycles.volume_interpolation='LINEAR'
 bpy.ops.file.pack_all()
 print('VOLUME',vol.grids.is_loaded,'packed',bool(vol.packed_file),'MB',f.stat().st_size//1000000,flush=True)
def environment():
 d=bpy.data.lights['Late morning'];d.energy=8.3;d.angle=radians(.572);d.color=(1,.846,.675)
 sun_o=next(o for o in S.objects if o.data==d)
 sun_o.rotation_euler=V((-.862,.514,-.445)).to_track_quat('-Z','Y').to_euler()
 g=Graph(S.world.node_tree);out=g.new('OutputWorld')
 sky=g.new('TexSky','Clear air · 4280 m');sky.sky_type='MULTIPLE_SCATTERING';sky.sun_disc=False;sky.sun_elevation=radians(24);sky.sun_rotation=radians(-121)
 sky.altitude=4280;sky.air_density=.95;sky.aerosol_density=.74;sky.ozone_density=1.09
 v=g.new('TexCoord').outputs['Generated'];up=g.z(v)
 dot=g.new('VectorMath');dot.operation='DOT_PRODUCT';g.put(dot,0,v);g.put(dot,1,(.784,-.468,.407))
 side=g.op('POWER',g.ramp(dot.outputs[1],-.8,1.),3.13)
 f=g.op('POWER',g.ramp(up,.93,-.019),11.68)
 albedo=g.mix(f,(.026,.069,.158),(.559,.719,.89))
 wind=g.vec(v,(1.47,.43,13.1));n=g.noise(wind,3.1,6,.63,'Wind shear');layer=g.ramp(n,.48,.749)
 patch=g.ramp(g.noise(v,2.89,3,.56),.386,.64)
 ice=g.mul(.295,g.mul(patch,g.mul(layer,g.ramp(up,.68,.18))))
 albedo=g.mix(g.add(g.mul(.302,side),ice),albedo,(.554,.599,.7))
 physical=g.mix(.61,sky.outputs[0],(1,.908,.775),'MULTIPLY')
 light=g.new('Background');g.put(light,0,physical);g.put(light,1,.138)
 view=g.new('Background');g.put(view,0,g.mix(.158,albedo,g.mix(1.,physical,(.11,.106,.087),'MULTIPLY'),'MULTIPLY'));g.put(view,1,.88)
 g.put(out,0,g.shader(g.new('LightPath').outputs['Is Camera Ray'],light.outputs[0],view.outputs[0]));g.arrange(out)
 S.world.cycles.use_shadows=True;S.world.cycles.max_bounces=14
def fieldlight(name,p,power,radius,c=(1,.347,.072),par=None):
 d=bpy.data.lights.new(name,'POINT');d.energy=power;d.color=c;d.shadow_soft_size=radius
 o=obj(name,d,p)
 if par:o.parent=par
 return o
def lights():
 group('18   /   Practical illumination')
 # Extend true area and point lighting onto surrounding structure.
 for x in (-19.51,-15.98):
  o=fieldlight('Refuge lamp',site(x,-.64,2.23),14,.187)
 for i in range(3):
  for s in (-1,1):
   fieldlight('Exhaust scatter',(-12.8,s*6.16,-.35),1220,1.29,(.054,.374,1.),S.objects['Kestrel.%i'%i])
 for x in (-304,-234):
  for s in (-1,1):fieldlight('Quay landing lamp',(x+s*8.68,-90.7,83.66),82,.55)
 for j in range(4):
  q=Quaternion(Z,j*pi/2)
  for s in (-1,1):
   for z,y in [(382,-35),(263,-35)]:
    fieldlight('Hoist recess',q@V((s*9,y,z-.63)),134,.58)
   for z,y in [(177,-49),(122,-73),(36,-57)]:
    fieldlight('Buttress',q@V((s*21,y,z+1)),106,.58)
 for i in range(-4,5):
  if i==0:continue
  x=i*190;z=462-362*(x/950.)**2
  up=V((724*x/950**2,0,1)).normalized()
  for s in (-1,1):
   o=fieldlight('Flashing beacon',V((x,29.5*s,z))+up*22.24,360,.96,(1,.006,.009))
   for f in range(-6,500,6):
    o.data.energy=14+698*(.5+.5*cos((f-3)*pi/22))**2;o.data.keyframe_insert('energy',frame=f)
 for k in ('red','amber','blue'):
  M[k].cycles.emission_sampling='FRONT'

def main():
 quality,tag,seq=sys.argv[sys.argv.index('--')+1:][:3]
 directory=HOME/'renders'/tag;directory.mkdir(parents=True,exist_ok=True)
 stage=time.time()
 if 'Mixed-phase droplets' not in M:
  replace_clouds();environment();lights()
  refine()
 set_quality(quality)
 outname=HOME/'outputs'/'Alpine_Daylight.blend'
 bpy.context.preferences.filepaths.save_version=0
 if tag=='Icepass':outname=HOME/'work'/'Alpine_Daylight_ice.blend'
 S.frame_set(440);S.render.filepath='//Daylight/frame_'
 if quality=='still' or '--save-study' in sys.argv:
  if quality!='still':outname=HOME/'work'/('study_'+tag+'.blend')
  bpy.ops.wm.save_as_mainfile(filepath=str(outname),compress=True)
 print('PREP',time.time()-stage,flush=True)
 for f in map(int,seq.split(',')):
  S.frame_set(f);path=directory/('shot%02d_f%04d.png'%((f-1)//80+1,f))
  if path.exists() and path.stat().st_size>0:continue
  start=time.time();S.render.filepath=str(directory/('pending_'+path.name))
  print('RENDER',f,S.camera.name,S.cycles.samples,S.cycles.volume_biased,flush=True)
  bpy.ops.render.render(write_still=True);os.replace(S.render.filepath,path)
  print('DONE',f,round(time.time()-start,2),flush=True)
  with (HOME/'work'/'daylight.jsonl').open('a',encoding='utf8') as handle:
   handle.write(json.dumps(dict(tag=tag,frame=f,seconds=round(time.time()-start,2),samples=S.cycles.samples,version=bpy.app.version_string))+'\n')
def refine():
 from relief import updated_massif,metals,detail
 updated_massif();metals();detail()
if __name__=='__main__':main()
