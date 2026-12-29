import bpy
s=bpy.context.scene
for obj in [s.cycles,s.render,bpy.data.materials.new('d').cycles,bpy.context.active_object.cycles,bpy.data.worlds[0].cycles]:
 for prop in obj.bl_rna.properties:
  k=prop.identifier
  if any(a in k for a in ['volum','octree','bound','precision','step','bvh']):
   print(type(obj).__name__,k,getattr(obj,k),prop.description)
