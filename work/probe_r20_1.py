"""Read-only inspection of rock aerial perspective in the first pass."""
from pathlib import Path
import bpy
assert Path(bpy.app.tempdir).resolve().is_relative_to(Path('D:/alpine-mega-arch/.tmp'))
tr=bpy.data.materials['rock'].node_tree
for n in tr.nodes:
    if n.type in ('MIX_RGB','EMISSION','BSDF_PRINCIPLED','MIX_SHADER','OUTPUT_MATERIAL') or n.name.startswith('Math.09'):
        def val(s):
            if s.is_linked:return '@'+s.links[0].from_node.name
            v=getattr(s,'default_value',None)
            return [round(x,4) for x in v] if hasattr(v,'__iter__') else v
        print(n.name,getattr(n,'blend_type',''),getattr(n,'operation',''),[(s.name,val(s)) for s in n.inputs if s.enabled and not s.hide][:6])
