from model import *
import numpy as np
import shutil
from PIL import Image,ImageDraw,ImageFont
def font(n,b=False):return ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if b else '')+'.ttc',n)
def board():
 W,H=800,450
 out=Image.new('RGB',(1648,1576),'#0c151e');dr=ImageDraw.Draw(out)
 a=font(24,True);b=font(18);c=font(16)
 for i,title in enumerate(['V6    /    首版','V6B    /    分散版']):
  x=16+i*816
  dr.text((x,15),title,font=a,fill=('#d8ebf5' if i==0 else '#a7efed'))
  for j,k in enumerate(['flank','waist','wide']):
   y=64+j*494
   raw=np.load((A if not i else P)/f'tau-{k}-0752.npy').astype('f')
   q=1.-np.exp(-raw)
   rgb=np.array([9.,16.,22.])+np.array([231.,236.,233.])*np.minimum(q*3.2,1.)[:,:,None]
   im=Image.fromarray(rgb.astype('uint8')).resize((W,H),Image.Resampling.LANCZOS)
   out.paste(im,(x,y))
   dr.text((x+2,y+459),next(v[-1]for v in shots if v[0]==k),font=b,fill='#c5dce9')
   dr.text((x+W-4,y+459),'F 0752',font=b,fill='#a2bbcb',anchor='rt')
 dr.text((16,1540),'仅显示雪雾层。两版均按不透明度放大 3.2 倍显示，白色表示雾量较多。',font=c,fill='#b5c8d6')
 out.save(DST/'雪雾分布_同帧.jpg',quality=97,subsampling=0)
board()
a=read(P/'reopen-full.json');b=read(P/'reopen-kit.json')
assert a['checksum']==b['checksum'] and a['disabled_autoexec'] and b['disabled_autoexec']
assert not a['missing'] and not b['missing'] and a['independent'] and b['independent']
assert all(read(P/'unchanged.json').values())
dist=read(P/'distribution.json')['data']
assert len(read(P/'media.json'))==16
header="""# 《雪线巨拱》雪雾 V6B · 分散版

[与刚才的 V6 对比](V6_与_V6B_移位同帧对比.mp4)　[与 V5 对比](V5_与_V6B_移位同帧对比.mp4)　[六镜原速](雪雾V6B_塔身与全景_原速联看.mp4)　[十二镜](雪线巨拱_全景雪雾V6B_十二镜.mp4)

[同帧图](V6_与_V6B_同帧图.jpg)　[单看雾层分布](雪雾分布_同帧.jpg)　[近景复核](近景复核.jpg)

## 看片

对比片左侧为旧版，右侧为本次分散版。上排保留完整画幅，下排为同位置局部。两个对比和六镜原速均为 29.5 秒。开头为侧看塔腰，5 秒全桥，10 秒双侧分流，15.5 秒塔冠，20.5 秒俯视，25.5 秒山谷。十二镜沿用 V5 顺序，共 56 秒，26.5 秒开始看塔身，46 秒起为俯视和全桥。

各片为 1600 × 900、30 fps。使用原机位、固定 Cycles 底图及深度，逐帧积分三维雪雾。车队与人物底图保持原试片的 752 帧，运动的是雪雾。正片动画仍在完整工程中。试片隔离了主体背景体积与近镜密集雪花。水面和山谷试片仍用原来的试镜水面。

## 位置调整

首版 21 股塔雾中，塔腰 11 股保留 7 股，塔冠 10 股保留 6 股。31、34、36、39、47、49、52、53 共 8 股外移，塔侧减少 38.1%。保留与外移的雾带继续使用首版的单股强度、路径形状、横截面、输运速率、初相与起雾延迟。新增 49 处横风散片，分布于两跨、桥间和谷口，保留首版 47 处桥间散雾。

下表比较首版与分散版。以 1 − exp(−τ) 计算雪雾层不透明度。外围覆盖率是左右各 470 像素合并后，不透明度超过 5% 的面积占比。塔区在每组新旧画面中使用同一固定矩形。取 713、752、800 帧平均，山谷取 748、797、839 帧。各项代表样本，阵风中会变化。

| 机位 | 外围覆盖率，首版 → 分散版 | 塔区平均不透明度，首版 → 分散版 |
| --- | --- | --- |
"""
for k in ('waist','flank','crown','cross','wide','valley'):
 t=dist[k]['mean'];name=next(z[-1]for z in shots if z[0]==k)
 header+=f"| {name} | {t[1][1]:.1%} → {t[1][2]:.1%} | {t[0][1]:.2%} → {t[0][2]:.2%} |\n"
header+="""
## Blender

- [完整独立场景](雪线巨拱_贴壁雪雾V6B.blend) 从独立 V5 另存。启用 SL_AIR_06，旧 05、04、01 层及试镜水面关闭。保留原相机与时间线绑定、13 个标记、灯光、动作、车队、人物和环境雪。试片相机在「SL06 · 十二处试片机位」。
- [可追加组件](雪线巨拱_雪雾V6B_可追加.blend) 追加 Collection 下的「SL_AIR_06 | 横风 · 贴壁雪雾」。与首版同名，使用时请关闭旧层，避免双重叠加。使用原场景世界坐标与 30 fps，Cycles 有偏光线步进、步长倍率 0.75、最大步数至少 384。实体模式显示线框。
- 15 个分区共 287 个雾域，含 8 个只为保留近景背景而设置的原位雾域。材质「SL06 · 雪雾 | 三维消光」的「近景保护」按机位到营地和车道的距离平滑过渡。在营地半径 50 米内或车道 18 米内恢复 V5，超过 105 米和 50 米后完全使用分散版。车道、雪地、车辆和人物的近景参数全程保持原样。
- 在节点组「SL06 · 横风积分与总控」调整。密度总控 0.50、输运 6 倍、主风轴相对桥身 75°、环境风速 31 m/s、峰值 46 m/s。阵风周期 6 秒，峰值时刻为 0.85、2.25、3.75、5.15 秒。

## 验证

Blender 5.3.1 禁用脚本自动执行，重开两个工程。雾域参数和打包纹理校验一致。完整场景有 220 张打包图像、17 份打包体积，组件有 2 张打包图像。均无丢失资源或外链库。Cycles 抽检 10 帧独立雾层，在同一无遮挡条件下与试片雾层的相关系数为 0.9929 至 0.9989。

四条联看及对比影片均已完整解码，未检出重复帧。10、11、12 和 08 分镜的文件与 V5 逐字节相同。V5 工程和选定源文件共 42 项校验值未变，未写入正片。

本机制作与核验文件在「巨构/贴壁气流-V6/二调」。分布测量见 distribution.json，工程检查见 reopen-full.json、reopen-kit.json 和 native-compare.log，视频检查见 media.json。
"""
md='气流查阅断点-V6B.md'
for folder in [P,DST]: (folder/md).write_text(header,encoding='utf8')
manifest={str(f.relative_to(DST)):f.stat().st_size for f in DST.rglob('*') if f.is_file() and f.suffix in ('.mp4','.blend','.jpg','.md')}
assert len(manifest)==22,len(manifest)
(DST/'文件清单.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=1),encoding='utf8')
print('ok',len(manifest),DST)

