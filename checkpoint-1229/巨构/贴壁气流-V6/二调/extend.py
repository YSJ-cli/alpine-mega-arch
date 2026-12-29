from pathlib import Path
s=Path('verify.py').read_text(encoding='utf8')
s=s.replace('assert s.cycles.volume_biased',"""assert s.cycles.volume_biased and s.cycles.volume_max_steps>=384 and abs(s.cycles.volume_step_rate-.75)<.00001
assert (s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage)==(1600,900,100)
assert len([e for e in items if e['group']==1])==7 and len([e for e in items if e['group']==2])==6
assert len([e for e in items if e['group']==12])==8
assert 'SL06 · 近景保护' in d.node_groups
if large:
 baseline=read(P/'scene-v5.json')
 assert s.camera.name==baseline['camera'] and sorted([o.name for o in d.lights])==baseline['lights']
 assert sorted([a.name for a in d.actions])==baseline['actions']
 assert [[m.name,m.frame,m.camera.name if m.camera else '']for m in s.timeline_markers]==baseline['markers']
 for actor,matrix in baseline['actors'].items():assert np.max(abs(np.array(d.objects[actor].matrix_world)-matrix))<.0004
""")
s=s.replace(" fprints.append([o.name", """ for p,q in dict(head=e.get('head',1.),tail=e.get('tail',1.),phase=e.get('shift',0.),lag=e.get('lag',0.),outer=float(11<=e['group']<=13),x=e['seed'][0],y=e['seed'][1],z=e['seed'][2],ry=e['wy'],rz=e['wz'],row=(e['idx']+.5)/len(items)).items():assert abs(o['sl_'+p]-q)<.00001
 fprints.append([o['sl_head'],o['sl_tail'],o['sl_phase'],o['sl_lag'],o['sl_outer']])
 fprints.append([o.name""")
s=s.replace("if large:out.update(camera=", """out.update(fps=s.render.fps,resolution=[s.render.resolution_x,s.render.resolution_y],regions={c.name:len(c.objects)for c in col.children},gust=gust,disabled_autoexec=not b.context.preferences.filepaths.use_scripts_auto_execute)
if large:out.update(camera=""")
Path('verify.py').write_text(s,encoding='utf8')

