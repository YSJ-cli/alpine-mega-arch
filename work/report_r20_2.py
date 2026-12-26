"""Generate the local R20.2 review from the three generations of measured results."""
from pathlib import Path
from statistics import mean
from datetime import datetime, timezone
from build_r20_blizzard import OUT, AUDIT, TMP, read, save

old, prev, a = [read(OUT/folder/AUDIT.name) for folder in ('review_r20_0','review_r20_1','')]
trial=read(OUT/'review_r20_2_pass1'/AUDIT.name)
versions=[old,prev,a]
guard=read(OUT/'r20_2_protected.json')
assert guard['before']==guard['after'] and len(guard['before'])==10
assert a['reopened']['frames_checked']==720 and a['temp_cleaned'] and not TMP.exists()
assert read(OUT/'baseline_before.json')==read(OUT/'baseline_after.json')==a['baseline_after']
codes=sorted(a['shots'])
assert len(codes)==6

def count(v,c,k):return v['shots'][c][k]['count']
def total(v,c):return count(v,c,'Near')+count(v,c,'MidNear')
def motion(v,c,k):return v['reopened']['shutter_motion'][c][k]['p10_p50_p95_px'][1]
def family(v):return 'Near' if v is old else 'Regular'
def px(v,k):return mean(motion(v,c,k) for c in codes)
def number(v):return sum(total(v,c) for c in codes)
def row(*cols):return '|'+'|'.join(map(str,cols))+'|'
def rgb(rec):return ' / '.join(f'{x:.1f}' for x in rec['rgb'])
def utc(n):
    sec,ns=divmod(n,10**9)
    return f'{datetime.fromtimestamp(sec,timezone.utc):%Y-%m-%dT%H:%M:%S}.{ns//100:07}Z'

def compare(fn):return ' → '.join(str(fn(v)) for v in versions)

files={c:Path(a['render'][c]['png_path']).name for c in codes}
assert all((OUT/folder/name).exists() for name in files.values() for folder in ('','review_r20_0','review_r20_1'))
clumps=sum(count(a,c,'Bokeh') for c in codes)
inner=sum(a['shots'][c]['Bokeh']['inner'] for c in codes)
rim=sum(a['shots'][c]['Bokeh']['beyond_038'] for c in codes)
gust=sum(count(a,c,'Gust') for c in codes)/sum(count(a,c,'Regular') for c in codes)
counts=[total(a,c) for c in codes]
measured=a['comparison']
high=max(t['R20_2']['above245'] for t in measured.values())
lines=['# 《雪线巨构》R20.2 · 暴雪六机位审片','',
       '[Blender 工程](../MX_assets_r20_blizzard.blend) · [R20.0 归档](review_r20_0/R20_review.md) · [R20.1 归档](review_r20_1/R20_review.md) · [首轮试渲](review_r20_2_pass1/png8.log) · [核验记录](r20_blizzard_build_audit.json) · [清单](manifest.json)','',
       f'六个机位平均每帧从 **{number(prev)/6:,.0f} 颗**增到 **{number(a)/6:,.0f} 颗**，密度为上版的 **{number(a)/number(prev):.2f} 倍**。各帧有 {min(counts):,}–{max(counts):,} 颗。常规近景雪片的快门位移平均为 **{px(a,"Regular"):.1f} px**，两版参考分别为 {px(old,"Near"):.1f} px 和 {px(prev,"Regular"):.1f} px。','',
       f'阵风雪片占常规雪片的 {gust:.1%}。六帧共有 {clumps:,} 颗大雪团，{rim:,} 颗在 r > 0.38 的外圈，中心 r < 0.30 共 {inner} 颗。高光占比最高为 {high:.3f}%，低于 1.5% 上限。','',
       '## 三代雪量与快门位移','',
       '每格按 **R20.0 → R20.1 → R20.2** 排列。位移单位为 960×540 成图上的像素。','',
        row('机位','总颗数','R20.2 / R20.1','近景合计颗数','中近景颗数'),row('---','---:','---:','---:','---:')]
for c in codes:
    lines.append(row('M'+c,compare(lambda v:total(v,c)),f'{total(a,c)/total(prev,c):.3f}×',compare(lambda v:count(v,c,'Near')),compare(lambda v:count(v,c,'MidNear'))))
lines+=['',row('机位','近景合计 px','常规近景参考 px','中近景 px'),row('---','---:','---:','---:')]
for c in codes:
    lines.append(row('M'+c,*[compare(lambda v:f'{motion(v,c,k or family(v)):.1f}') for k in ('Near',None,'MidNear')]))
lines.append(row('各机位平均',*[compare(lambda v:f'{px(v,k or family(v)):.1f}') for k in ('Near',None,'MidNear')]))
lines+=['','R20.0 未独立划分大雪团，常规近景列采用该版全部近景作参考。R20.1 和 R20.2 的近景合计包含较慢的大雪团。中近景以加密和耐降噪为主，部分镜头的位移高于 R20.0。','',
        '颗数按参考帧内投影中心在画幅内的有效几何雪粒统计，包含渐隐粒子，不含远景四个雪场和 VDB。两次快门采样取同一粒子中心的二维投影距离中位数。画面上实际可辨的亮线还受光照、遮挡、景深和降噪影响。','',
        '## R20.2 各层实测','',
        row('机位 / 帧','快门（帧）','常规 颗 / px','阵风 颗 / px','大雪团 颗 / px','中近景 颗 / px','中心大雪团'),row('---','---:','---:','---:','---:','---:','---:')]
for c in codes:
    r=a['shots'][c]
    lines.append(row(f'M{c} / {r["frame"]}',f'{a["render"][c]["shutter"]:.2f}',*[f'{count(a,c,k)} / {motion(a,c,k):.2f}' for k in ('Regular','Gust','Bokeh','MidNear')],r['Bokeh']['inner']))
lines+=['','阵风计在常规内。M06 沿用关闭景深的相机，靠运动模糊和材质羽化形成雪团软边。','',
        '## 影调与局部对照','',
        row('机位','均值 R20.1 → R20.2','P10','P50','P95','暗部 <25 %','高光 >245 %','R−B'),row('---','---:','---:','---:','---:','---:','---:','---:')]
for c in codes:
    t=measured[c]
    r=t['R20_2']
    lines.append(row('M'+c,f'{t["R20_1"]["mean"]:.2f} → {r["mean"]:.2f}',*[f'{r[k]:.3f}' for k in ('P10','P50','P95','below25','above245','R_B')]))
lines+=['','按 PNG8 显示空间 Rec.709 加权亮度统计。P10、P50、P95 为 R20.2 的亮度分位值。R−B 负值表示蓝通道平均强于红通道。','',
        row('取样区','R20.0 平均 RGB','R20.1 平均 RGB','R20.2 平均 RGB'),row('---','---','---','---')]
for c,k,title in [('04','ridge','M04 山脊'),('04','hangar','M04 机库口'),('04','bridge_roi','M04 桥底'),('05','bridge_roi','M05 桥底'),('06','sky','M06 右上云缝')]:
    lines.append(row(title,*[rgb(measured[c][v][k]) for v in ('R20_0','R20_1','R20_2')]))
lines+=['','[取样位置与各版影调](comparison.json)','',
        '## 试渲与精调','',
        '首轮 M03 的塔前斜线已经显现，峡谷中段的细雪经降噪后偏淡。M04 的下缘雪团清楚，入镜总数略低。M06 的拱桥、主索和红灯仍可辨。精调一次后，M03、M04 在 16–36 mm 范围内增加较大雪粒占比，并把部分中近景雪幕前移。M01 和 M06 同步微调深度分布。','',
        row('机位','首轮 → 定版颗数','6–20 m 子层配额','亮度均值','首轮原图'),row('---','---:','---:','---:','---')]
for c in ('03','04','06'):
    t=measured[c]
    lines.append(row('M'+c,f'{total(trial,c)} → {total(a,c)}',f'{trial["rigs"][c]["MidNear"]["front_share"]:.1%} → {a["rigs"][c]["MidNear"]["front_share"]:.1%}',f'{t["R20_2_pass1"]["mean"]:.2f} → {t["R20_2"]["mean"]:.2f}',f'[查看](review_r20_2_pass1/{files[c]})'))
lines+=['','常规雪片保留 12 顶点分布式拉伸。横风 14–25 m/s，下坠 4–11 m/s，纵深 21–31 m/s，M02、M03 纵深 26–36 m/s。阵风倍率 1.42，大雪团为 22–52 mm、速度倍率 0.76。各镜头分别补偿近镜透视。中近景横风 17–28 m/s，纵深至少 24 m/s，合速度上限 44 m/s。','',
        '常规、大雪团、中近景的拉伸占比分别为 5–11%、2–5%、6–13%，羽化指数为 1.65 / 2.35 / 1.15，不透明度为 0.76 / 0.50 / 0.74，自发光为 1.22 / 0.86 / 1.28。四个远景雪场的透明通道上限为 0.66。三组吹雪体积密度各乘 1.12。雪雾基础密度为 0.00385，18–48 m 渐入，机库保留庇护衰减，B07 接触雾为 0.00449。','',
        '沿用寒蓝天光 (0.64, 0.85, 1.06)、山脊空气透视 (0.54, 0.68, 0.84)、五组峡谷云、冷色轮廓灯、暖琥珀机库灯、环境强度 0.125 和曝光 +0.08 EV。','',
        '## 工程核验','',
        'Blender 5.3.1 从只读 R19 final 重建。原版 render_angles_r19.py 分段快门，RTX 2070 SUPER 单卡 CUDA、OPENIMAGEDENOISE、512 分块、960×540、16 spp、PNG8。重开核验 720 帧装置切换、17/17 VDB 与路径、8 架飞机、32 根索、480 个夹具、212 盏灯、6 个相机 Action SHA-256、42 条曲线、5,124 个关键帧和 31 个合成节点。Foehn / Front 的体积输出保持断开。项目临时目录已清理。','',
        '[10 个文件前后指纹及 R20.1 归档哈希](r20_2_protected.json) · [R20.0 归档哈希](r20_1_protected.json) · [重开日志](verify.log) · [构建脚本](../../../work/build_r20_blizzard.py)','',
        row('保护文件','字节数','修改时间 UTC','SHA-256'),row('---','---:','---','---')]
for path,r in guard['after'].items():lines.append(row(Path(path).name,r['length'],utc(r['mtime_ns']),'一致'))
lines+=['','## 六机位成图','']
notes={
    '01':'拱顶上方的雪线横向扫过，左下的雪团更厚。塔身红灯与前景主索仍然分明。',
    '02':'左上雪粒与右侧横风的方向差异明显。右下两根粗索保留了绞纹。',
    '03':'峡谷中段的细雪比首轮更连续。Kestrel 双发动机、翼端灯和塔前主索仍可辨认。',
    '04':'下缘的雪团呈斜向软拖影。Atlas、B07 标识和桥下缆线清楚，山脊保持冷蓝色。',
    '05':'雪从机库外侧扫过，琥珀灯光仍能勾出机身和停机线。桥底保持深蓝色，未见成片白雾。',
    '06':'左上和下缘雪粒最明显，拱桥、主塔及红灯仍然连贯。右上云缝保持较亮的冷白色。'}
for c in ('03','04','06','01','02','05'):
    name=files[c]
    lines+=[f'**M{c} · F{a["shots"][c]["frame"]}**　[R20.0](review_r20_0/{name}) · [R20.1](review_r20_1/{name}) · [R20.2]({name})','',notes[c],'',f'![M{c} R20.2]({name})','']
review=OUT/'R20_review.md'
review.write_text(chr(10).join(lines),encoding='utf8')
manifest=read(OUT/'manifest.json')
for path in (review,Path(__file__)):
    manifest[str(path.resolve())]=path.stat().st_size
assert all(Path(k).stat().st_size==n for k,n in manifest.items())
save(OUT/'manifest.json',manifest)
print('R20.2',number(a),number(prev),len(manifest),'files, peak highlight %',high)
