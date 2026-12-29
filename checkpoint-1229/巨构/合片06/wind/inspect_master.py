import bpy, sys, re, json, pathlib, collections
sys.dont_write_bytecode=True
out=pathlib.Path(__file__).resolve().parent
s=bpy.context.scene
D=bpy.data
rx=re.compile('SL_AIR|flow|风|風|气流|风向|输运|风标|雾|流雲|mist|fog|shear|spindrift|stream|advec|gust|billow|drift|wind|wake|blizz|venturi|pennant|flag|烟|烟羽|smoke|vapor|puff|plume|turbul|卷吸|沿壁|吹雪',re.I)
def colls(o):return sorted(c.name for c in o.users_collection)
def ob(o):return [o.name,o.type,colls(o),o.hide_render,o.hide_viewport, [m.name if m else '' for m in getattr(o.data,'materials',[])], [m.name for m in o.modifiers],getattr(o.field,'type',None)]
def nodes(nt):
    return [[n.name,n.label,getattr(n,'attribute_name','')] for n in nt.nodes if rx.search(n.name+' '+n.label+' '+str(getattr(n,'attribute_name','')))]
r=dict(version=bpy.app.version_string,file=D.filepath,scene=s.name,objects=len(s.objects),scenes=list(D.scenes.keys()),frames=[s.frame_start,s.frame_current,s.frame_end],collections=[[c.name,len(c.objects),c.hide_render,c.hide_viewport] for c in D.collections],air=[ob(o) for o in s.objects if rx.search(o.name) or o.type=='VOLUME' or getattr(o.field,'type','NONE')!='NONE'],mats=[m.name for m in D.materials if rx.search(m.name)],groups=[n.name for n in D.node_groups if rx.search(n.name)],node_hits={nt.name:h for nt in [*D.node_groups,*(m.node_tree for m in D.materials if m.node_tree)] if (h:=nodes(nt))},air_objs=[ob(o) for o in s.objects if 'SL_AIR' in o.name or any('SL_AIR' in n for n in colls(o)) or any(m and 'SL_AIR' in m.name for m in getattr(o.data,'materials',[]))],animated=dict(collections.Counter(c.name for o in s.objects if o.animation_data or getattr(o.data,'animation_data',None) for c in o.users_collection)))
(out/'master.json').write_text(json.dumps(r,ensure_ascii=False,indent=1),encoding='utf8')
print('MASTER',r['version'],r['file'],r['objects'],len(r['air']),len(r['air_objs']))
