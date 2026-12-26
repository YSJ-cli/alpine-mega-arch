"""R20.1 review generated from the archived R20.0 and verified final records."""
from pathlib import Path
from statistics import mean
import json
from build_r20_blizzard import ROOT,OUT,AUDIT,TMP,read,save

old=OUT/'review_r20_0'
trial=OUT/'review_r20_1_pass1'
a,b,p=[read(path/AUDIT.name) for path in (OUT,old,trial)]
guard=read(OUT/'r20_1_protected.json')
assert guard['before']==guard['after'] and len(guard['before'])==10
assert read(OUT/'baseline_before.json')==read(OUT/'baseline_after.json')==a['baseline_after']
assert not TMP.exists() and a['reopened']['frames_checked']==720
codes=sorted(a['shots'])
files={c:Path(a['render'][c]['png_path']) for c in codes}
assert len(files)==6 and all((old/f.name).exists() for f in files.values())


def speed(x,c,k):
    return x['reopened']['shutter_motion'][c][k]['p10_p50_p95_px'][1]


def avg(x,k):
    return mean(speed(x,c,k) for c in codes)


def fmt(values):
    return ' / '.join(f'{v:.2f}' for v in values)


shots=list(a['shots'].values())
totals={k:sum(r[k]['count'] for r in shots) for k in ('Bokeh','Regular','Gust')}
clumps=[r['Bokeh']['count'] for r in shots]
inner=sum(r['Bokeh']['inner'] for r in shots)
outer=sum(r['Bokeh']['rim'] for r in shots)
report=['# 《雪线巨构》R20.1 · 寒蓝暴雪', '',
        '[Blender 工程](../MX_assets_r20_blizzard.blend) · [R20.0 对照](review_r20_0/R20_review.md) · [三机位试渲](review_r20_1_pass1/png8.log) · [审计](r20_blizzard_build_audit.json) · [文件清单](manifest.json)', '',
        f'六个机位的近景快门位移中位数平均由 {avg(b,"Near"):.1f} px 降至 {avg(a,"Near"):.1f} px。分开看，常规雪片为 {avg(a,"Regular"):.1f} px，近镜大雪团为 {avg(a,"Bokeh"):.1f} px。中近景由 {avg(b,"MidNear"):.1f} px 降至 {avg(a,"MidNear"):.1f} px。', '',
        f'单帧入镜 {min(clumps)}–{max(clumps)} 颗近镜大雪团。六帧合计 {totals["Bokeh"]} 颗，其中 {outer} 颗位于 r > 0.40 的外环，r < 0.30 的中心区只有 {inner} 颗。阵风粒占常规雪片的 {100*totals["Gust"]/totals["Regular"]:.1f}%。', '',
        '## 雪粒与光色', '',
        '|项目|R20.0|R20.1 定版|', '|---|---|---|',
        '|近景网格|8 顶点双锥|12 顶点、20 个平滑三角面，不规则轴比和表面扰动|',
        '|常规近景|7–20 mm，2.25–8 m|7–20 mm，2.3–8 m。横向 10–19 m/s，纵深 18–26 m/s，M02、M03 纵深 22–30 m/s。阵风 ×1.45|',
        '|大雪团|无独立粒径与材质|26–54 mm，1.95–4.6 m，基础速度 ×0.58。用随深度变化的横向偏移补偿近镜透视放大|',
        '|中近景|10–26 mm|14–32 mm，6–35 m，合速度 22–36 m/s，保留 8 顶点网格|',
        '|几何尾长占快门位移|近景 9.5–32%，小部分再乘 0.15。中近景 7.5–27.5%|常规 0–3.5%，大雪团 0，中近景 1–5%|',
        '|柔边幂次|近景 0.62，中近景无|常规 2.0，大雪团 2.8，中近景 1.35|',
        '|噪波与透光|尺度 155，透光 0.12|尺度 45，0.22–0.74 映射至 0.28–0.88。透光 0.22，粗糙度 0.58|',
        f'|自发光强度|近景 2.18，中近景 2.36|{fmt(a["emission"])}|',
        f'|不透明度系数|近景噪波 0.47–0.94，中近景 0.89|{fmt(a["opacity"])}|',
        '|Western ribs|52,000 W · (0.70, 0.546, 0.365)|48,000 W · (0.62, 0.72, 0.86)|',
        '|Crown rim|36,000 W · (0.72, 0.506, 0.332)|34,000 W · (0.60, 0.70, 0.85)|',
        '|Gate return|43,000 W · (0.98, 0.548, 0.265)|保持原值|',
        '|Oxygen 天光乘数|(0.72, 0.89, 1.04)|(0.64, 0.85, 1.06)|',
        '|岩石空气透视叠加色|(1.105, 0.62, 0.344)|(0.54, 0.68, 0.84)|', '',
        f'强度与不透明度依次列出常规、大雪团、中近景。M01、M04、M06 试渲时三组自发光为 {fmt(p["emission"])}，不透明度为 {fmt(p["opacity"])}。16 spp 降噪后部分细雪偏淡，定版做了一轮回调，保留软边和雪团数量。M04 试渲仍有粉灰山尖，额外调整了共享岩石材质的空气透视叠加色。', '',
        '## 快门实测', '',
        '|机位|快门·帧|常规颗数（含阵风）|大雪团（中心）|中近景颗数|近景合计 px 原→新|常规 px|阵风 px|大雪团 px|中近景 px 原→新|',
        '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
for c in codes:
    r=a['shots'][c]
    row=[f'M{c}',a['render'][c]['shutter'],f'{r["Regular"]["count"]}（{r["Gust"]["count"]}）',
         f'{r["Bokeh"]["count"]}（{r["Bokeh"]["inner"]}）',r['MidNear']['count'],
         f'{speed(b,c,"Near"):.1f} → {speed(a,c,"Near"):.1f}',*[f'{speed(a,c,k):.1f}' for k in ('Regular','Gust','Bokeh')],
         f'{speed(b,c,"MidNear"):.1f} → {speed(a,c,"MidNear"):.1f}']
    report.append('|'+'|'.join(map(str,row))+'|')
report+=['', '按两端都在视锥内的同一粒子中心计算快门开合时的投影距离，取中位数。颗数按英雄帧几何中心入镜统计，包含层间渐隐的雪片。阵风是常规的子集。M06 沿用关闭景深的相机，雪团虚化来自材质羽化和运动模糊。', '',
         '## 影调对照', '',
         '|机位|平均亮度 原→新|P10 原→新|P50 原→新|P95 原→新|R−B 原→新|暗部 % 新|高光 % 新|',
         '|---|---:|---:|---:|---:|---:|---:|---:|']
for c in codes:
    t=a['comparison'][c]
    lo,hi=t['R20_0'],t['R20']
    fields=[f'{lo[k]:.2f} → {hi[k]:.2f}' for k in ('mean','P10','P50','P95','R_B')]
    report.append('|M'+c+'|'+'|'.join(fields)+f'|{hi["below25"]:.3f}|{hi["above245"]:.3f}|')
report+=['','PNG8 显示空间按 Rec.709 加权，暗部低于 25，高光高于 245。R−B 越负，蓝通道相对越强。', '',
         '|取样区|R20.0 平均 RGB|试渲平均 RGB|定版平均 RGB|', '|---|---|---|---|']
for c,k,label in [('04','ridge','M04 山尖'),('04','hangar','M04 机库口'),('06','sky','M06 右上云缝')]:
    t=a['comparison'][c]
    report.append('|'+label+'|'+'|'.join(fmt(t[v][k]['rgb']) for v in ('R20_0','R20_1_pass1','R20'))+'|')
report+=['', '[完整取样位置与数据](comparison.json) · [构建脚本](../../../work/build_r20_blizzard.py)', '',
         '## 工程核验', '',
         'Blender 5.3.1 从只读 R19 final 重建。六张 PNG8 均为 960×540、16 spp，单卡 RTX 2070 SUPER CUDA、OIDN、512 分块，AgX 高对比、曝光 +0.08 EV。先试渲三张，再用原版 R19 脚本顺序重渲全部六张。', '',
         '重开后检查 720 帧装置开关、17 个 VDB 密度网格及路径、8 架飞机、5 组峡谷云、32 根索、480 个夹具、212 盏灯、6 个机位的 Action SHA-256、42 条曲线、5,124 个关键帧与 31 个合成节点。Foehn 和 Front 的体积输出继续断开。项目临时目录已清理。', '',
         '|保护文件|前后字节数|前后修改时间 UTC|SHA-256|','|---|---:|---|---|']
for x in a['baseline_after']:
    report.append(f'|{x["Name"]}|{x["Length"]}|{x["LastWriteTimeUtc"]}|相同|')
report+=['', '两份原版渲染脚本的内容与修改时间也一致。[10 个文件完整前后指纹及 21 份留档哈希](r20_1_protected.json)', '',
         '## 六机位成图', '',
         'M01 左侧与底部的雪团柔化，塔身与主索仍然清楚。M02、M03 逆风机位的长白线减少，M03 的横向风感也比 R20.0 轻。M04 下半部改为粗短拖影，机库上方山尖转为蓝灰。M05 保留了琥珀色机库与冷蓝外墙的反差。M06 左下长针消退，红灯清楚，右上云缝仍比左侧明亮。', '']
for c in ('01','04','06','02','03','05'):
    name=files[c].name
    links=f'**M{c} · F{a["shots"][c]["frame"]}**　[R20.0](review_r20_0/{name})'
    if (trial/name).exists():links+=f' · [首轮](review_r20_1_pass1/{name})'
    report+=[links+f' · [定版]({name})','',f'![M{c} 定版]({name})','']
(OUT/'R20_review.md').write_text(chr(10).join(report),encoding='utf8')
manifest=read(OUT/'manifest.json')
for path in [OUT/'R20_review.md',Path(__file__)]:manifest[str(path.resolve())]=path.stat().st_size
assert all(Path(path).stat().st_size==n for path,n in manifest.items())
save(OUT/'manifest.json',manifest)
print(json.dumps(dict(medians={k:round(avg(a,k),3) for k in ('Near','Regular','Bokeh','MidNear')},counts=totals,inner=inner,outer=outer,manifest=len(manifest))))
