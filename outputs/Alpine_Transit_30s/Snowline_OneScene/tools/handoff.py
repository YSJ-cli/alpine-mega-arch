from pathlib import Path
import hashlib,json,datetime as dt, csv,sys,ctypes as c
R=Path(__file__).resolve().parents[1]
C=Path('D:/Snowline-Centre-8101583');hand=C/'review/HANDOFF_1K.json'
def get(p):return json.loads(Path(p).read_text('utf-8-sig'))
def digest(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
h=get(hand);a=h['source'];t=h['tower'];map_=get(a['main']);sel=get(a['freight']);wind=get(a['freight_weather']);scene=get(t['report']);q=get(t['checks'])
assert h['revision']=='8101583' and h['scope']['count']==len(h['shots'])==12
assert sel['selection']==wind['sequence'] and wind['source_sha256']==sel['video']['sha256']
assert scene['traffic']['traffic_clear'] and scene['traffic']['reserve_clear'] and q['ok']
assert digest(t['model'])==t['sha256']==scene['model_sha']
assert digest(t['near'])==t['views']['close']['sha'] and digest(t['wide'])==t['views']['wide']['sha']
assert digest(sel['source']['ledger'])==sel['source']['ledger_sha256']
with open(sel['source']['ledger'],encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
checks={};summary=[]
for i,sh in enumerate(h['shots']):
 k=sh['id']
 if k[0]=='S':
  clip=map_['cuts'][i];assert clip['shot']==k and sh['range_F_inclusive']==[1,clip['frames']]
  assert digest(sh['reference'])==clip['sha']==sh['clip_sha256']
  checks[k]=dict(clip_sha256=clip['sha'],duration_frames=clip['frames'],start0=clip['start'])
 else:
  seg=next(r for r in sel['segments'] if 'T'+r['shot']==k)
  assert sh['range_G_inclusive']==[seg['G_in'],seg['G_out_exclusive']-1]
  g=sh['reference_G'];row=rows[g]
  print(k,g,row,flush=True)
  assert g==(711 if k=='T09' else seg['focus'])
  assert int(row['rec_0'])==g and 'T'+row['shot']==k and int(row['scene_1'])==sh['reference_scene_frame']
  checks[k]=dict(G=g,source=sh['reference_scene_frame'],ledger=row,outputF=g-seg['G_in']+1+seg['output_in'])
result=dict(checked_at=dt.datetime.now().isoformat(),handoff=hand.as_posix(),handoff_sha256=digest(hand),tower=t['sha256'],tower_reference_hashes=True,upstream_clearance=scene['traffic'],master=digest(a['master']),checks=checks,visual='待逐镜验收',limits=h['limits'])
assert result['master']==get(R/'review/inputs.json')['assets'][a['master']]['sha256']
(R/'review/acceptance.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf8')
print('HANDOFF_OK',len(checks),result['tower'])
import runpy
runpy.run_path(str(R/'tools/review.py'),run_name='__main__')

