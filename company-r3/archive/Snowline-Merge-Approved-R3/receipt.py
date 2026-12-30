from source import *
import numpy as np
def finish(build,verify):
    b=read(D/f'logs/{build}.exit.json')
    r=read(D/f'logs/{verify}.exit.json')
    need(b['exit']==r['exit']==0,'process')
    report=read(D/'check/reopened.json')
    need(report['status']=='passed_numeric_reopen' and report['output_sha256_rechecked'] and report['input_sha256_rechecked'],'not verified')
    info=read(D/'check/inputs.json')
    out=report['sha256']
    inp=info[B.relative_to(D.parent).as_posix()]['sha256']
    need(read(D/'check/saved.json')['sha256']==out,'output receipt')
    base=read(D/'check/baseline.json')
    protected=report['protected']
    sizes=np.sum([v['sizes'] for k in ('03','13') for v in read(D/f'check/frames{k}.json').values()],axis=0)
    trajectory={}
    for sh in ('03','13'):
        data=read(D/f'check/flight{sh}.json')
        trajectory[sh]={'frames':len(data),'max_errors':np.array([d[-1] for d in data]).max(axis=0).tolist()}
    tests=report['tested']
    n=len(tests);u=len(set(i['frame'] for i in tests))
    selected=sorted({i['frame'] for i in report['live_mesh']})
    dep=report['dependencies']
    rows=['| 帧 | 原直射 | 合并后 | 左移 ° | 天空逆转 ° | 太阳高度 ° | 光芯开关 |','|---:|---:|---:|---:|---:|---:|---:|']
    for frame in [313,752,1006,1392,1393,1486,1578,1579,1858]:
        a=next(i['sun']['energy'] for i in base['frames'] if i['frame']==frame)
        q=next(i['light'] for i in tests if i['frame']==frame)
        rows.append('| %d | %.3f | %.3f | %.1f | %.1f | %.1f | %.0f |'%(frame,a,q['energy'],q['shift'],q['sky_turn'],q['altitude'],q['halo']))
    need(len(report['snow_check'])==n and all(i['matched'] for i in report['snow_check']),'snow audit')
    total=report['bytes']/1e9
    details=dict(verified=True,input_sha256=inp,output_sha256=out,bytes=report['bytes'],build=b,verify=r,trajectory=trajectory,groups=dict(zip(['arrival','impact','powder','bead','trail'],sizes.tolist())),tested=n,unique=u,dependencies=dep)
    write(D/'check/final.json',details)
    (D/'校验.sha256').write_text(f'{out}  {Y.name}\n{sha(D/"check/reopened.json")}  check/reopened.json\n{sha(D/"check/final.json")}  check/final.json\n',encoding='utf8')
    need(dep['other_paths']==0,'path classification')
    doc=f"""# 联合 09B 三项合并 R3

直接用 Blender 5.3.1 打开 **{Y.name}**（{total:.3f} GB）。起始停在原件第 313 帧。装配与独立重开均正常退出，关闭自动执行也能播放。无需脚本、旁路几何文件或外链库。展开后的内存占用明显高于磁盘大小。

## 变更范围

- 03 镜 241–600、13 镜 1633–2082。原机身下按绝对整帧切换 R1 的进场、撞击、粉散、水珠、水痕。每镜一套原合像镜曲面 R2 补珠，各 106 颗。保留原玻璃、HUD、相机、机身动作和世界雪 13 m 净空。810 份不同的几何包内嵌在网格属性中，共用几何节点还原，保留事件编号与透明度。按作者整帧接口持帧，不做子帧插值。
- 贴壁气流沿用组件全片时钟与相机距离保护。原 SL_AIR_01 根集合的 21 股保留但双重隐藏。仅追加 R1 的 15 分区 287 股，四档各 51 股，137 份裁切壳共 3,642,374 三角面。83 股保留原长，含低空水雾 36、桥面车队 23、营地车辆 8、探险者 8、近景保留 8。保护组中车队 23 股与近景 8 股也做了裁切。防穿依据为作者 752 帧的固定建筑子集和离散边界，未复证移动构件与全片遮挡。
- 第 11 镜复用 09B 的原太阳、天空动作和基准驱动。1393 ≤ 帧 < 1579 采用 C 原光芯，直射 4.68，透云余晖及冰雾散射 5 倍，云隙 1，左移 5°，天空逆转 5°。原太阳高度 3.5°，方位移至 20°。保留原云纹理、曝光和快门。09、10 镜沿用原暮光，07 镜沿用原日光。未接入冷灰 B 云海、R3 山体或独立 752 雪场。

## 重开复核

{chr(10).join(rows)}

原 13 处切点、32 机位、{len(base['ids']['actions'])} 份动作、{len(base['ids']['materials'])} 份原材质与合成设置已对照。按原件相同路径检查 {n} 次，覆盖 {u} 个时点，包括往返切换、1392.75 与 1578.75。抽查 {protected['cars']} 个车队相关对象、{protected['lights']} 个其他灯对象、{protected['snow']} 个初筛条目的显隐及生效变换。雪组初筛中有一股旧气流名称含“风雪”。已从原件逐项取值。重开后 29 个雪及风雪相关对象与原件逐次完全一致。唯一差异是旧第 21 股随根集合关闭后视口不再可见，隐藏对象的求值矩阵缓存变为单位矩阵，实际变换、对象开关与绑定不变。双重隐藏对象不比较未更新的世界矩阵缓存。810 帧的真实轨迹、几何数据签名和双显隐驱动已核对，实际求值并复查拓扑、五组材质、事件编号和透明度共 {len(selected)} 帧。

原 226 个图像数据块与两份 R1 纹理均已打包，原路径与打包大小一致。17 份体积已打包。外链库、未打包贴图及其他运行路径均为零。原件保留 3 个已不存在的历史来源路径，经重开归类为追加素材的弱引用，无需找回。未打开图片，无渲染、截图、合成或视觉验收。未验证全片动态观感与速度。

## 证据

- [重开数据](check/reopened.json) 与 [结果、哈希和进程退出码](check/final.json)
- [09B 基准](check/baseline.json)、[输入校验](check/inputs.json)、[路径归类](check/path_audit.json)、[新文件校验](校验.sha256)
- 早期节点接口适配与集合名称检查曾停止于保存前。最终使用集合树与新增清单核实归属，首次重开已核实几何与依赖，后续修正了旧气流分类和检查脚本变量重名。同一文件按 SHA-256 串联 [资产和几何核验](check/reopen2_inventory.json) 与最终的逐帧复核。过程日志独立保存在 logs。旧任务和原件均未改动。
"""
    (D/'交付.md').write_text(doc,encoding='utf8')
    print('delivery',n,u,len(selected),round(total,3),dep['libraries'])
if __name__=='__main__':finish(*sys.argv[1:])





