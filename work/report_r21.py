"""Assemble R21's local JSON delivery from the actual frame sidecars."""
import shutil, sys, subprocess, datetime
from pathlib import Path
from render_storyboard_r21 import plan, valid, OUT, WORK, ROOT, TMP, DST, SUNSET, AUDIT, GUARD, L1,L2,L3,L4, b, read, write
from PIL import Image,ImageStat

REPORT=OUT/'r21_keyframes_report.json'
NOTES={
 'S01':['人物和过肩机位向崖口前移 2.56 米。近焦对准结霜兜帽和收窄的电台背包，前景岩块已删除。',
        '移焦中段，主塔与巨拱逐渐清晰。人物退至画面左侧，前景没有岩块遮挡。',
        '41.2 mm，焦距设在 1280 m。人物虚化，主塔、拱桥与拉索显露。'],
 'S02':['主索由右下角向主塔收束，绞纹和夹具清晰。','攀升中段，双索伸向塔身中上部，背后的雪山和灯点仍清晰可辨。','主塔在画面中放大，右侧近夹具带有掠过时的运动模糊，主索延续前两帧的构图。'],
 'S04':['沿用 M03 源机位，Kestrel 从左上画边切入，起帧机身局部在画外，主塔居中。','战机双发亮环完整进入左中部，桥面灯光、吊臂与主索形成前后景。','战机向中间远去，主塔移向右侧。双发轮廓可接下一镜涵道近景。'],
 'S05':['跟飞起点，右涵道焦平面 38.575 m。复拍降低近雪透明材质的不透明度，保留原始粒子轨迹，AX 218 可读，涵道前仍有少量风雪。','65 mm，f/2.2，沿用 f438 勘景构图。右涵道焦平面 37.075 m。暖门牌完整，旋转叶片保留快门运动模糊。','焦平面 35.575 m。首次取景裁掉 B 07 上缘，复拍用渲染脚本自 f438 起平滑增加相机垂直移轴，至落点为 0.094。门牌已经完整回到画面，尾号与右涵道都可辨。'],
 'S06':['f538 前景地勤出画，通过短暂调整水平移轴和焦段避开右下角的卡车格栅，至 f559 回到原始光学参数。','前景栏杆移至右侧，Atlas 完整显露于机库门内，冷暖对照清楚。','只读 R19 夕阳，飞雪退去，门牌、机体与地面暖色反射清晰。'],
 'S03':[ '原定水平起点的光轴在 5.06 m 处撞雪檐。起点提高 16 m 后平滑回到 f286 原机位，保留 18 m 水平推进。画面中心清空，塔身可见。',
        '桥腹仰视，主塔居中，Kestrel.0 在右上方紧贴主索掠入。','仰角升至 31°。主塔仍居中，左右钢梁和前景主索构图连贯，无雪檐遮挡。'],
 'S07':['冷灰白模。AO 和轻线框勾出桥底桁架，画面没有飞雪或云雾。','暮蓝天光下的结霜主索、桥面灯、塔身分色清晰。左上和右侧机影可见。','暖色夕阳穿过索线，云海遮住塔脚，远山侧光和机影清楚。','寒蓝暴雪层次可辨，索线在大气中渐隐，前景雪檐、灯光与拱桥轮廓依然分明。'],
}

def check(row):
    s=row['settings']
    assert s['version']=='5.3.1' and s['resolution']==[1024,576] and s['spp']==16
    assert s['backend']=='CUDA' and len(s['gpu'])==1 and '2070 SUPER' in s['gpu'][0]
    assert s['tile']==512 and s['denoiser']=='OPENIMAGEDENOISE' and s['adaptive_threshold']==.02
    assert s['use_motion_blur'] and s['shutter']==row['shutter'] and s['vdb']==len(s['grids'])==17
    assert s['muted']==['Foehn','Front'] and row['preview']['quality']==95
    assert row['source']==str(SUNSET if row['layer']==L3 else DST)
    assert len(row['pelting'])==(2 if row['layer']==L4 else 0)
    assert all(row['rig'] in x for x in row['pelting'])
    for ext,fmt in (('png','PNG'),('jpg','JPEG')):
        with Image.open(row[ext]) as im:
            im.load()
            assert im.size==(1024,576) and im.mode=='RGB' and im.format==fmt
            st=ImageStat.Stat(im)
            assert max(st.stddev)>5
            if ext=='png':row['mean_rgb']=[round(x,3) for x in st.mean]
    return row

def deliver():
    assert __debug__ and OUT.resolve()==OUT and TMP.resolve()==TMP and not TMP.is_junction() and not TMP.is_symlink()
    audit=read(AUDIT)
    assert audit['reopened'] and audit['blend']==b.fingerprint(DST)
    rows=[]
    for job in plan():
        key=job['stem']
        job.update(out=str(OUT),size=[1024,576],samples=16)
        assert valid(job), key
        row=check(read(OUT/(key+'.json')))
        row['log']=str(OUT/'logs'/(key+'.log'))
        assert 'R21 SAVED' in Path(row['log']).read_text('utf-8',errors='replace')
        row['review']=NOTES[row['shot']][int(key[4:6])-1]
        assert '待核查' not in row['review']
        rows.append(row)
    assert all(len(list(OUT.glob('S0*.'+ext)))==22 for ext in ('jpg','png','json'))
    assert sum(r['source']==str(SUNSET) for r in rows)==2
    archive=OUT/'review_r21_0'
    baseline=read(archive/'baseline.json')
    unchanged=[name for name in baseline if not name.startswith(('S01_','S06_'))]
    assert len(unchanged)==48 and all(b.fingerprint(OUT/name)==baseline[name] for name in unchanged)
    archived=[name for name in baseline if name not in unchanged]
    assert len(archived)==18 and all(b.fingerprint(archive/name)['sha256']==baseline[name]['sha256'] for name in archived)
    seq=plan(seq=True)
    six=[x for x in seq if x['shot']=='S06']
    assert len(seq)==432 and len(six)==54 and all(x['layer']==(L3 if x['frame']>=566 else L4) for x in six)
    guard=b.protect('check')
    assert guard['unchanged'] and guard['before']==guard['after'] and len(guard['after'])==11
    assert b'blender.exe' not in subprocess.check_output(['tasklist','/FI','IMAGENAME eq blender.exe','/FO','CSV','/NH'],creationflags=subprocess.CREATE_NO_WINDOW).lower()
    shutil.rmtree('D:/alpine-mega-arch/.tmp',ignore_errors=True)
    assert not TMP.exists()
    report=dict(title='雪线巨构 · R21.1 关键帧验收',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        revision='R21.1',archive=str(archive),preserved_frames=16,retaken_frames=6,m06=audit['m06'],
        timing_s06=dict(start=538,end_exclusive=592,transition=566,frames=len(six),seconds=len(six)/24),
        count=len(rows),fps=24,planned_frames=432,planned_duration_seconds=18,sequence_rendered=False,
        resolution=[1024,576],format=['PNG8','JPEG95'],samples=16,render_seconds=sum(round(r['render_seconds']*1000) for r in rows)/1000,
        timing='各交付帧的 Blender 渲染与 PNG 写入用时合计，不含启动、加载、建场、检查和 JPG 转码。',
        camera_notes='米制，镜头焦段 mm。DOF 关闭时存储距离不参与成像。S01 按屈光度做 S 曲线移焦，S05 跟踪 Atlas 机身坐标系内的涵道采样点。',
        paths=dict(project=str(DST),build=str(WORK/'build_r21_storyboard.py'),render=str(WORK/'render_storyboard_r21.py'),
            report_script=str(Path(__file__).resolve()),folder=str(OUT),report=str(REPORT),audit=str(AUDIT),protected=str(GUARD)),
        source_integrity=dict(unchanged=True,count=11,fields=['sha256','bytes','mtime_utc','mtime_ns']),
        cleanup=dict(blender_running=False,temp_removed=True),blend=audit['blend'],assets=audit['inventory'],hero=audit['hero'],
        clearance={s:dict(frames=len(points),sphere_m=.45,rays=sum(x['sphere_rays'] for x in points.values()),hit_count=sum(x['hits'] for x in points.values()),
              nearest_center_m=min(x['center']['meters'] for x in points.values() if x['center'])) for s,points in audit['clearance'].items()},
        shots={s:dict(render_seconds=round(sum(x['render_seconds'] for x in rows if x['shot']==s),3),
               keys=[x['stem'] for x in rows if x['shot']==s]) for s in sorted(NOTES)},frames=rows)
    write(REPORT,report)
    print('REPORT',REPORT,report['render_seconds'],report['shots'],report['cleanup'],flush=True)

if __name__=='__main__':deliver()
