from pathlib import Path
p=Path('review.py')
s=p.read_text(encoding='utf8')
s=s.replace('in vec4 seed_size;','in vec4 seed_size;in vec4 tuning;').replace('style,randoms;','style,randoms,tune;').replace('randoms=seed_size;','randoms=seed_size;tune=tuning;').replace('reserve=96*','reserve=112*').replace("4f 4f /i'","4f 4f 4f /i'").replace("'look','seed_size'","'look','seed_size','tuning'")
s=s.replace('11.*style.w,p.x)','11.*style.w,p.x-tune.z)').replace('grain*tail;','grain*tail*mix(tune.x,tune.y,smoothstep(.04,.74,x));')
s=s.replace(' data=shot(k)',''' data=shot(k)
 program['spacing'].value=float(os.environ.get('STEP','1.45' if k in ('water','valley') else '1.27'))''')
s=s.replace('  instances.append','''  lock=protected(eye)
  adj=1.-lock
  if e['group']==11 and adj==0:continue
  seed=e['seed'].copy()
  seed[0]+=e.get('shift',0)*adj
  tune=[lock+adj*e.get(a,1.) if e['group']!=11 else adj for a in ('head','tail')]
  instances.append''').replace("*e['seed'],e['scale']])","*seed,e['scale'],*tune,adj*e.get('lag',0),0])")
p.write_text(s,encoding='utf8')
p=Path('model.py')
p.write_text(p.read_text(encoding='utf8')+"""
def protected(eye):
 x,y,z=eye
 camp=math.dist(eye,[-1240.,-653.,407.])
 lane=math.dist(eye,[min(-120.,max(-850.,x)),-12.,104.])
 return 1-min(smooth((camp-50.)/55.),smooth((lane-18.)/32.))
""",encoding='utf8')

